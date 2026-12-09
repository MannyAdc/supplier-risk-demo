"""The AWS setup as one CloudFormation template (M3 task T011, research R14).

Facts read on 27 Nov 2026 on the CloudFormation template reference, the EC2, IAM, ECR, S3,
Budgets, Route 53 and Bedrock pages, GitHub's OIDC pages and the cfn-lint README (sources in
docs/DECISIONS.md, D35). The owner deploys the template. No agent runs it (AGENTS.md rule 12).
"""
import json
import re
import subprocess
import sys
import sysconfig
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "deploy" / "template.yaml"
TEXT = PATH.read_text(encoding="utf-8") if PATH.exists() else ""


class CfnLoader(yaml.SafeLoader):
    """Reads the short intrinsic tags (!Ref, !Sub, ...) as their long form."""


def _intrinsic(loader, suffix, node):
    if isinstance(node, yaml.ScalarNode):
        value = loader.construct_scalar(node)
        if suffix == "GetAtt":
            value = value.split(".", 1)
    elif isinstance(node, yaml.SequenceNode):
        value = loader.construct_sequence(node, deep=True)
    else:
        value = loader.construct_mapping(node, deep=True)
    key = suffix if suffix in ("Ref", "Condition") else f"Fn::{suffix}"
    return {key: value}


CfnLoader.add_multi_constructor("!", _intrinsic)
TEMPLATE = yaml.load(TEXT, Loader=CfnLoader) if TEXT else {}
RESOURCES = TEMPLATE.get("Resources", {})
PARAMS = TEMPLATE.get("Parameters", {})


def of_type(kind):
    return {name: r for name, r in RESOURCES.items() if r["Type"] == kind}


def one(kind):
    found = of_type(kind)
    assert len(found) == 1, (kind, sorted(found))
    return next(iter(found.values()))


def role(name):
    r = RESOURCES[name]
    assert r["Type"] == "AWS::IAM::Role"
    return r["Properties"]


def statements(role_props):
    out = []
    for policy in role_props.get("Policies", []):
        out.extend(policy["PolicyDocument"]["Statement"])
    return out


def as_list(x):
    return x if isinstance(x, list) else [x]


# Every resource type here has a price read in specs/002-aws-deploy/price-gate.md
# (sections 1 to 3, 6, 9, 12, 14 and 15). A new type needs its price read first (rule 4).
PRICED_TYPES = {
    "AWS::EC2::Instance", "AWS::EC2::EIP", "AWS::EC2::SecurityGroup",
    "AWS::IAM::Role", "AWS::IAM::InstanceProfile", "AWS::IAM::OIDCProvider",
    "AWS::ECR::Repository", "AWS::S3::Bucket", "AWS::Route53::RecordSet",
    "AWS::Budgets::Budget", "AWS::Budgets::BudgetsAction",
    "AWS::IAM::RolePolicy",   # IAM has no additional charge (price-gate.md section 15)
}


def test_the_instance_role_works_only_from_the_elastic_ip():
    # Security review 2, finding 2: stolen role credentials must not work from anywhere else. The
    # shape follows AWS's own example, which "does not deny requests made by AWS services using
    # Forward access sessions as the original requester's IP address is preserved" [read: IAM
    # "Deny access to AWS based on the source IP", 27 Nov 2026]. A separate RolePolicy, because
    # the Elastic IP refers to the Instance, which needs the role (a loop if inline).
    found = of_type("AWS::IAM::RolePolicy")
    assert len(found) == 1
    props = next(iter(found.values()))["Properties"]
    assert props["RoleName"] == {"Ref": "InstanceRole"}
    [st] = props["PolicyDocument"]["Statement"]
    assert st["Effect"] == "Deny" and st["Action"] == "*" and st["Resource"] == "*"
    assert st["Condition"] == {"NotIpAddress": {"aws:SourceIp": {"Fn::Sub": "${ElasticIp.PublicIp}/32"}}}
    # PR #72 review: not inline on the role (the loop the comment describes), and the comment
    # names forward access sessions, not every call a service makes.
    inline = [p["PolicyName"] for p in role("InstanceRole").get("Policies", [])]
    assert "only-from-the-elastic-ip" not in inline
    assert "forward access sessions" in TEXT


