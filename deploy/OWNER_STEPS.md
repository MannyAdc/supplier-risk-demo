# Owner steps: deploy the demo on AWS (M3 task T019)

The owner does every step here (AGENTS.md rule 7). Claude checks each result you report before you go on. One step per line. Button and menu names marked "(from memory)" have not been checked on the real console yet. Names marked "(from the guide)" come from an official guide but have not been seen on screen yet. If a name differs, use the one on screen and tell Claude, so this file can be fixed.

The region is always **Asia Pacific (Sydney), ap-southeast-2**.

## Before you start

- You have done `deploy/DOMAIN_STEPS.md` (T018): the domain is bought at Porkbun, it points at your Route 53 hosted zone, and you noted the hosted zone ID (docs/DECISIONS.md, D39).
- You have the database dump `filings.dump` from T015 (made at `data/dump/filings.dump` on the laptop, git-ignored), and its SHA-256 from docs/DECISIONS.md, D38.

## Steps

1. Sign in to the AWS console and choose the region **"Asia Pacific (Sydney)"** (from memory) at the top right.
2. Check the default VPC: open **"VPC"**, then **"Your VPCs"** (from memory), and look for a row with "Default VPC: Yes". If there is none, stop and tell Claude: the template needs a default VPC.
3. On the laptop, in the project folder, make the access code: `.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(24))"`. Copy the output. Paste it nowhere except step 5.
4. Open **"Systems Manager"**, then **"Parameter Store"** (from memory). If both parameters below already exist (a rebuild after TEARDOWN.md steps 1 to 7), keep them and go on at step 8. Otherwise press **"Create parameter"** (from memory).
5. Name `/proc-risk-assess/access-code`, tier Standard, type SecureString, KMS key `alias/aws/ssm` (the default), value: the code from step 3. Press **"Create parameter"** (from memory). To read the code again later, open the parameter and choose **"Show"** (from the guide [read: Parameter Store, 27 Nov 2026], not yet seen on screen).
6. Run the same command from step 3 again for the database password. Copy the new output.
7. Create a second parameter the same way: name `/proc-risk-assess/db-password`, type SecureString, value: the output from step 6.
8. Never change the database password parameter on its own later: Postgres reads it only on its first start (see RESTORE.md, "Change the database password").
9. On the laptop, in the project folder, read the GitHub IDs: `gh api 'repos/{owner}/supplier-risk-demo' --jq '.owner.login, .owner.id, .id'`. Keep the quotes: without them PowerShell fails on `{owner}` [tested]. The three lines are GitHubOwner, GitHubOwnerId and GitHubRepoId.
10. Download `deploy/template.yaml` from the `main` branch on GitHub (or use the file in an up-to-date checkout of `main`).
11. Open **"CloudFormation"**, then **"Create stack"**, then **"With new resources (standard)"** (from memory).
12. Choose **"Upload a template file"** (from memory), select `template.yaml`, and press **"Next"** (from memory).
13. Stack name: `proc-risk-assess-demo`.
14. Parameters: AlertEmail = your email (hidden in the console), DomainName = the demo's subdomain, HostedZoneId = the zone ID (both from DOMAIN_STEPS.md step 21), GitHubOwner, GitHubOwnerId and GitHubRepoId = the three lines from step 9.
15. For a new stack, set CurrentAmiId to an official Amazon Linux 2023 arm64 AMI ID for Sydney. For a routine update, keep the existing instance's exact AMI ID. Leave AnswerModel and EmbedModel at their defaults for a new stack. Leave ExistingOidcProviderArn empty only if the stack needs to create the provider (T010).
16. On the **"Configure stack options"** page, under **"Capabilities"**, tick **"I acknowledge that AWS CloudFormation might create IAM resources."** (the page and section names: [read], CloudFormation User Guide, 27 Nov 2026; the box text: [tested by the owner, seen in a screenshot, 28 Nov 2026]). Change nothing else and press **"Next"** (from memory).
17. On the **"Review and create"** page, check the values and press **"Submit"** (from memory).
18. Wait until the stack status is CREATE_COMPLETE (about 5 minutes [inference]). If it shows a failure or ROLLBACK, stop and send Claude the first red line in the **"Events"** (from memory) tab.
19. Open the **"Outputs"** (from memory) tab and copy six of the seven values to a note for Claude. Leave out PushRoleArn: it holds the AWS account number, so it goes only into the GitHub secret in step 24, never into a chat with Claude.
20. Let the first boot finish its setup: wait 10 minutes [inference]. Then in **"EC2"**, **"Instances"**, select the instance, and choose **"Actions"**, **"Monitor and troubleshoot"**, **"Get system log"** (from memory). Choose the latest output if the page offers it (t4g is a Nitro instance). If the log looks short, refresh after a minute.
21. In the log, look for a `Created symlink` line that names `procrisk.service`, and check that no line near `scripts_user` or `runcmd` says `Failed`. A cloud-init line that says it finished is not enough: it also appears after a failed command [inference]. If the line is missing or something failed, do not stop the instance: tell Claude.
22. Stop the instance now: **"Instance state"**, **"Stop instance"** (from memory). No image exists until the first push, so nothing runs yet. (Do not stop it before step 21: user data runs only once, so an interrupted setup would leave every later start without the app, D37.)
23. On GitHub, open the repository's **"Settings"**, **"Secrets and variables"**, **"Actions"** (from memory).
24. On the **"Secrets"** tab, press **"New repository secret"** (from memory): name `AWS_PUSH_ROLE_ARN`, value: the PushRoleArn output. It holds the AWS account number, and GitHub hides a secret in its logs. If it exists from an earlier build, edit it to the new value instead (a new stack makes a new role name).
25. On the **"Variables"** tab, press **"New repository variable"** (from memory): name `ECR_REPOSITORY`, value: the ImageRepositoryName output. If it exists, edit it to the new value instead.
26. Open **"Actions"**, choose the **"checks"** workflow, press **"Run workflow"** (from memory), keep the branch `main`, and press **"Run workflow"** again.
27. Wait until all jobs are green, including push-image. If it fails, share the job status and a short error summary with private values removed. A repeat push for the same immutable tag fails [inference]. Retry only if no image was pushed and step 30 confirms the commit's tag is absent.
28. Choose the commit to run. On the laptop, run `git fetch origin`. Pick the commit the push-image run built: its short hash is on that run's page (from memory). Get its full hash with `git rev-parse` followed by the short hash [tested].
29. For later releases, replace OLD and NEW with the full previous and proposed commit hashes. Run `git log --oneline --first-parent OLD..NEW`. Stop if any entry is neither your commit nor a "Merge pull request" entry you merged. Read all changes with `git diff OLD NEW`. For the first publishing release, use step 61.
30. Check the image exists: in **"Elastic Container Registry"** (from memory), open the repository named in the ImageRepositoryName output and look for an image tagged with that full hash.
31. Stop if step 30 did not find the exact tag. For a later release, first follow **Protect both release tags before switching** below. In **"Parameter Store"** (from memory), edit `/proc-risk-assess/image-tag` to the full commit SHA. If absent, choose **"Create parameter"** (from memory) with tier Standard, type String (not SecureString) and data type text.
32. On the laptop, in the project folder, check the dump before uploading: `Get-FileHash data\dump\filings.dump -Algorithm SHA256`. It must match the SHA-256 in docs/DECISIONS.md. Upper or lower case letters do not matter.
33. Open **"S3"**, open the bucket named in the DumpBucketName output, and press **"Upload"** (from memory).
34. Press **"Add files"** (from memory) and choose `data\dump\filings.dump`. Keep its name exactly `filings.dump` (restore_db.sh reads it), and do not compress it and press **"Upload"** (from memory).
35. Tell Claude. The first switch-on is T020 (quickstart.md, Part B).

