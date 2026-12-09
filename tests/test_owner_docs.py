"""The owner's step lists for AWS (M3 task T014): deploy/OWNER_STEPS.md, deploy/TEARDOWN.md and
deploy/RESTORE.md (FR-015, research R13 and R14).

The owner does every account step (AGENTS.md rule 7). Each step is one small line, and a button
name not yet checked on a real console says "from memory". Names in the guides are checked
against the files they refer to (the template, the workflow and the boot scripts), and steps that
must come in a certain order are checked by their numbers (PR #65 review).
"""
import re
from pathlib import Path

import pytest

from test_template import TEMPLATE

ROOT = Path(__file__).resolve().parent.parent
DEPLOY = ROOT / "deploy"
NAMES = ("OWNER_STEPS.md", "TEARDOWN.md", "RESTORE.md")
WORKFLOW = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")


def read(name):
    path = DEPLOY / name
    return path.read_text(encoding="utf-8") if path.exists() else ""


def steps(name):
    """The numbered step lines, in order."""
    return [l for l in read(name).splitlines() if re.match(r"^\d+\. ", l)]


def step_text(name, number):
    """The text of step `number`, or "" if there is no such step."""
    for line in steps(name):
        if line.startswith(f"{number}. "):
            return line
    return ""


def step_with(name, needle):
    """The number of the first step that contains `needle` (case-insensitive), or None."""
    for line in steps(name):
        if needle.lower() in line.lower():
            return int(line.split(".", 1)[0])
    return None


def ordered(name, *needles):
    """True if each needle's first step exists and comes before the next needle's first step."""
    numbers = [step_with(name, n) for n in needles]
    return None not in numbers and numbers == sorted(numbers) and len(set(numbers)) == len(numbers)


# --- Form -------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", NAMES)
def test_each_guide_has_numbered_one_line_steps(name):
    lines = steps(name)
    assert len(lines) >= 5, name
    numbers = [int(l.split(".", 1)[0]) for l in lines]
    assert numbers == list(range(1, len(numbers) + 1)), name   # 1, 2, 3, ... with no gap
    for line in lines:
        assert len(line) <= 400, line[:60]   # one small step, not a paragraph


@pytest.mark.parametrize("name", NAMES)
def test_unchecked_button_names_say_from_memory(name):
    text = read(name)
    assert "from memory" in text
    for line in steps(name):
        # A quoted console button or menu name on a step line must carry a marker: "(from
        # memory)", or "(from the guide" for a name read in an official guide but not yet seen on
        # screen (PR #67 review: both marks on one name read as a contradiction).
        if re.search(r'\*\*"[^"]+"\*\*', line):
            assert "(from memory)" in line or "(from the guide" in line, line[:80]
        assert "(from memory), the name in" not in line, line[:80]   # the old mixed form