def test_the_template_exists_and_creates_only_priced_resource_types():
    assert PATH.exists()
    assert {r["Type"] for r in RESOURCES.values()} <= PRICED_TYPES
    # The owner makes the hosted zone once, by hand (deploy/DOMAIN_STEPS.md, D39). A zone made by
    # the stack would get new name servers at every rebuild, and a stack delete would leave the
    # domain pointing at a deleted zone.
    # (The parameter type AWS::Route53::HostedZone::Id only names the existing zone.)
    assert "AWS::Route53::HostedZone" not in {r["Type"] for r in RESOURCES.values()}
    zone = PARAMS["HostedZoneId"]["Description"]
    assert "domain purchase" not in zone and "DOMAIN_STEPS.md" in zone


def test_the_linter_passes_with_no_error_warning_or_note():
    # Exit code 0 means no issue at any level; 2, 4 and 8 are error, warning and informational
    # bits [read: cfn-lint README, 27 Nov 2026].
    folders = {Path(sysconfig.get_path("scripts")), Path(sys.executable).parent}
    exe = next((p for f in folders for p in (f / "cfn-lint.exe", f / "cfn-lint") if p.exists()), None)
    assert exe is not None, f"cfn-lint is not installed in {sorted(map(str, folders))}"
    out = subprocess.run([str(exe), str(PATH)], capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stdout + out.stderr


def test_the_instance_is_a_t4g_small_that_stops_on_shutdown_with_hop_limit_2():
    inst = one("AWS::EC2::Instance")["Properties"]
    assert inst["InstanceType"] == "t4g.small"
    assert inst["InstanceInitiatedShutdownBehavior"] == "stop"   # boot.sh's 4-hour stop (R7)
    meta = inst["MetadataOptions"]
    # Containers reach the role through IMDS: "a hop limit of 1 can cause issues" [read].
    assert meta["HttpPutResponseHopLimit"] == 2
    assert meta["HttpTokens"] == "required"   # IMDSv2 only; the default depends on the AMI [read]
    assert "KeyName" not in inst   # no SSH key: Session Manager only (R12)
    disk = inst["BlockDeviceMappings"][0]["Ebs"]
    assert disk["VolumeType"] == "gp3" and disk["VolumeSize"] == 16 and disk["Encrypted"] is True
    assert inst["IamInstanceProfile"] == {"Ref": "InstanceProfile"}


def test_the_instance_uses_standard_cpu_credits():
    # Security review 2, finding 4: T4g instances "launch in Unlimited mode by default", and
    # surplus credits "are charged at a flat additional rate per vCPU-hour" [read: EC2
    # "Unlimited mode concepts", 27 Nov 2026]. Standard mode slows the CPU instead of billing.
    inst = one("AWS::EC2::Instance")["Properties"]
    assert inst["CreditSpecification"] == {"CPUCredits": "standard"}


def test_the_instance_uses_the_ami_the_owner_selected():
    ami = PARAMS["CurrentAmiId"]
    assert ami["Type"] == "AWS::EC2::Image::Id"
    assert "Default" not in ami
    assert "LatestAmiId" not in PARAMS
    assert one("AWS::EC2::Instance")["Properties"]["ImageId"] == {"Ref": "CurrentAmiId"}


def test_only_ports_80_and_443_are_open():
    sg = one("AWS::EC2::SecurityGroup")["Properties"]
    rules = sg["SecurityGroupIngress"]
    assert sorted((r["IpProtocol"], r["FromPort"], r["ToPort"]) for r in rules) == [
        ("tcp", 80, 80), ("tcp", 443, 443)]
    assert "AWS::EC2::SecurityGroupIngress" not in TEXT   # no rule added elsewhere


def test_the_fixed_address_and_the_dns_record_point_at_the_instance():
    eip = one("AWS::EC2::EIP")["Properties"]
    assert eip["InstanceId"] == {"Ref": "Instance"}
    rec = one("AWS::Route53::RecordSet")["Properties"]
    assert rec["Type"] == "A" and rec["HostedZoneId"] == {"Ref": "HostedZoneId"}
    assert rec["Name"] == {"Ref": "DomainName"}
    assert rec["ResourceRecords"] == [{"Fn::GetAtt": ["ElasticIp", "PublicIp"]}]


# GitHub's OIDC push role (T009's push job). The trust is the real gate: a pull request could
# edit the workflow, but its token's subject is not main.

GITHUB = "token.actions.githubusercontent.com"
SUB = "repo:${GitHubOwner}@${GitHubOwnerId}/supplier-risk-demo@${GitHubRepoId}:ref:refs/heads/main"


def test_the_push_role_trusts_only_this_repository_s_main_branch():
    trust = role("PushRole")["AssumeRolePolicyDocument"]["Statement"]
    assert len(trust) == 1
    st = trust[0]
    assert st["Effect"] == "Allow" and st["Action"] == "sts:AssumeRoleWithWebIdentity"
    assert st["Principal"]["Federated"] == {"Fn::If": [
        "CreateOidcProvider", {"Fn::GetAtt": ["GitHubOidcProvider", "Arn"]},
        {"Ref": "ExistingOidcProviderArn"}]}
    # StringEquals only, never StringLike (PR #59 review). Repositories "created after July 15,
    # 2026" get the subject with owner and repository IDs [read: GitHub OIDC reference].
    assert set(st["Condition"]) == {"StringEquals"}
    cond = st["Condition"]["StringEquals"]
    assert cond[f"{GITHUB}:aud"] == "sts.amazonaws.com"
    assert cond[f"{GITHUB}:sub"] == {"Fn::Sub": SUB}
    assert "sts:TagSession" not in str(role("PushRole"))


def test_the_ids_in_the_subject_are_checked_parameters():
    assert PARAMS["GitHubOwner"]["AllowedPattern"] == "^[A-Za-z0-9-]+$"
    for name in ("GitHubOwnerId", "GitHubRepoId"):
        assert PARAMS[name]["AllowedPattern"] == "^[0-9]+$"


def test_the_push_role_may_only_push_to_the_one_repository():
    allowed = {}
    for st in statements(role("PushRole")):
        assert st["Effect"] == "Allow"
        for action in as_list(st["Action"]):
            allowed[action] = st["Resource"]
    assert allowed == {
        "ecr:GetAuthorizationToken": "*",   # has no resource type, so "*" [read]
        **{a: {"Fn::GetAtt": ["ImageRepository", "Arn"]} for a in (
            "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart",
            "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage")},
    }


def test_the_oidc_provider_is_created_only_when_none_exists():
    # T010: the account has none, so the default (empty) creates it. An account that already
    # has one passes its ARN instead.
    assert PARAMS["ExistingOidcProviderArn"]["Default"] == ""
    assert TEMPLATE["Conditions"]["CreateOidcProvider"] == {
        "Fn::Equals": [{"Ref": "ExistingOidcProviderArn"}, ""]}
    provider = RESOURCES["GitHubOidcProvider"]
    assert provider["Condition"] == "CreateOidcProvider"
    assert provider["Properties"]["Url"] == f"https://{GITHUB}"
    assert provider["Properties"]["ClientIdList"] == ["sts.amazonaws.com"]


# The instance role (research R5)

MODEL_ARN = "arn:${AWS::Partition}:bedrock:${AWS::Region}::foundation-model/${%s}"


def env_example():
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))