## Switch on and off

Steps 36 to 39 were used at T020 (D47). The manual stop (step 40) worked on 29 Nov 2026 (D48). The server stops itself 4 hours after each start (seen working once, D47), so a forgotten stop should cost at most about 4 hours of server time [inference].

**For a visitor, follow `VISIT.md`:** every visit gets a new access code before the server starts.

**Before each start, check that the image still exists:** do step 30 with the commit in `/proc-risk-assess/image-tag`. The recorded release is 52ebe38 and the rebuilt rollback is 285d407 (D137). Confirm both tags still exist before switching between them. If the selected tag is missing, leave the server stopped.

36. Open **"EC2"**, then **"Instances"** (from memory), region Sydney.
37. Tick the instance, then choose **"Instance state"**, **"Start instance"** (from memory).
38. Wait about 2 minutes, then open the demo's address. At T020 the page answered about 2 minutes after the start [tested] (D47). Until then it may show an error or "starting" [inference]. If it still refuses to connect after 5 minutes [inference], see "If the page does not come up" below.
39. Give the visitor the new code that you saved before step 37 (`VISIT.md`, steps 2 and 3): the server reads it only at the start. To read it: **"Systems Manager"**, **"Parameter Store"** (from memory), `/proc-risk-assess/access-code`, **"Show"** (from the guide, see step 5). Never put it in a file, a commit or a chat with Claude.
40. When the visit is over, stop it by hand: tick the instance, then **"Instance state"**, **"Stop instance"** (from memory). Then check that the state shows "Stopped", as it did after the 4-hour stop on 28 Nov 2026 (D47).
41. Stopped is not free: the fixed IP address and the disk cost money also while the server is stopped (the cost table in `specs/002-aws-deploy/plan.md`).

