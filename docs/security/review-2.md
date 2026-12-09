# Security review 2: the AWS setup as a whole (M3 task T017)

**Date:** 27 Nov 2026. **Commit reviewed:** `a07b806` (main after PR #68).
**Asked for by:** the owner, 26 Nov 2026 ("also add the security reviews").

## Method

- A fresh reviewer agent whose only task was security read the whole AWS setup:
  - `deploy/template.yaml` (the three IAM roles, the GitHub OIDC trust, the security group, the metadata settings, S3, ECR, the Budget and its stop action, the DNS record, the cloud-init user data)
  - `.github/workflows/checks.yml` (the push job and the other jobs' permissions)
  - `Dockerfile`, `.dockerignore`, `requirements.txt`
  - `deploy/compose.aws.yml`, `deploy/Caddyfile`, `deploy/boot.sh`, `deploy/restore_db.sh`
  - the owner guides `OWNER_STEPS.md`, `DOMAIN_STEPS.md`, `TEARDOWN.md`, `RESTORE.md`
  - the known limits in docs/DECISIONS.md D35, D37 and D38 ("Limits for T017")
- It thought as an attacker: someone on the internet without the access code, someone with code execution in one container, a malicious pull request from a fork, a leaked GitHub token, a compromised dependency, the owner making a mistake in a console step, and cost attacks.
- It was read-only, with no AWS call, no paid call and no install. It ran the test suite in a shell with `sh` on the path (810 passed, 7 skipped. In PowerShell the pre-push hook test is skipped, so 809 and 8), `bash -n` on boot.sh, restore_db.sh and the two user-data scripts, and read official pages: EC2 "Unlimited mode concepts", IAM "global condition context keys", the two Budgets action pages, and the Docker Compose "networks" reference (27 Nov 2026).
- Claude checked every source claim against the files, and the facts the reviewer gave from memory on official pages. Claude's checker read three more pages on 27 Nov 2026: CloudFormation `AWS::EC2::Instance`, CloudFormation "supplied parameter types", and IAM "Revoke IAM role temporary security credentials".

Severity: high, medium, low or info. Confidence: probe (a run here, the same as [tested] in AGENTS.md), source (read in the files), read (an official page), or inference (the same as [inference]). "checked" means Claude checked the claim again against the file or the page. "[memory]" marks a claim that no page read here confirms.

## Result in short

Someone on the internet without the access code cannot reach a paid call, a secret or the database. There are two medium findings. Whatever lands on `main` becomes root on the instance at the next switch-on, and nothing on GitHub's side stops a direct push to `main` (finding 1). And role credentials stolen from any container can call Bedrock from anywhere, outside the app's spending caps (finding 2).

## Findings

| # | Severity | Finding | Confidence |
|---|---|---|---|
| 1 | Medium | A push to `main` becomes root on the instance, with no gate on GitHub's side | source, checked |
| 2 | Medium | Instance role credentials work from anywhere and outlive the stops | source, read, inference |
| 3 | Low | The database container can reach the metadata service | source, read |
| 4 | Low | t4g starts in "unlimited" CPU credit mode, which can add charges | read, checked |
| 5 | Low | A stack update can replace the instance (the newest AMI is read again) | read, checked |
| 6 | Low | The month spending total and the schema live only in the data volume | source, checked |
| 7 | Low | The comment "no secret is written to a file" is not exact | [memory] |
| 8 | Low | Two build tools in the push job are pulled by moving tags | source, [memory] |
| 9 | Info | Owner-mistake traps: the OIDC subject, the Budget action, the account ID | inference, [memory] |
| 10 | Info | Container hardening and operating-system updates | source, [memory] |

### 1. A push to `main` becomes root on the instance (medium, source, checked)

- **Where:** `deploy/template.yaml` line 271 picks the newest pushed image (`sort_by(imageDetails,&imagePushedAt)[-1]`). The next lines copy `/app/deploy/` out of that image and run its `boot.sh` as root on the host. `.github/workflows/checks.yml` pushes every commit on `main` (lines 12 and 13).
- **What:** the OIDC trust keeps pull requests, other branches and forks out. But "on `main`" is the only gate. The repository is private on GitHub Free, so GitHub enforces no ruleset, and the pre-push hook and `.claude/settings.json` are local only (AGENTS.md). Any credential that can write to `main` gets root on the instance in one hop: a leaked token, an app with write access, a merged pull request whose `deploy/` or `Dockerfile` changes were not read closely, or the laptop's `gh` token used by a confused agent. The reviewer notes that `gh api graphql` (for example a `mergePullRequest` call) is not matched by the deny rule `gh api*/merge*`, which needs a slash [source, checked: `.claude/settings.json` lines 73 and 91].
- **Scenario:** an attacker commits to `main`. CI pushes the image. At the next switch-on, the attacker's `boot.sh` runs as root, reads both parameters, cancels the 4-hour stop and calls Bedrock (finding 2).
- **Fix:** deploy a tag the owner chose, not the newest push. A String parameter `/proc-risk-assess/image-tag` holds a commit the owner has looked at. `procrisk-start` reads it and refuses to start when it is empty. One console step per release. User data reaches only a new instance (D37), so this must be in the template before the first "Create stack". Also: keep the laptop's `gh` token narrow, add a deny rule for `gh api graphql`, and add a GitHub ruleset when the repository goes public (already planned in AGENTS.md).

### 2. Stolen role credentials work from anywhere (medium, source, read, inference)

- **Where:** `template.yaml` InstanceRole (no condition on where calls come from), the hop limit 2 (line 218), and the Budget action, which only stops the instance.
- **What:** with code execution in any container (the internet-facing Caddy, the API or Postgres) or on the host, an attacker can read the role's credentials from the metadata service and call `bedrock:InvokeModel` from their own machine. The app's caps per question, period and month live in the API and its database, so direct calls skip them. The Budget acts late, because billing data lags (research R7). Whether stopping the instance ends credentials already issued: not on the pages read [memory: they stay valid until they expire]. The instance role cannot start the instance or change the Budget, so the stop itself holds.
- **Scenario:** a remote code bug in Caddy or the API, then stolen credentials. Model calls go on after the 4-hour stop or the Budget stop.
- **Fix:**
  - A policy that denies every InstanceRole action when the call does not come from the Elastic IP (`aws:SourceIp`), except calls AWS services make for it (`aws:ViaAWSService` [memory]). It must be a separate `AWS::IAM::RolePolicy` resource, not inline on the role: the Elastic IP refers to the Instance, which needs the role, so an inline reference would make a dependency loop [inference, PR #69 review]. `aws:SourceIp` "is included in the request context, except when the requester uses a VPC endpoint" [read: IAM condition keys page], and this design has no VPC endpoint. Calls at first boot, before the Elastic IP is attached, would be refused [inference]: at first boot that is only the ECR login, and there is no image yet anyway. (Correction, PR #72 review: on the first create the deny policy exists only after the Elastic IP is attached, so the first create is safe. It is only a replacement of the Instance that is exposed, because the policy already exists. The start then reports the refused call, PR #71, and the owner restarts once.)
  - Optionally, a second Budget action of type `APPLY_IAM_POLICY` that attaches a "deny Bedrock" policy to the role at USD 12, which stays until the owner removes it [read: Budgets actions can apply an IAM policy].
  - A runbook line: if a compromise is suspected, IAM, the role, **Revoke active sessions** [read: IAM "Revoke IAM role temporary security credentials"]. That page says it denies "users who assumed the role in the past", and does not mention EC2 instance credentials, so whether it covers them is [inference].

### 3. The database container can reach the metadata service (low, source, read)

- **Where:** `deploy/compose.aws.yml`, the `back` network.
- **What:** Postgres needs no internet and no AWS credentials, but with hop limit 2 it can reach the metadata service (D35 accepts this for every container).
- **Fix:** `internal: true` on the `back` network, which "lets you create an externally isolated network" [read: Docker Compose networks reference]. The API keeps its way out through `front`. Blocking Caddy too would need a fixed subnet and a host firewall rule, more than this change [inference].

### 4. Unlimited CPU credit mode (low, read, checked)

- **Where:** the Instance in `template.yaml` has no `CreditSpecification`.
- **What:** T4g instances "launch in Unlimited mode by default" [read: EC2 "Unlimited mode concepts", 27 Nov 2026]. CloudFormation's default is "`unlimited` (T3/T3a/T4g instances)" [read: AWS::EC2::Instance]. Surplus credits "are charged at a flat additional rate per vCPU-hour" [read: the EC2 page]. The cost table leaves this out. A miner after a compromise, a cancelled 4-hour stop, or long CPU-heavy questions could add charges.
- **Fix:** `CreditSpecification: { CPUCredits: standard }` on the Instance. The CPU is then slowed down instead of billed.

### 5. A stack update can replace the instance (low, read, checked)

- **Where:** `template.yaml` `LatestAmiId` (an SSM parameter type, line 46) and `ImageId` (line 210).
- **What:** for SSM parameter types, "CloudFormation always retrieves the latest value" at an update [read: CloudFormation "supplied parameter types"], and a changed `ImageId` means "Update requires: Replacement" [read: AWS::EC2::Instance]. So any later stack update, after AWS publishes a new Amazon Linux image, brings a new instance and disk: the database volume is gone, the dump is restored again (finding 6), Caddy asks for a new certificate, and user data runs again. No guide warns about this.
- **Fix:** a guide line: before any stack update, read the change set, and if it shows a replacement of the Instance, stop and ask. Or, after the first create, pass the resolved image ID as a plain parameter.

### 6. The spending total and the schema live only in the volume (low, source, checked)

- **Where:** `deploy/restore_db.sh` (skips when `chunks` exists), and `boot.sh` (no step applies `db/schema.sql`). This is the D38 limit for T017.
- **What:** every new volume (a password change, a rebuild, finding 5) brings back the dump's empty `spend_log`, so up to one more month cap (USD 3) each time. Only the owner causes a new volume, and the USD 12 Budget still applies. A table added to `schema.sql` later would not reach an instance that already has data. For `spend_log` that fails closed (HTTP 502 before any model call, as D38 saw on the laptop), so it is a correctness gap, not a hole. A newer dump in S3 is also ignored without a message.
- **Fix:** ship `db/schema.sql` in the image's deploy files, and have `boot.sh` apply it after the restore with `psql -v ON_ERROR_STOP=1` (every statement is `IF NOT EXISTS`). Add the month-total reset to the README limits (T022).

### 7. "No secret is written to a file" is not exact (low, [memory])

- **Where:** `deploy/boot.sh` lines 5 and 6. (The first version of this review also named D37. D37 makes no such claim, PR #69 review.)
- **What:** Docker keeps each container's environment in its root-only container config on the host, and `docker inspect` shows it [memory]. The disk is encrypted and only root can read it, so the risk is small, but the comment claims more than is true.
- **Fix:** correct the comment, for example "stored only in Docker's root-only container config on the encrypted disk".

### 8. Two build tools pulled by moving tags (low, source, [memory])

- **Where:** `Dockerfile` line 1 (`# syntax=docker/dockerfile:1`), and `docker/setup-buildx-action` in the push job, which pulls BuildKit by tag [memory].
- **What:** both run inside the job that builds the image the instance runs as root (finding 1). This is the gap D34's pinning left.
- **Fix:** pin the frontend by digest, or remove the line after checking that the built-in frontend supports the features used. Pin BuildKit with `driver-opts` on setup-buildx.

### 9. Owner-mistake traps (info)

- If the first push is refused, find the real token subject first. Never widen the trust to a wildcard: with IDs in the subject, a wildcard is the only way a fork could get in [inference].
- Whether a Budget action runs only once per budget month is not on the Budgets pages read [memory]. If it is so, a restart in the same month after the Budget stop is no longer stopped by the Budget, and only the 4-hour stop remains. One sentence in OWNER_STEPS would cover it.
- The Outputs and `AWS_PUSH_ROLE_ARN` contain the account ID. Keep it out of committed files. The push job sets `mask-aws-account-id: true` [source: checks.yml line 132], but a repository variable is not masked, and inputs may be printed before the mask applies [memory]. Check one real run log at T019, before the repository goes public.

### 10. Hardening (info)

- Caddy faces the internet and runs as root in its container [memory]. `cap_drop: [ALL]` with `cap_add: [NET_BIND_SERVICE]` for Caddy, `no-new-privileges` for all three containers, and a read-only root file system for the API would narrow a compromise [memory: Compose options].
- Outbound traffic is open (the default security group rule). Acceptable while the 4-hour stop is in place [inference].
- The Amazon Linux image is fixed at "Create stack", and nothing applies system updates over the 6 months. A periodic rebuild, or a security update step in `procrisk-start`, would cover it.

## Checked and found sound

All items below: source, read in the files.

- **Instance:** metadata tokens required (IMDSv2), no SSH and no key pair (Session Manager only), inbound TCP 80 and 443 only, encrypted gp3 disk, shutdown behaviour "stop", the stop unit does not depend on Docker, no secret in user data or `stack.env`.
- **Push role and OIDC:** `StringEquals` on the audience and on the ID-based subject for `main`, so pull requests, other branches, forks and a re-created repository cannot assume it. It can push only to the one repository. Tags are immutable, 5 images kept. Only `push-image` has `id-token: write`, everything else `contents: read`. `persist-credentials: false`, actions pinned by commit, no Actions cache, only commits and `vars` are put into commands.
- **Instance role:** cannot push images, start instances, or touch the Budget or IAM, so it cannot undo the Budget stop. Read-only on the dump bucket. Bedrock limited to the two model ARNs. The broad `ssm:GetParameter` (D35) adds nothing while only the two parameters exist.
- **S3:** all four public access blocks, SSE-S3, bucket owner enforced. Only the owner writes the dump.
- **Budget:** credits and refunds left out of the cost. The action role's trust is limited by account and budget, and its policy only starts and stops instances through SSM documents.
- **Secrets:** SecureString with `aws/ssm`, read at boot, a failed read stops `boot.sh`, never printed, not in the template, the repository or the outputs.
- **Scripts:** the Compose binary is checked by SHA-256, packages come from Amazon Linux's signed repositories, `pipefail` on the S3 to `pg_restore` pipe, `--single-transaction`.
- **Network:** only Caddy publishes ports, Postgres is unreachable from Caddy, HTTP/3 off, certificates only for the configured domain (no on-demand TLS), HSTS set, and the API trusts no forwarded header, so the access-code slow-down cannot be dodged by a spoofed address.
- **Image:** non-root user, allow-list copies, CI builds without the laptop's antivirus certificate, base, Caddy and pgvector images pinned by digest.
- **Domain:** the A record and the Elastic IP are deleted with the stack, so no record points at a released IP. TEARDOWN points the domain back to Porkbun and checks before deleting the zone. DOMAIN_STEPS covers two-factor, WHOIS privacy, the transfer lock and the end of the Free plan. No guide puts a secret in a file or chat.
- **Not raised again:** the CAA record (D39) and the unlimited waiting connections in the access guard (a known limit in `api.py`).

## Which task each finding belongs to

The owner decides. Claude's proposal:

- **Before the first "Create stack" (T019), because user data reaches only a new instance (D37):** 1 (the chosen image tag; the trade-off is one owner console step per release), 2 (the source address policy, and optionally the Budget IAM action), 4 (standard CPU credits). Each is a template change with tests, in small pull requests.
- **Small and cheap, also before T019:** 3 (internal database network), 6 (apply `schema.sql` at boot), 7 (the comment), 8 (pin the two build tools), the `gh api graphql` deny rule and a narrow `gh` token from finding 1, and the guide lines for 5 and 9.
- **Later or optional:** 10 (container hardening and system updates), and the GitHub ruleset in finding 1, when the repository goes public.

**Owner's decision (27 Nov 2026):** "Just fix all of them", so all ten findings are fixed before T019, in small pull requests. The GitHub ruleset waits until the repository is public, as AGENTS.md already says.