def test_the_instance_role_can_call_only_the_two_models_the_api_uses():
    # The API calls ANSWER_MODEL (Converse) and EMBED_MODEL (InvokeModel); both need
    # bedrock:InvokeModel [read: Bedrock "inference prerequisites"]. Model ids stay settings
    # (rule 4), with the .env.example values as defaults.
    env = env_example()
    assert PARAMS["AnswerModel"]["Default"] == env["ANSWER_MODEL"]
    assert PARAMS["EmbedModel"]["Default"] == env["EMBED_MODEL"]
    bedrock = [s for s in statements(role("InstanceRole")) if "bedrock" in str(s["Action"])]
    assert len(bedrock) == 1 and as_list(bedrock[0]["Action"]) == ["bedrock:InvokeModel"]
    assert bedrock[0]["Resource"] == [{"Fn::Sub": MODEL_ARN % "AnswerModel"},
                                      {"Fn::Sub": MODEL_ARN % "EmbedModel"}]


def test_the_instance_role_reads_the_two_parameters_the_dump_and_the_image():
    sts = statements(role("InstanceRole"))
    by_action = {a: s["Resource"] for s in sts for a in as_list(s["Action"])}
    params = by_action["ssm:GetParameter"]
    assert params == [
        {"Fn::Sub": "arn:${AWS::Partition}:ssm:${AWS::Region}:${AWS::AccountId}:parameter/proc-risk-assess/access-code"},
        {"Fn::Sub": "arn:${AWS::Partition}:ssm:${AWS::Region}:${AWS::AccountId}:parameter/proc-risk-assess/db-password"},
        # Security review 2, finding 1: the owner's chosen image tag.
        {"Fn::Sub": "arn:${AWS::Partition}:ssm:${AWS::Region}:${AWS::AccountId}:parameter/proc-risk-assess/image-tag"}]
    assert by_action["s3:GetObject"] == {"Fn::Sub": "${DumpBucket.Arn}/*"}
    assert by_action["ecr:GetAuthorizationToken"] == "*"
    for action in ("ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer", "ecr:BatchCheckLayerAvailability"):
        assert by_action[action] == {"Fn::GetAtt": ["ImageRepository", "Arn"]}, action
    # The start no longer looks for the newest image, so it needs no image list.
    assert "ecr:DescribeImages" not in by_action
    assert not any(a.startswith(("ecr:Put", "ecr:Upload", "ecr:Initiate", "ecr:Complete", "s3:Put"))
                   for a in by_action)