**If the page does not come up (D48):** open Session Manager: tick the instance, then **"Connect"** (from memory), **"SSM Session Manager"**, tab **"In web browser"** (both seen on screen, RESTORE.md step 8), and **"Connect"** at the bottom (from memory). Run `sudo systemctl restart procrisk.service` and wait for the prompt to come back. It waits until the whole start script ends, which can take a few minutes [inference]. This restart runs the start script again, which begins a new USD 1 spending period (`deploy/boot.sh`). A restart of the API container alone keeps the period. If it says "Start request repeated too quickly" (from memory), the start limit was hit: run `sudo systemctl reset-failed procrisk.service` first, then the restart again. If the page is still down, send Claude the output of `sudo journalctl -u procrisk.service -b --no-pager | tail -n 30`.

## Once: add the start retry to the running server (D48, done 30 Nov 2026, D54)

On 29 Nov 2026 the start ran before the network was usable, and nothing started until a manual restart (D48). The template now tells the start to try again. The running server read its setup only once, when it was created, so it needs the same lines in a small extra file. Do this once, at the next switch-on. A server created later from the template has the lines already, so it does not need these steps.

42. Start the server (steps 36 and 37). Then open Session Manager (see "If the page does not come up" above).
43. Run: `sudo mkdir -p /etc/systemd/system/procrisk.service.d`
44. Run this as one line: `printf '[Unit]\nStartLimitIntervalSec=14400\nStartLimitBurst=12\n\n[Service]\nRestart=on-failure\nRestartSec=10s\n' | sudo tee /etc/systemd/system/procrisk.service.d/retry.conf`. It prints the lines it wrote.
45. Run: `sudo systemctl daemon-reload`
46. If the page did not come up after step 42, run `sudo systemctl restart procrisk.service` now. The reload alone does not start it again.
47. Check it: `systemctl show procrisk.service -p LoadState -p Restart -p RestartUSec -p StartLimitBurst -p StartLimitIntervalUSec -p NRestarts`. Expected: `LoadState=loaded`, `Restart=on-failure`, `RestartUSec=10s`, `StartLimitBurst=12`, `StartLimitIntervalUSec=4h` [inference: names from memory, format not seen]. Send Claude the output.
48. Test it: stop the server (step 40), start it (step 37), and check that the page answers within about 5 minutes [inference]. In Session Manager, send Claude the output of `systemctl show procrisk.service -p NRestarts` (0 means the first try worked). Then stop it again.

## Move the image builds to supplier-risk-demo

**Completed on 10 Dec 2026 (D136, D137).** These steps record the move from the original private repository to supplier-risk-demo. For a later stack update, use the section below. Changing a role's trust updates the role in place [read: CloudFormation `AWS::IAM::Role`, AssumeRolePolicyDocument, 9 Dec 2026].