@pytest.mark.parametrize("name", NAMES)
def test_no_email_address_secret_or_banned_word(name):
    text = read(name)
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    assert not re.search(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b", text)
    for word in ("production", "scalable", "—"):
        assert word not in text.lower(), word


@pytest.mark.parametrize("name", NAMES)
def test_time_estimates_are_tagged_as_inference(name):
    # A wait time is a guess until it is measured (PR #65 review).
    for line in steps(name):
        if re.search(r"\b\d+ minutes?\b", line):
            assert "[inference]" in line or "[tested]" in line or "[read" in line, line[:80]


@pytest.mark.parametrize("name", NAMES)
def test_plain_words(name):
    assert "lapse" not in read(name).lower()   # "ends without renewing" is clearer


# --- Names match the files they refer to ------------------------------------------------------

def test_owner_steps_give_every_template_parameter_without_a_default():
    text = read("OWNER_STEPS.md")
    required = [p for p, spec in TEMPLATE["Parameters"].items() if "Default" not in spec]
    assert required, "the template has no required parameter"
    for param in required:
        assert param in text, param
    assert "ExistingOidcProviderArn" in text   # left empty on purpose (T010)


@pytest.mark.parametrize("name", NAMES)
def test_every_output_the_guides_name_exists_in_the_template(name):
    outputs = set(TEMPLATE["Outputs"])
    used = set(re.findall(r"\b([A-Z][A-Za-z]+) output\b", read(name)))
    assert used <= outputs, used - outputs
    if name != "RESTORE.md":
        assert used, name


@pytest.mark.parametrize("name", NAMES)
def test_every_parameter_store_name_is_the_one_boot_sh_reads(name):
    boot = (DEPLOY / "boot.sh").read_text(encoding="utf-8")
    from test_boot import FILES, START   # procrisk-start reads image-tag (PR #71 review)
    start = FILES[START]["content"]
    used = set(re.findall(r"/proc-risk-assess/[a-z-]+", read(name)))
    for param in used:
        assert param in boot or param in start, param
    assert set(re.findall(r"/proc-risk-assess/[a-z-]+", boot)) <= used or name == "RESTORE.md"


@pytest.mark.parametrize("name", ("OWNER_STEPS.md", "TEARDOWN.md"))
def test_repository_variables_are_the_ones_the_workflow_reads(name):
    workflow_vars = set(re.findall(r"vars\.([A-Z_]+)", WORKFLOW))
    assert workflow_vars == {"ECR_REPOSITORY"} and set(re.findall(r"secrets\.([A-Z_]+)", WORKFLOW)) == {"AWS_PUSH_ROLE_ARN"}
    for var in workflow_vars | {"AWS_PUSH_ROLE_ARN"}:
        assert f"`{var}`" in read(name), var


def test_every_visit_gets_a_new_access_code_before_the_start():
    """The owner asked for this reminder, so nobody forgets it later (5 Dec 2026)."""
    text = read("VISIT.md")
    assert text.index("new access code") < text.index("/proc-risk-assess/access-code") < text.index("Start instance") < text.index("Stop instance")
    assert "`VISIT.md`" in read("OWNER_STEPS.md")


def test_the_workflow_name_and_the_dump_name_match_the_files():
    assert re.search(r"^name: checks$", WORKFLOW, re.M)
    assert '**"checks"**' in read("OWNER_STEPS.md")
    restore = (DEPLOY / "restore_db.sh").read_text(encoding="utf-8")
    assert "/filings.dump" in restore
    for name in NAMES:
        assert "filings.dump" in read(name), name


# --- OWNER_STEPS.md ---------------------------------------------------------------------------

def test_owner_steps_start_after_the_domain_steps_and_check_the_default_vpc():
    text = read("OWNER_STEPS.md")
    assert "default VPC" in text   # PR #62 review, T019 note
    # T016 (D39): no Budget filter is needed, so the guide waits for the domain steps instead.
    assert "DOMAIN_STEPS.md" in text and "Budget filter" not in text


def test_owner_steps_create_both_parameters_as_securestring_from_a_random_command():
    text = read("OWNER_STEPS.md")
    for name in ("/proc-risk-assess/access-code", "/proc-risk-assess/db-password"):
        assert name in text, name
    assert "SecureString" in text and "secrets.token_urlsafe(24)" in text   # research R6
    assert "never change" in text.lower()   # the password is set once (D36)
    # Where to read the access code again. The AWS guide names the button "Show" [read:
    # Parameter Store "Create a parameter (console)", 27 Nov 2026].
    assert '**"Show"** (from the guide' in text and "Show decrypted value" not in text


def test_owner_steps_skip_the_parameters_when_they_already_exist():
    # A rebuild after TEARDOWN steps 1 to 7 keeps the parameters (PR #65 review).
    line = step_text("OWNER_STEPS.md", step_with("OWNER_STEPS.md", "Parameter Store"))
    assert "already exist" in line


def test_owner_steps_read_the_github_ids_with_a_command_that_works_in_powershell():
    # Unquoted, PowerShell reads {owner} as a script block and gh fails [tested, PR #65 review].
    command = "gh api 'repos/{owner}/supplier-risk-demo' --jq '.owner.login, .owner.id, .id'"
    for number in (9, 49):
        assert command in step_text("OWNER_STEPS.md", number)


def test_owner_steps_tick_the_iam_box_on_the_configure_stack_options_page():
    # The box is under Capabilities on "Configure stack options" [read: CloudFormation User Guide,
    # 27 Nov 2026], not on the review page (PR #65 review).
    options = step_with("OWNER_STEPS.md", "Configure stack options")
    assert options, "no step for the Configure stack options page"
    line = step_text("OWNER_STEPS.md", options)
    # T019: the console showed other words than the guide [tested by the owner, seen in a
    # screenshot, 28 Nov 2026].
    assert '"I acknowledge that AWS CloudFormation might create IAM resources."' in line
    assert "this template may create" not in line
    assert "[tested by the owner, seen in a screenshot" in line
    submit = step_text("OWNER_STEPS.md", step_with("OWNER_STEPS.md", '"Submit"'))
    assert "acknowledge" not in submit.lower()
    assert ordered("OWNER_STEPS.md", "Stack name", "Configure stack options", '"Submit"')


def test_owner_steps_check_the_system_log_for_the_unit_before_the_stop():
    # "finished" alone also appears after a failed command [inference], so the log check looks
    # for the start unit and for failures, and the stop comes only after it (D37).
    log = step_with("OWNER_STEPS.md", "Get system log")
    check = step_with("OWNER_STEPS.md", "Created symlink")
    stop = step_with("OWNER_STEPS.md", '"Stop instance"')
    assert log and check and stop
    assert log <= check < stop
    line = step_text("OWNER_STEPS.md", check)
    for needle in ("procrisk.service", "Failed", "scripts_user", "runcmd"):
        assert needle in line, needle
    assert "latest" in step_text("OWNER_STEPS.md", log).lower()   # Nitro instances only, t4g is one


def test_owner_steps_set_the_repository_variables_and_run_the_first_push():
    text = read("OWNER_STEPS.md")
    assert ordered("OWNER_STEPS.md", '"Stop instance"', "`AWS_PUSH_ROLE_ARN`", "`ECR_REPOSITORY`",
                   '"Run workflow"')
    assert '"New repository secret"' in step_text("OWNER_STEPS.md", step_with("OWNER_STEPS.md", "`AWS_PUSH_ROLE_ARN`"))
    for var in ("`AWS_PUSH_ROLE_ARN`", "`ECR_REPOSITORY`"):
        line = step_text("OWNER_STEPS.md", step_with("OWNER_STEPS.md", var))
        assert "edit" in line.lower(), var   # a rebuild keeps the variables (PR #65 review)
    assert "immutable" in text.lower()   # a re-run for the same commit fails (T019 note)
    wait = step_text("OWNER_STEPS.md", step_with("OWNER_STEPS.md", "immutable"))
    assert "[inference]" in wait and "no image was pushed" in wait


def test_owner_steps_upload_the_dump_after_the_hash_check():
    text = read("OWNER_STEPS.md")
    assert "SHA-256" in text
    assert ordered("OWNER_STEPS.md", "Get-FileHash", "DumpBucketName output")
    line = step_text("OWNER_STEPS.md", step_with("OWNER_STEPS.md", "Get-FileHash"))
    assert "case" in line.lower()   # Get-FileHash prints capitals
    assert "data\\dump\\filings.dump" in line   # where T015 made it (PR #66 review)


def test_owner_steps_choose_the_image_tag_after_the_first_push_and_for_each_release():
    # Security review 2, finding 1: the instance runs only the commit the owner chose.
    assert ordered("OWNER_STEPS.md", "push-image", "/proc-risk-assess/image-tag", "DumpBucketName")
    step = step_text("OWNER_STEPS.md", step_with("OWNER_STEPS.md", "/proc-risk-assess/image-tag"))
    assert "type String (not SecureString)" in step and "commit" in step
    later = read("OWNER_STEPS.md")[read("OWNER_STEPS.md").index("## Later"):]
    assert "image-tag" in later and "release" in later   # how a new release reaches the server
    teardown = step_text("TEARDOWN.md", step_with("TEARDOWN.md", "Parameter Store"))
    assert "/proc-risk-assess/image-tag" in teardown
    # PR #71 review: choose a reviewed commit, not the head of main; check that every new commit
    # came through a merged pull request and read the whole diff; check ECR has the image.
    text = read("OWNER_STEPS.md")
    assert "git rev-parse origin/main" not in text
    for needle in ("git log --oneline", "git diff", "Merge pull request", "ImageRepositoryName"):
        assert needle in text, needle
    assert ordered("OWNER_STEPS.md", "git log --oneline", '"Elastic Container Registry"',
                   "/proc-risk-assess/image-tag")
    assert "stop it and start it again" in later and "newest 5 images" in later
    assert "newest image" not in read("RESTORE.md")   # it is the chosen image now


def test_owner_checks_the_pinned_ami_and_both_images_before_changes():
    later = read("OWNER_STEPS.md").split("## Later", 1)[1]
    assert "CurrentAmiId" in later
    assert "If Instance appears" in later
    assert "52ebe38" in later and "285d407" in later
    assert "neither tag nor its digest" in later


def test_the_chosen_image_tag_is_a_recorded_decision():
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    d41 = decisions[decisions.index("## D41."):]
    for needle in ("/proc-risk-assess/image-tag", "D37", "ecr:DescribeImages", "ParameterNotFound"):
        assert needle in d41, needle


def test_owner_steps_warn_before_a_later_stack_update_and_about_the_known_traps():
    # Security review 2, finding 5: an update reads the newest AMI again, and a new ImageId
    # replaces the instance [read: CloudFormation pages, 27 Nov 2026]. Finding 9: the OIDC
    # subject, the Budget action and the account ID.
    text = read("OWNER_STEPS.md")
    later = text[text.index("## Later"):]
    for needle in ("change set", "Replacement for the Instance", "stop and ask",   # finding 5
                   "wildcard", "only once a month", "account ID", "run log"):     # finding 9
        assert needle in later, needle
    # PR #70 review: stop on "Conditional" too, only rule 11 tags, and the slow first boot in
    # standard CPU mode (no launch credits, so the first boot runs at the baseline).
    assert "True or Conditional" in later
    # Security review 2, finding 10: nothing applies system updates, so the guide says when to
    # rebuild on a newer Amazon Linux image.
    assert "security updates" in later and "rebuild" in later
    # PR #73 review: the lighter path (Update stack, which replaces only the Instance), and the
    # pinned container images, which a rebuild does not update.
    updates = next(l for l in later.splitlines() if "security updates" in l)
    assert '"Update stack"' in updates and "change set" in updates and "pinned" in updates
    assert "TEARDOWN.md steps 1 to 7" not in updates
    # Security review 2, finding 2: what to do if a compromise is suspected.
    assert '"Revoke active sessions"' in later and "Elastic IP" in later
    # PR #72 review: the revoke steps one at a time, the role by its logical ID, the page's own
    # words with [read], do not switch it on again, the drift, and a restart after a replacement.
    for needle in ('"Roles"', '"Revoke sessions"', "InstanceRole", "I acknowledge",
                   "do not switch it on again", "AWSRevokeOlderSessions", "restart it once"):
        assert needle in later, needle
    assert "[inference: likely]" not in later
    assert "[memory" not in later
    assert "slow first boot" in later and "launch credits" in later


def test_the_source_ip_rule_and_the_budget_choice_are_a_recorded_decision():
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    d42 = decisions[decisions.index("## D42."):]
    for needle in ("aws:SourceIp", "APPLY_IAM_POLICY", "leave out", "aws:ViaAWSService",
                   "forward access sessions"):
        assert needle in d42, needle
    review = (ROOT / "docs" / "security" / "review-2.md").read_text(encoding="utf-8")
    assert "only a replacement" in review   # PR #72 review: the first create is safe


# --- TEARDOWN.md ------------------------------------------------------------------------------

def test_teardown_deletes_the_variables_first_then_empties_storage_then_deletes_the_stack():
    # A merge between emptying the repository and deleting the stack would push a new image, and
    # the stack delete fails on a repository that is not empty (PR #65 review).
    assert ordered("TEARDOWN.md", "`AWS_PUSH_ROLE_ARN`", '"Empty"', "Elastic Container Registry",
                   "Delete stack")


def test_teardown_marks_every_step_that_cannot_be_undone():
    for needle in ("Delete stack", "Hosted zones", '"Empty"', "Elastic Container Registry"):
        line = step_text("TEARDOWN.md", step_with("TEARDOWN.md", needle))
        assert "cannot be undone" in line, needle


def test_teardown_explains_the_hosted_zone_risk_and_lets_the_owner_keep_it():
    zone = step_with("TEARDOWN.md", "Hosted zones")
    choice = step_text("TEARDOWN.md", step_with("TEARDOWN.md", "Choose first whether to keep"))
    for needle in ("take over", "name servers", "keep"):
        assert needle in choice, needle
    refuses = step_text("TEARDOWN.md", zone + 1)
    assert "NS" in refuses and "SOA" in refuses
    # T016 (D39), PR #67 review: before the zone goes, Porkbun stops pointing the domain at it,
    # with Porkbun's own button [read: Porkbun help article 63], and a check that it worked.
    assert ordered("TEARDOWN.md", "Choose first whether to keep", '"Use Our Default Nameservers"',
                   "Resolve-DnsName", "Hosted zones")


def test_teardown_removes_the_leftovers_and_checks_billing():
    text = read("TEARDOWN.md")
    for needle in ("/proc-risk-assess/access-code", "/proc-risk-assess/db-password", "auto-renew",
                   "Billing", "ends without renewing", "yearly"):
        assert needle in text, needle
    # T016 (D39): the domain is at Porkbun, and the Billing console's name is read from the AWS
    # Billing guide.
    renew = step_text("TEARDOWN.md", step_with("TEARDOWN.md", "auto-renew"))
    assert "Porkbun" in renew and '"Disable Auto Renew"** (from the guide' in renew
    assert "Registered domains" not in renew
    assert '"Billing and Cost Management"** (from the guide' in text
    oidc = step_text("TEARDOWN.md", step_with("TEARDOWN.md", "DELETE_COMPLETE"))
    assert "OIDC provider" in oidc and "if the stack made it" in oidc


def test_teardown_deletes_the_bucket_the_console_made_for_the_template():
    # T019: "Upload a template file" made a bucket starting with cf-templates- [tested by the
    # owner, seen in a screenshot]. The stack did not make it, so the stack delete leaves it.
    number = step_with("TEARDOWN.md", "cf-templates-")
    assert number, "no step for the cf-templates- bucket"
    line = step_text("TEARDOWN.md", number)
    for needle in ("cannot be undone", '"Empty"', "did not make it", "only this demo's template",
                   "Create a stack from the CloudFormation console"):
        assert needle in line, needle
    # PR #80 review, finding 8: one deletion per step, each starting with "This deletes" and
    # naming its confirmation (from memory).
    delete = step_text("TEARDOWN.md", number + 1)
    for one in (line, delete):
        assert one.startswith(f"{one.split('.', 1)[0]}. This deletes"), one[:60]
        assert "confirmation" in one and "(from memory)" in one, one[:60]
    assert '"Delete"' in delete and '"Delete"' not in line
    assert ordered("TEARDOWN.md", "DELETE_COMPLETE", "cf-templates-", "Choose first whether to keep")
    # The new step moves the later numbers up by one, and every pointer must follow.
    choice = step_text("TEARDOWN.md", step_with("TEARDOWN.md", "Choose first whether to keep"))
    billing = step_with("TEARDOWN.md", '"Billing and Cost Management"')
    assert f"skip to step {billing} " in choice
    zone = step_with("TEARDOWN.md", "Hosted zones")
    assert f"Then try step {zone} again" in step_text("TEARDOWN.md", zone + 1)
    assert f"TEARDOWN.md steps {zone} and {zone + 1}" in read("RESTORE.md")


# --- RESTORE.md -------------------------------------------------------------------------------

def test_restore_rebuilds_from_the_kept_dump_and_covers_the_special_cases():
    text = read("RESTORE.md")
    assert "OWNER_STEPS.md" in text and "Get-FileHash" in text   # check the kept dump first
    assert "restart" in text.lower() and "/health" in text   # PR #53 review
    assert "pgdata" in text and "password" in text   # D36: the password changes only with a new volume
    assert "user data" in text and "new instance" in text   # D37
    assert "every value that boot.sh sets" in text   # running restore_db.sh by hand
    assert "Let's Encrypt" in text   # a rebuild asks for a new certificate


def test_restore_connects_with_the_session_manager_option_the_console_shows():
    # T020: the Connect page has option cards, not a "Session Manager" tab [tested by the owner,
    # seen in a screenshot, 28 Nov 2026].
    line = step_text("RESTORE.md", step_with("RESTORE.md", '"Connect"'))
    for needle in ('"SSM Session Manager"', '"In web browser"', "[tested by the owner"):
        assert needle in line, needle
    assert "**\"Session Manager\"** tab" not in line
    # PR #80 review, finding 9: the button's place and the new tab carry a tag too.
    tail = line.split('"In web browser"', 1)[1]
    assert "at the bottom (from memory)" in tail and "browser tab [tested by the owner" in tail


def test_restore_rebuild_keeps_existing_parameters_and_moves_the_domain_to_a_new_account():
    text = read("RESTORE.md")
    assert "already exist" in text
    assert "name servers" in text and "domain" in text   # the zone stays in the old account
    # T016 (D39): the domain stays at Porkbun. A new account needs a new zone and its name servers.
    new_account = step_text("RESTORE.md", step_with("RESTORE.md", "In a new account, the domain"))
    assert "Porkbun" in new_account and "DOMAIN_STEPS.md" in new_account


def test_restore_checks_the_dump_is_in_the_bucket_before_deleting_the_database():
    volume = step_with("RESTORE.md", "docker volume rm")
    assert volume
    assert "cannot be undone" in step_text("RESTORE.md", volume)
    # boot.sh restores the dump into the new empty volume, so the dump must be in the bucket.
    check = step_with("RESTORE.md", "`filings.dump` is in the bucket")
    assert check and check < volume


def test_restore_says_a_reboot_starts_a_new_period_and_a_new_stop():
    reboot = step_text("RESTORE.md", step_with("RESTORE.md", '"Reboot instance"'))
    assert "spending period" in reboot and "4-hour" in reboot


# --- Results of T019 and T020 (28 Nov 2026) ---------------------------------------------------

def test_the_t019_and_t020_results_are_recorded():
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    assert "## D47." in decisions, "no D47 entry"
    start = decisions.index("## D47.")
    end = decisions.find("\n## D", start + 1)
    d47 = decisions[start:end if end != -1 else len(decisions)]   # PR #80 review, finding 11
    # T019: the stack, the image, the release, the dump, and the Secrets Manager question.
    for needle in ("CREATE_COMPLETE", "64aada5", "100.46 MB", "/proc-risk-assess/image-tag",
                   "SHA-256", "cf-templates-", "No secrets", "USD 0.00"):
        assert needle in d47, needle
    # T020 so far: the start, the five questions with their cost, memory, and the 4-hour stop.
    for needle in ("A-aud-AAPL", "A-emp-AAPL", "B-rev-AAPL", "R-mention-INTC-intel-14a", "D-tsmc",
                   "0.064915", "414 MiB", "SC-001", "SC-002", "SC-005", "FR-006",
                   "19:05:48", "19:10:18"):
        assert needle in d47, needle
    assert d47.count("[tested by the owner, seen in a screenshot") >= 4
    d46 = decisions[decisions.index("## D46."):decisions.index("## D47.")]
    assert "(Settled in D47: no secret, and USD 0.00.)" in d46 and "(Done in D47.)" in d46
    # The account IDs and the access code stay out of the repository.
    assert "arn:aws:iam::" not in d47 and "access code is" not in d47.lower()
    assert not re.search(r"(?<!\d)\d{12}(?!\d)", d47)   # no 12-digit account number
    # PR #80 review findings 1 to 5 and 10, and the author's extra findings A and B.
    bullets = {b.split("**")[1]: b for b in re.findall(r"^- \*\*[^*]+\*\*.*$", d47, re.M)}
    stop = bullets["4-hour stop (FR-006):"]
    assert "`/health` stopped answering" in stop and '"Stopped"' in stop   # T023: owner's check
    assert "the instance stopped itself" not in stop
    memory = bullets["Memory:"]
    assert "96.8" in memory and "191.4" in memory and "peak on the instance was not measured" in memory
    assert "the owner's report" in bullets["Start (SC-002):"]
    five = bullets["Five questions (SC-001, SC-005):"]
    assert "phone" in five and "the owner's own estimates" in five
    assert "64aada52b1560c4081c3b3e74dfc1d50e508d048" in bullets["First image:"]
    assert "read from the screenshots" not in d47 and "come from screenshots" not in d47
    for needle in ('"about USD 0.14 at most"', "as the API reports it", "about USD 0.15"):
        assert needle in d47, needle
    build_log = (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8")
    idle = next(l for l in build_log.splitlines() if "During the T020 4-hour stop test" in l)
    assert idle.startswith("| 28 Nov, 15:40 to 18:44 (`Get-Date`)") and "pushed on" not in idle
    tasks = (ROOT / "specs" / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")
    t019 = next(l for l in tasks.splitlines() if re.match(r"- \[[ x]\] T019 ", l))
    assert t019.startswith("- [x] T019") and "Done 28 Nov 2026 (docs/DECISIONS.md D47)" in t019
    t020 = next(l for l in tasks.splitlines() if re.match(r"- \[[ x]\] T020 ", l))
    # T020 stayed open until D57: the manual stop, the next-day cost and two checks moved from T019.
    assert t020.startswith("- [x] T020") and "D47" in t020   # closed on 30 Nov 2026 (D57)
    for needle in ("manual stop", "next day", "`docker version`", "before credits"):
        assert needle in t020.split("D47", 1)[1], needle
    # The 46-hour budget ("Approve 4 hours", 28 Nov 2026) is recorded in both places.
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "about 46 hours" in agents and '"Approve 4 hours", 28 Nov 2026' in agents
    assert "the DNS wait (specs/002-aws-deploy/tasks.md, Estimate). It was raised again" in agents
    assert "**about 46 hours** (\"Approve 4 hours\")" in tasks


def test_the_last_budget_raise_is_recorded():
    # "Approve 1.5 hours", 28 Nov 2026, at 45.31 hours: the README cost, T023 and the next
    # switch-on. The clock pauses until the next-day Billing reading.
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "about 47.5 hours" in agents and '"Approve 1.5 hours", 28 Nov 2026' in agents
    tasks = (ROOT / "specs" / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")
    assert "**about 47.5 hours** (\"Approve 1.5 hours\")" in tasks
    assert "45.31 hours" in tasks and "Claude asks again before going much past 47.5 hours" in tasks


def test_owner_steps_move_the_image_builds_to_supplier_risk_demo():
    # Publishing step 16, the owner's choice "Move to new repo" (9 Dec 2026). The stack update
    # can propose instance replacement. The owner must stop at the preview in that case.
    text = read("OWNER_STEPS.md")
    head = "## Move the image builds to supplier-risk-demo"
    assert head in text
    move = text.split(head, 1)[1].split("\n## ", 1)[0]
    for s in ("GitHubRepoId", "Replacement", "PushRole", "AWS_PUSH_ROLE_ARN", "ECR_REPOSITORY",
              "proc-risk-assess-demo", "steps 28 to 31", "gh api 'repos/{owner}/supplier-risk-demo'",
              "Use existing value", "git log --first-parent --oneline origin/main"):
        assert s in move, s
    stop_rule = step_text("OWNER_STEPS.md", 55).removeprefix("55. ").split(". ", 1)[0]
    assert stop_rule.startswith("Stop unless ")
    assert "and Replacement False for each row" in stop_rule
