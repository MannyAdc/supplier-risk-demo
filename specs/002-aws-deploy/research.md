# Research: Run the filings demo on AWS (M3)

All prices: `price-gate.md` (official AWS sources, read 26 Nov 2026 by a research agent. The EC2 prices also match the price list read on 25 Nov, and the PR #35 reviewer re-checked six of them). Tags: [read], [tested], [inference]. Revised after the PR #35 review (11 findings).

## R1. Compute: one t4g.small instance, off by default

- **Decision**: one EC2 t4g.small (2 vCPU burstable, 2 GiB, arm64), on-demand, Sydney. Stopped except when the owner switches it on (option C, spec Assumptions).
- **Rationale**: t4g.small is on the official Free Tier eligible list [read: ec2-free-tier-usage.html]. USD 0.0212 per hour [read: price list]. A stopped instance has no instance charge, only its disk [read: EC2 stop/start doc]. The local database uses about 201 MiB idle [tested, `docker stats`, 26 Nov], so 2 GiB is likely enough for the database and the API [inference]. Stage 2 measures the API's memory before the deploy, and adds a small swap file if needed. The pgvector image has arm64 builds [read: Docker Hub tags].
- **Alternatives**: t4g.medium (4 GiB, USD 0.0424) is not on the eligible list, and no official page says whether the Free plan blocks it [not read]. t3.small (x86, USD 0.0264) is eligible and costs more. A container service (ECS, App Runner) or Lambda was not priced and adds moving parts.

## R2. Database: Postgres in a container on the same instance

- **Decision**: the existing `pgvector/pgvector:pg18` container, its data on the instance's gp3 disk. Its port is not published outside the Docker network.
- **Rationale**: same image and settings as local, so answers match (FR-001). No extra hourly charge. gp3 costs USD 0.096 per GB-month [read].
- **Alternatives**: RDS db.t4g.micro (USD 0.025 per hour, gp3 USD 0.138 per GB-month [read]) supports pgvector, but ships pgvector 0.8.2, not 0.8.7 as local [read], costs more, and is a second thing to start and stop.

## R3. Loading the data once

- **Decision**: a `pg_dump` of the local database (custom format) goes to a private S3 bucket. The instance restores it once through its role. The dump stays in S3 as the restore copy.
- **Rationale**: no new SEC download and no paid embedding (FR-002). S3 Standard costs USD 0.025 per GB-month, USD 0.0055 per 1,000 PUT requests and USD 0.0044 per 10,000 GET requests, Sydney [read: price list, PR #35 review]. The dump is 76.0 MiB [tested, T015, D38], so it costs about USD 0.002 a month. The few requests cost well under USD 0.01.
- **Alternatives**: rebuild from the scripts on the instance (needs SEC downloads and about USD 0.25 of embeddings again). Copy over SSH (needs an open port 22 and a key pair).

## R4. Image build and delivery

- **Decision**: GitHub Actions builds the API image for linux/arm64 on every pull request (build only, no push). On `main`, a push job runs only after the tests, the secret scan and the arm64 build and the package audit pass (`needs: [tests, secret-scan, image-arm64, audit]`, PRs #59 and #61). Since D116 the three checks are one job: `needs: [tests-and-scans, image-arm64]`. It gets AWS access through GitHub's OIDC provider (`permissions: id-token: write` for that job only), and pushes to one private ECR repository. No AWS key is stored in GitHub.
- **Trust scope**: the original setup used audience `sts.amazonaws.com` and subject `repo:<owner>@<owner id>/proc-risk-assess-demo@<repository id>:ref:refs/heads/main` (D35, price-gate section 16). The current trust uses the same subject format for `supplier-risk-demo` and its repository ID (D136, D137). The GitHub account name and both numeric IDs are stack parameters. The push permission remains scoped to one ECR repository.
- **Rationale**: FR-011. The original estimate was at most about USD 0.05 a month for five images at USD 0.10 per GB-month [read]. The amd64 image is 96 MiB compressed [tested, T015, D38]. The arm64 image is 100.46 MB in ECR [tested by the owner, seen in a screenshot, T019, D47]. ECR to EC2 in the same region is free [read]. D137 also protects two exact tags that can fall outside the newest five.
- **Settled in T016**: the 500 MB first-year allowance most likely does not apply, because Free plan accounts "only have `Always Free` offerings active" [read: Billing guide, 27 Nov 2026], so storage is paid from credits, as the cost table already assumes (price-gate.md section 17). IAM and the OIDC provider have no additional charge [read, price-gate.md section 15].
- **Alternatives**: GitHub's own registry (its private storage allowance not read), or build on the instance from a git checkout (needs a deploy key on the instance).

## R5. Credentials and settings on the instance

- **Decision**: an IAM role attached to the instance. It allows only: `bedrock:InvokeModel` on the two models used, `ssm:GetParameter` on the two parameters below and on the chosen image tag (security review 2, finding 1), `s3:GetObject` on the dump, pulling from the one ECR repository, and the core Systems Manager permissions that Session Manager needs (R12). AWS has a managed policy for those, which is read before stage 2 (open question 10). No access key anywhere (FR-010).
- **Parameters** (standard SecureString, AWS managed key `aws/ssm`): the access code, and the database password. Both are read at boot and passed to the containers as environment settings. Neither is written to disk in the repository or a log.
- **Laptop leftovers** (PR #35 review, finding 6):
  - `api.py` line 245 defaults `profile_name` to "proc-risk-assess". On the instance, no profile exists. Stage 2 changes it to use a profile only when `AWS_PROFILE` is set, and otherwise the default credential chain, which finds the instance role [inference: boto3's default chain, to test in stage 2]. Done in T006 (the code is now `aws_session()`): the default chain ends with the instance metadata provider [read: botocore 1.44.10 `credentials.py`, `create_credential_resolver`, 26 Nov 2026]. botocore also reads `AWS_DEFAULT_PROFILE` and `AWS_PROFILE` from the environment itself, so blank values are removed first, and a non-blank `AWS_DEFAULT_PROFILE` must not be set on AWS (PR #48 review) [tested: offline, with the real boto3]. That the instance role is really found is tested only at the first switch-on (T020).
  - Containers reach the instance role through the instance metadata service. The EC2 guide says "In a container environment, a hop limit of `1` can cause issues" [read], so the template sets the hop limit to 2 (R14).
- **Rationale**: AGENTS.md rule 1 and constitution IV. The roles are defined in the CloudFormation template (R14), and the owner deploys it. The two SecureString parameters are created by the owner in the console, because CloudFormation does not support SecureString [read].

## R6. Access code

- **Decision**:
  - The code is generated at random (at least 128 bits, for example 24 characters from a secure random generator), not chosen by hand. The owner generates it with a one-line command given in stage 2, and stores it in Parameter Store.
  - Every endpoint that can cause a paid call needs the code: `POST /ask` and `POST /search`. `/docs` and `/openapi.json` are switched off in the deployed app.
  - The API compares the code in constant time, and refuses a wrong or missing code before any model or embedding call (HTTP 401).
- **Failed tries**: behind the web server that handles HTTPS (R9), every request reaches the API from the same local address, so a per-address lockout would lock out the visitor (PR #35 review, finding 3). With a random 128-bit code, guessing is not practical, so the API uses a **global** slow-down instead: after 20 failed tries in a minute, every failed try waits 2 seconds. A valid code is never blocked. No forwarded-address header is trusted.
- **Rationale**: FR-004. Standard parameters and their standard API calls cost nothing [read]. The AWS managed key has no storage charge, and the first 20,000 KMS requests a month are free [read].
- **Alternatives**: Secrets Manager costs USD 0.40 per secret per month [read].

## R7. Automatic stop after 4 hours

- **Decision**: the operating-system shutdown for 4 hours later is scheduled by a separate unit that does not depend on the boot script, so it does not wait for parameters or the image. As built (D37), `procrisk-stop.service` does it on every boot, and the first boot also runs `shutdown -h +240` from user data. boot.sh itself does not schedule it. So a failed pull or restore cannot leave the instance running. Backstop: an AWS Budgets action that stops the instance when the month's cost passes USD 12.
- **Rationale**: an EBS-backed instance stops by default when it is shut down from the operating system [read: EC2 "Change instance initiated shutdown behavior", PR #35 review]. This meets FR-006 at no cost, with no extra owner step at each start. Budget actions can stop EC2 instances, and the first two action-enabled budgets are free [read]. They react to cost, not time, and billing data lags, so they are a backstop only [inference]. The Budget action needs its own IAM role that may stop this one instance. The template defines it (R14), and IAM has no additional charge (price-gate.md section 15).
- **Alternatives**: EventBridge Scheduler with a universal target `ec2:StopInstances` (free under 14 million invocations [read], but it would need a new schedule at each start, and the target is untested).

## R8. Spending limits (revised, PR #35 review finding 1)

- **Model spending** is refused before the call, at three levels:
  - Per question: USD 0.25 at Level 3 (existing). For Levels 0 to 2, the API reserves the worst-case cost from the token limits, as Level 3 already does.
  - Per switch-on period: USD 1.
  - Per calendar month: USD 3.
  - The period and month totals live in a small Postgres table (`spend_log`: time, level, cost), so the month total survives a restart. The period starts at `PERIOD_START`, which boot.sh will set to the instance boot time (T013), so on AWS the period total also survives an API restart. Without it (the laptop), the period starts with the process (corrected in PR #54).
  - One budget object is shared by all requests, so it takes a lock around each reservation (FastAPI runs requests in a thread pool, and `RunBudget` is not thread-safe today, PR #35 review finding 10). Later (T002): as built, a budget covers one question at Level 3, and one call at Levels 0 to 2 and on /search. The reservations use a Postgres advisory lock.
  - A question first needs room under its own cap, then the period cap, then the month cap. The smallest one decides.
- **Compute spending** cannot be refused per call. It is bounded by the 4-hour stop and by the owner's starts. With the Elastic IP chosen in R9, the fixed costs are about USD 5.24 a month (IP USD 3.65 around the clock, disk USD 1.54, image and dump storage USD 0.05 with the dump size measured in T015). At 20 starts of 4 hours, compute adds USD 1.70 (80 hours of t4g.small), so about USD 6.93 [inference from read prices]. With DNS (USD 0.50) and the USD 3 model cap, the worst normal month with all limits working is about USD 10.43, under the USD 12 Budget stop action. The domain is bought at Porkbun for USD 11.81 a year, outside AWS, so its charge never reaches the Budget (T016, D39). The earlier idea, a Route 53 domain left out by a Budget filter, does not work: a filter cannot be combined with the setting that keeps credits out [read: Budgets CreateBudget page, 27 Nov 2026].
- **Rationale**: FR-007 and SC-003, revised.

## R9. HTTPS and the link

**Decision (owner, 26 Nov 2026): option B, "Domain and fixed IP".** An Elastic IP gives the instance the same address at every start. A domain name points to it. A web server on the instance (for example Caddy) gets and renews a free Let's Encrypt certificate and forwards to the API. Read since: AWS credits cannot pay for a Route 53 domain, and the Free plan says "No charges incur during usage" [read, 27 Nov 2026]. So the domain is bought at Porkbun (USD 11.81 a year), and DNS stays in a Route 53 hosted zone (USD 0.50 a month) that the owner makes by hand (owner's choice, 27 Nov 2026, D39). Caddy's automatic HTTPS needs the A record and ports 80 and 443, which the template provides [read: Caddy docs, price-gate.md section 17]. The options as compared:

The auto-assigned public IP changes at each start [read], and the project has no domain. Without HTTPS, the access code and answers travel unencrypted.

| Option | What it is | Cost | Trade-off |
|---|---|---|---|
| A | A Cloudflare quick tunnel started on the instance. It gives an HTTPS address that changes at each start. | No AWS cost. Cloudflare's terms not read. | No inbound port at all. A third party decrypts the traffic. Quick tunnels are meant for testing [inference, not read]. The owner sends the new link before each switch-on. |
| B | A domain, an Elastic IP and a free certificate (for example Caddy with Let's Encrypt on the instance) | Elastic IP USD 0.005 per hour, even when stopped, about USD 3.65 a month [read]. Domain price not read when compared (now USD 11.81 a year at Porkbun, D39). | The common practice [inference]. A fixed, branded link. Ports 80 and 443 open. |
| C | Plain HTTP to the changing IP | None | The code is sent unencrypted. Acceptable only if the code is changed after each switch-on. Port 8000 open. |

Claude's earlier recommendation was A for cost and the smallest attack surface, or B for the common, polished setup [inference]. The owner chose B.

## R10. The question page

- **Decision**: one static HTML page with a little JavaScript, served by the API. It has a code field, a question box, a level choice, and the answer with quotes, quote checks, filings, route and cost (FR-003). No build step.
- **Starting state** (spec edge case): until the database answers, `GET /health` reports "starting" and `/ask` returns HTTP 503 "The demo is starting. Try again in a minute." The page shows that message.
- **Rationale**: the owner chose a minimal page in M3 (Q1 A). A fuller React UI stays a later milestone.

## R11. Version and health

- **Decision**: the image gets the git commit as a build argument. `GET /version` returns it. `GET /health` stays, with the "starting" state added.

## R12. Network rules (PR #35 review, finding 4)

- No database port is published outside the Docker network.
- No port 22. The owner reaches the instance, when needed, through Session Manager, which has no additional charge for EC2 instances [read: Systems Manager pricing page, PR #35 review].
- Inbound: ports 80 and 443 only (R9 option B). Port 80 serves only the certificate check and a redirect to HTTPS. The API's own port is not published outside the instance.
- Outbound: HTTPS to AWS services and to Let's Encrypt.

## R13. Pausing, ending and restoring (spec edge case, FR-015)

- **What costs money while nothing runs:** the Elastic IP (USD 3.65 a month, also while stopped), the disk (about USD 1.54), the image and the dump (about USD 0.05), the hosted zone (USD 0.50), and the domain (USD 11.81 a year, paid to Porkbun). Stopping the instance alone does not bring the cost to zero [read: EIP and EBS prices].
- **Teardown** (to stop recurring costs): release the Elastic IP, terminate the instance and delete its disk, delete the ECR image and the S3 dump, and delete the Budget and parameters. Then the AWS cost is zero [inference from the read prices]. The domain costs nothing more until its renewal date, and the owner can turn off its auto-renew at Porkbun. With the template, teardown is mostly "Delete stack" (R14). Stage 2 writes the full steps, including the parts outside the stack, in `deploy/TEARDOWN.md`.
- **Restore**: everything needed to rebuild is kept outside AWS: the code and deploy files in the repository, and a copy of the database dump on the owner's own storage (the dump is too large for git). The restore steps (`deploy/RESTORE.md`) rebuild the same service in a new or the same AWS account from those two. The local laptop setup keeps working the whole time, so the demo can always be shown by screen share.
- **When the Free plan ends**: the account closes, and AWS keeps its content for 90 days [read: free-tier-plans.html]. The instance and the link stop. The README's visitor section then says that the live demo has ended, and points to the results and recorded answers in the repository, which stay on GitHub. Stage 2 writes that text in advance. **Before that date, the owner points the domain back to Porkbun's own name servers and turns off auto renew** (the last step of `deploy/DOMAIN_STEPS.md`, D39). The domain lives at Porkbun, outside the account. When the account closes, the hosted zone goes, and a domain that still names its name servers could be taken over [inference]. Auto renew would also charge again a year after the purchase, at the renewal price then, which may differ from USD 11.81 (D45: about 7% a year expected).

## R14. Infrastructure as code: one CloudFormation template

- **Decision (owner, 26 Nov 2026: "Yes, CloudFormation")**: the AWS setup is one template, `deploy/template.yaml`, reviewed in pull requests like code. It creates: the instance (t4g.small, hop limit 2, shutdown behaviour stop), the instance profile that attaches the instance role, the Elastic IP, the security group (inbound 80 and 443 only), the three IAM roles (instance, GitHub push, Budget stop), the GitHub OIDC provider, the ECR repository, the S3 bucket for the dump, the Budget with its stop action (`RUN_SSM_DOCUMENTS` with Subtype `STOP_EC2_INSTANCES` [read]), and the DNS record that points the domain at the Elastic IP.
- **Stack parameters the owner types at "Create stack"** (none of them is written in the repository):
  - the email address for the Budget alert and action. `Subscribers` is required, with an EMAIL or SNS address [read]. It is a `NoEcho` parameter, so the owner's email never appears in the template or the repository (AGENTS.md rule 2).
  - the domain name and its hosted zone ID. The stack does not create the hosted zone. The owner makes it once by hand (`deploy/DOMAIN_STEPS.md`), because a zone made by the stack would get new name servers at every rebuild, and Porkbun would need them again each time (D39). So the stack only adds a record set to the existing zone.
- **The owner deploys it.** Claude never runs AWS commands with the owner's credentials (AGENTS.md rules 1 and 7). The owner uploads the file with "Create stack" in the CloudFormation console, ticks the box that acknowledges the stack creates IAM resources, and later uses "Update stack" with a new file from `main` [button names and the tick box from memory, checked before stage 2].
- **Owner steps that stay manual:**
  - buying the domain at Porkbun (a payment, outside AWS, D39) and making the hosted zone
  - creating the access code and the database password as SecureString parameters, because CloudFormation does not support SecureString [read]
  - uploading the database dump to the bucket the stack creates
  - pointing the domain's name servers at Porkbun to the hosted zone
- **Teardown and restore (R13, FR-015)** become shorter: empty the bucket and the image repository, then "Delete stack". Then delete the two parameters, delete the hosted zone (USD 0.50 a month, not made by the stack), and turn off the domain's auto-renew at Porkbun. Restore is "Create stack" again with the kept dump.
- **Tests**: `tests/test_template.py` parses the template and checks it with a template linter (for example `cfn-lint`, an open-source tool, licence and install to check in stage 2). It also checks the security rules: inbound ports, the hop limit, the OIDC trust condition, that the email and secrets are parameters, and that no email address or secret value appears in the file.
- **Rationale**: the same template rebuilds the same setup, every change is visible in a pull request, and teardown is one action. CloudFormation and IAM have no additional charge [read, price-gate.md section 15].
- **Alternatives**: Terraform (common in job ads, but needs a local tool and a state file). Manual console steps (the earlier plan: many clicks, harder to repeat and to tear down).

## Open questions before stage 2

Each item says "Settled" or "Still open", with who settles it. T016 read the rest on 27 Nov 2026 (price-gate.md section 17, docs/DECISIONS.md D39).

1. Settled 27 Nov 2026 (T015, D38): t4g.medium is not needed. On the laptop the API and the database peaked at about 450 MiB together, so t4g.small (2 GiB) fits. T020 checks it on arm64.
2. Settled as far as the pages allow (T016): the Free plan ends after 6 months, "after 184 days" in the account guide, or when the credits run out [read]. The pages still disagree on the credits themselves (6 or 12 months), but the 12-month figures apply after an upgrade [inference]. Plan with 6 months.
3. Settled (T016): ECR's 500 MB first-year allowance most likely does not apply, because Free plan accounts have only "Always Free" offers [read]. The cost table already pays ECR from credits.
4. Settled: IAM and the OIDC provider have no additional charge, and the template can set the IMDS hop limit to 2 [read, price-gate.md section 15].
5. Settled (T018, 28 Nov 2026, D46): a classic Free plan account may allocate an Elastic IP [tested by the owner, seen in a screenshot]. No official page says. So the plan was that the owner allocates one and releases it at once, before the domain purchase (`deploy/DOMAIN_STEPS.md` steps 2 and 3), for well under one cent [inference]. That way no money would go to a domain the setup could not use (PR #67 review). The rest of this item is settled (T016): a Route 53 domain cannot be paid from credits [read], so the domain is bought at Porkbun (D39). Caddy's automatic HTTPS fits the template, and the Let's Encrypt limits allow 5 certificates for the same names every 7 days [read].
6. Settled (T018, 28 Nov 2026, D46): USD 115.65 of credit is left [tested by the owner, seen in a screenshot]. Before, Claude estimated about USD 5 to 6 used [inference, from the run logs]. The owner reads it on the Billing and Cost Management home page [read: free-tier-plans.html].
7. Settled (T016): a Budget filter cannot leave out the domain while credits stay out. CreateBudget takes "Either `FilterExpression` and `Metrics` or `CostFilters` and `CostTypes`, not both" [read]. The domain is bought outside AWS instead, so no filter is needed (D39).
8. Settled 27 Nov 2026 (T010): the account has no OIDC provider. The owner's screenshot of IAM "Identity providers" shows "Identity providers (0)". So the template creates the GitHub provider.
9. Settled (T016): registering a domain in Route 53 does create a hosted zone automatically [read: Route 53 "Registering a new domain"]. It no longer matters: the domain is bought at Porkbun, and the owner makes the zone by hand (`deploy/DOMAIN_STEPS.md`).
10. Settled 27 Nov 2026 (T011): the instance role uses the AWS managed policy `AmazonSSMManagedInstanceCore` [read: its reference page]. It also allows `ssm:GetParameter` on every parameter (docs/DECISIONS.md, D35).