Before uploading the template in step 51, confirm the CloudFormation template-upload bucket already exists in Sydney. A local upload can create one if none exists [read: CloudFormation, "Update stacks directly", 9 Dec 2026]. If you cannot confirm it exists, pause before uploading.

49. On the laptop, in the supplier-risk-demo folder, read the GitHub IDs: `gh api 'repos/{owner}/supplier-risk-demo' --jq '.owner.login, .owner.id, .id'`. The first two lines are the same as before. The third is the new GitHubRepoId.
50. Start a local draft from the deployed stack template. Keep its startup instructions and replace the moving AMI lookup with CurrentAmiId. In PushRole's trust, change the repository name from `proc-risk-assess-demo` to `supplier-risk-demo` as in the publishing template. Keep the owner identity fields and main branch restriction (D136, D137).
51. In CloudFormation, select `proc-risk-assess-demo`. Choose **"Update"**, **"Replace existing template"**, **"Upload a template file"**, then **"Choose file"**. Select the local draft from step 50 and choose **"Next"** (from the guide, CloudFormation "Update stacks directly", 9 Dec 2026).
52. Set GitHubRepoId to the third line of step 49 and CurrentAmiId to the instance's AMI ID. Keep the other parameters. For AlertEmail select **"Use existing value"** and choose **"Next"** (from the guide, CloudFormation "Update stacks directly", 9 Dec 2026).
53. On the **"Configure stack options"** page (from memory), tick the same IAM box as in step 16 and press **"Next"** (from memory).
54. Choose **"View change set"** (from the guide, CloudFormation "Update stacks directly", 9 Dec 2026). Check the proposed PushRole trust uses the new repository name and ID together. In the preview the owner executed, the only row was PushRole with Modify and Replacement False.
55. Stop unless the change set shows only PushRole with Modify and Replacement False for each row. An Instance row always means stop. Share only logical IDs, actions and replacement flags if stopped. If it passes, choose **"Execute"** (from the guide, CloudFormation "Update stacks directly", 9 Dec 2026). Wait for the update and any rollback to finish.
56. When CloudFormation settles, use InstanceId in the stack outputs to find its EC2 instance. If running, stop it and confirm it is stopped (step 40). Check even after a failed update. A user data change can restart an EBS-backed instance [read: CloudFormation `AWS::EC2::Instance`, UserData, 9 Dec 2026].
57. Continue only after UPDATE_COMPLETE and confirmation the instance is stopped. Otherwise pause. For a failure, check **"Events"** (from memory) and share only the first failure's logical ID, status and a summary with account numbers, ARNs and other private values omitted.
58. On GitHub, in supplier-risk-demo, add the secret `AWS_PUSH_ROLE_ARN` and the variable `ECR_REPOSITORY` as in steps 23 to 25, with the PushRoleArn output and the ImageRepositoryName output. The update keeps both values [inference: the role is changed, not replaced].
59. In the original private repo `proc-risk-assess-demo`, on the same GitHub page, delete the variable `ECR_REPOSITORY` and the secret `AWS_PUSH_ROLE_ARN` if they exist. Without the variable its push job is skipped. Until then, the old push job can fail because the role no longer trusts it.
60. Check the reviewed main tip's exact tag in ECR and its workflow runs. Wait for any active run for that SHA, then recheck both. Use the image if the tag exists and push-image passed. If only one is true, pause. If neither is true, verify the reviewed SHA is still the main tip, run steps 26 and 27, and confirm the run built that SHA.
61. Release that image with steps 28 to 31. For the first release from the publishing repository, after fetching, use `git log --first-parent --oneline origin/main` to check the initial snapshot and every change to main through the selected commit. Before step 29, Claude compares the files that go into the image with the original repository's released commit and reports the differences.

## Later: before any stack update, and known traps

From security review 2 (docs/security/review-2.md, findings 1, 5 and 9).