def test_session_manager_uses_the_aws_managed_instance_policy():
    # Open question 10 settled [read: AmazonSSMManagedInstanceCore reference page].
    managed = role("InstanceRole")["ManagedPolicyArns"]
    assert managed == [{"Fn::Sub": "arn:${AWS::Partition}:iam::aws:policy/AmazonSSMManagedInstanceCore"}]
    trust = role("InstanceRole")["AssumeRolePolicyDocument"]["Statement"]
    assert trust == [{"Effect": "Allow", "Principal": {"Service": "ec2.amazonaws.com"},
                      "Action": "sts:AssumeRole"}]


def test_no_inline_policy_uses_a_wildcard_action_or_resource_except_the_ecr_login():
    for name in of_type("AWS::IAM::Role"):
        for st in statements(role(name)):
            for action in as_list(st["Action"]):
                assert "*" not in action, (name, action)
            if "*" in as_list(st["Resource"]):   # also Resource: ["*"] (PR #62 review)
                assert as_list(st["Action"]) == ["ecr:GetAuthorizationToken"], name


# Storage

def test_the_image_repository_keeps_each_commit_tag_fixed():
    repo = one("AWS::ECR::Repository")["Properties"]
    # A tag is a commit SHA, so it must never point at a different image. A re-run of the push
    # for a commit already in ECR then fails (T019 note).
    assert repo["ImageTagMutability"] == "IMMUTABLE"
    # No scan on push: the property "is being deprecated", and its price was not confirmed [read].
    assert "ImageScanningConfiguration" not in repo