- **A new release reaches the server only when you choose it.** A successful push-image job uploads a new image. The server uses the full commit in `/proc-risk-assess/image-tag`. Follow steps 28 to 31 to review and select a release. Before changing the parameter, verify the selected tag and its rollback tag in ECR. The tag is read only when the instance starts, so if it is running, stop it and start it again.
- **Protect both release tags before switching.** The active ECR policy keeps 52ebe38 and 285d407 and makes routine images outside the newest 5 images eligible for expiration (D137). For a later release, update the two exact tags in the template to cover the new release and the last verified working release as its rollback. Verify both images exist and save their tags and digests with the owner's release record. Preview the policy and confirm neither tag nor its digest is marked to expire before applying it. Then verify the active policy and keep both tags in ECR. Write only the chosen full commit SHA to `/proc-risk-assess/image-tag`.
- **If a release or rollback tag is missing, recover it before starting or switching.** Keep the server stopped. Check for the image digest from the release record in ECR. For a verified digest with a supported manifest, restore the exact commit tag using the [AWS retagging guide](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-retag.html) [read, 10 Dec 2026]. If there is no usable image in ECR, recover a saved image or rebuild the recorded commit for Linux arm64 with its original locked dependencies. The owner used CloudShell to upload the rebuilt image under the full old commit tag (D137). Check both ECR tags before proceeding.
- **Before a routine stack update, read the change set.** Keep CurrentAmiId set to the exact AMI ID on the existing instance. Use the deployed template as the base. The repository includes the boot retry in user data for new servers, while the deployed migration template kept the earlier user data and the live server already has the retry drop-in (D54, D137). Carry the active ECR tag protection rules into the proposed template because the owner applied them directly in ECR. If ImageRepository changes, inspect its proposed lifecycle policy and stop if it would drop either protection rule. If Instance appears, stop and ask Claude. Replacement for the Instance as True or Conditional can replace its disk. An in-place user data change can restart it. Share only logical IDs, actions and replacement flags.
- **Expect a slow first boot.** The instance uses standard CPU credits, and a T4g gets no launch credits, so a new or replaced instance, or one stopped for more than 7 days, starts at its baseline speed [read by the PR #70 reviewer: EC2 standard mode pages, 27 Nov 2026]. The first boot installs packages, pulls the image and restores the dump, so "starting" can last longer. A slow first boot is expected, not a fault.
- **System security updates need a planned rebuild** (security review 2, finding 10). Plan a rebuild about every two months or when an important fix is reported. In CloudFormation **"Update stack"** (from memory), a different CurrentAmiId needs a reviewed change set and the owner's explicit approval for instance replacement. Stop if the preview would replace or remove any other resource. Verify the dump and the selected image before that update. On a new disk the database restores from the dump and the month's spending total starts from zero. After replacement, restart it once after the Elastic IP moves (PR #72 review). Caddy, Postgres and the Python base are pinned by digest and are updated separately.
- **The server's AWS credentials work only from its Elastic IP** (security review 2, finding 2). If you think the server was broken into, do these one at a time. The names are from the IAM guide, "Revoke IAM role temporary security credentials" [read by the PR #72 reviewer, 27 Nov 2026], and not yet seen on screen:
  - Stop the instance: **"Instance state"**, **"Stop instance"** (from memory), and do not switch it on again until Claude has looked.
  - In IAM, choose **"Roles"** (from the guide), then the instance role by its name, not its checkbox. Its name contains `InstanceRole` (the template's name for it) and the stack name.
  - Open the **"Revoke sessions"** (from the guide) tab and press **"Revoke active sessions"** (from the guide).
  - Tick "I acknowledge that I am revoking all active sessions for this role." and press **"Revoke active sessions"** (from the guide) again.
  - The page says "All temporary credentials for that role issued before the specified time become invalid" [read by the reviewer]. AWS adds a policy named `AWSRevokeOlderSessions` to the role, so a later change set may show a difference there. That is expected.
  - Then tell Claude.
- **If the first push is refused**, do not widen the push role's trust to a wildcard. Tell Claude, so the real token subject can be found first. A wildcard is the only way a fork could get in [inference].
- **The Budget stop may act only once a month** [inference: the Budgets pages read do not say how often an action runs]. If it has stopped the instance and you start it again in the same month, only the 4-hour stop protects you. Ask Claude before that restart.
- **The account ID** is in the Outputs and in `AWS_PUSH_ROLE_ARN`. Keep it out of committed files. The push job reads it from a secret, which logs hide. Each run log from before that change (107 of them on 5 Dec 2026) shows that value [tested], so these old logs must not go public.