def test_the_image_repository_protects_release_tags_before_general_cleanup():
    # Each exact tag can match only one image, so its count rule never expires
    # that image. AWS shields higher-priority tag matches from lower rules.
    text = one("AWS::ECR::Repository")["Properties"]["LifecyclePolicy"]["LifecyclePolicyText"]
    assert 100 <= len(text) <= 30720
    rules = json.loads(text)["rules"]
    assert len(rules) == 3
    protected_tags = (
        "52ebe3898bff3166cf3807b3a73d9d7537cf8e12",
        "285d407194ce8b67d81d1638cb7544acf73f24d1",
    )
    for priority, (rule, tag) in enumerate(zip(rules, protected_tags), start=1):
        assert rule["rulePriority"] == priority
        assert rule["selection"] == {
            "tagStatus": "tagged", "tagPatternList": [tag],
            "countType": "imageCountMoreThan", "countNumber": 1,
        }
        assert rule["action"] == {"type": "expire"}
    cleanup = rules[-1]
    assert cleanup["rulePriority"] == 3
    assert cleanup["selection"] == {
        "tagStatus": "any", "countType": "imageCountMoreThan", "countNumber": 5,
    }
    assert cleanup["action"] == {"type": "expire"}


def test_the_dump_bucket_is_private_and_encrypted():
    b = one("AWS::S3::Bucket")["Properties"]
    assert b["PublicAccessBlockConfiguration"] == {
        "BlockPublicAcls": True, "BlockPublicPolicy": True,
        "IgnorePublicAcls": True, "RestrictPublicBuckets": True}
    rule = b["BucketEncryption"]["ServerSideEncryptionConfiguration"][0]
    assert rule["ServerSideEncryptionByDefault"]["SSEAlgorithm"] == "AES256"
    assert b["OwnershipControls"]["Rules"] == [{"ObjectOwnership": "BucketOwnerEnforced"}]


# The USD 12 Budget and its stop action (research R7)

def test_the_budget_is_usd_12_a_month():
    data = one("AWS::Budgets::Budget")["Properties"]["Budget"]
    assert data["BudgetType"] == "COST" and data["TimeUnit"] == "MONTHLY"
    assert data["BudgetLimit"] == {"Amount": 12, "Unit": "USD"}


def test_the_budget_counts_usage_before_credits_and_refunds():
    # PR #62 review. IncludeCredit and IncludeRefund: "The default value is `true`" [read:
    # CloudFormation "AWS::Budgets::Budget CostTypes", 27 Nov 2026]. On the Free plan, usage is
    # paid from credits, so with the default the net cost stays near zero and the stop action
    # would not fire.
    data = one("AWS::Budgets::Budget")["Properties"]["Budget"]
    assert data["CostTypes"] == {"IncludeCredit": False, "IncludeRefund": False}


def test_the_budget_has_no_filter_because_the_domain_is_not_on_the_aws_bill():
    # T016 (D39): the domain is bought at Porkbun, outside AWS, so the AWS Budget never sees its
    # charge, and no filter is needed. A filter could not be added anyway: CreateBudget takes
    # "Either `FilterExpression` and `Metrics` or `CostFilters` and `CostTypes`, not both"
    # [read: Budgets API reference, 27 Nov 2026], and CostTypes keeps credits out (test above).
    data = one("AWS::Budgets::Budget")["Properties"]["Budget"]
    for key in ("FilterExpression", "Metrics", "CostFilters"):
        assert key not in data, key
    budget = TEXT[TEXT.index("  DnsRecord:"):TEXT.index("  BudgetActionRole:")]   # with its comment
    assert "Porkbun" in budget and "T016" not in budget   # the comment says why, not "later"


def test_the_deploy_follows_the_domain_steps_and_checks_the_default_vpc():
    # PR #62 review: the template needs the region's default VPC (it names no VPC or subnet).
    # PR #67 review: the T016 wait is settled (D39), so the deploy now follows the domain steps.
    tasks = (ROOT / "specs" / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")
    t019 = next(line for line in tasks.splitlines() if re.match(r"- \[[ x]\] T019 ", line))
    assert "default VPC" in t019 and "DOMAIN_STEPS.md" in t019
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    d35 = decisions[decisions.index("## D35."):]
    for needle in ("default VPC", "IncludeCredit", "hop limit"):
        assert needle in d35, needle
    assert "VpcId" not in TEXT and "SubnetId" not in TEXT   # the assumption the docs state


def test_the_budget_action_stops_the_instance_automatically():
    act = one("AWS::Budgets::BudgetsAction")["Properties"]
    assert act["ActionType"] == "RUN_SSM_DOCUMENTS" and act["ApprovalModel"] == "AUTOMATIC"
    assert act["NotificationType"] == "ACTUAL"
    assert act["ActionThreshold"] == {"Type": "PERCENTAGE", "Value": 100}
    ssm = act["Definition"]["SsmActionDefinition"]
    assert ssm == {"Subtype": "STOP_EC2_INSTANCES", "Region": {"Ref": "AWS::Region"},
                   "InstanceIds": [{"Ref": "Instance"}]}
    assert act["ExecutionRoleArn"] == {"Fn::GetAtt": ["BudgetActionRole", "Arn"]}
    assert act["Subscribers"] == [{"Type": "EMAIL", "Address": {"Ref": "AlertEmail"}}]


def test_the_budget_action_role_is_the_scoped_aws_managed_one():
    # The managed policy allows EC2 stop and start only through Systems Manager, and only the
    # AWS stop and start documents [read: its reference page]. The trust follows the Budgets
    # example: the budgets service, for this account's budgets only [read].
    props = role("BudgetActionRole")
    assert props["ManagedPolicyArns"] == [{"Fn::Sub": (
        "arn:${AWS::Partition}:iam::aws:policy/AWSBudgetsActions_RolePolicyForResourceAdministrationWithSSM")}]
    assert "Policies" not in props
    st = props["AssumeRolePolicyDocument"]["Statement"]
    assert len(st) == 1 and st[0]["Principal"] == {"Service": "budgets.amazonaws.com"}
    assert st[0]["Condition"] == {
        "StringEquals": {"aws:SourceAccount": {"Ref": "AWS::AccountId"}},
        "ArnLike": {"aws:SourceArn": {"Fn::Sub": "arn:${AWS::Partition}:budgets::${AWS::AccountId}:budget/*"}}}


# No personal data or secrets in the file (AGENTS.md rules 1 and 2)

def test_the_alert_email_is_a_hidden_parameter_and_no_address_is_in_the_file():
    assert PARAMS["AlertEmail"]["NoEcho"] is True
    assert "Default" not in PARAMS["AlertEmail"]
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", TEXT)


def test_no_secret_value_and_no_securestring_parameter_in_the_template():
    # The two SecureString parameters are made by the owner: CloudFormation does not support
    # that type [read, price-gate.md section 15].
    assert "AWS::SSM::Parameter" not in {r["Type"] for r in RESOURCES.values()}
    assert not re.search(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b", TEXT)
    for word in ("Password:", "SecretAccessKey", "AccessCode:"):
        assert word not in TEXT, word
    owner_ids = [p for p in ("GitHubOwner", "GitHubOwnerId", "GitHubRepoId") if "Default" in PARAMS[p]]
    assert owner_ids == []   # typed at "Create stack", like the email


def test_the_outputs_give_the_owner_what_the_next_steps_need():
    assert set(TEMPLATE["Outputs"]) >= {
        "InstanceId", "PublicIp", "PushRoleArn", "ImageRepositoryName", "DumpBucketName",
        "AccessCodeParameter", "DbPasswordParameter"}
