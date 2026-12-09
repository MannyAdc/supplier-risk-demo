# Implementation Plan: Run the filings demo on AWS (M3)

**Branch**: `docs/m3-spec-price-gate` (planning) | **Date**: 2026-11-26 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-aws-deploy/spec.md`

**Stage**: this plan is M3 stage 1. It creates nothing on AWS. Building it (stage 2) needs the owner's separate approval (AGENTS.md rule 12).

## Summary

Run the existing Docker Compose stack (Postgres with pgvector, and the FastAPI service) on one small EC2 instance in Sydney. The instance is stopped except when the owner switches it on. It stops itself after 4 hours. A minimal question page needs an access code. The data comes from a dump of the local database. GitHub builds and checks the image, and pushes it from `main`. Spending has limits per question, per switch-on period and per month. HTTPS comes from a domain, a fixed IP (Elastic IP) and a free certificate (owner's choice, research R9). Expected cost: about USD 7.75 to 8.15 a month (about AUD 11.75 to 12.35) at 20 hours on and 100 questions, including a `.com` domain from Porkbun and DNS in Route 53 (cost table below, D39). The fixed IP is USD 3.65 of that, charged even while the instance is stopped.

## Technical Context

**Language/Version**: Python 3.13 (existing), plus one static HTML page with plain JavaScript

**Primary Dependencies**: existing (FastAPI, psycopg, boto3, LangGraph). No new Python dependency planned.

**Storage**: existing Postgres 18 with pgvector 0.8.7, in its container on the instance's gp3 disk. One S3 object (the database dump).

**Testing**: pytest for the new API behaviour (access code, period budget, version, page), with fakes. No test calls AWS. Deploy checks are manual steps in `quickstart.md`, run by the owner.

**Target Platform**: EC2 t4g.small (arm64, Amazon Linux), Docker Compose. GitHub Actions for the build.

**Project Type**: the existing web service plus deploy files (`deploy/`)

**Performance Goals**: SC-005 (Level 2 under 15 s, median Level 3 under 60 s at Bedrock's usual speed)

**Constraints**: Free plan only, no upgrade. Every resource in the price gate first. The owner does every console step. No key in the image, repository, logs or chat. Model spending capped at USD 1 per switch-on and USD 3 a month in the API. A USD 12 Budget stop action as a backstop, and the existing USD 10 alert. The domain is bought outside AWS, so the Budget never sees its charge (D39).

**Scale/Scope**: one visitor at a time, about 100 questions a month, about 20 hours switched on

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How the plan meets it | Status |
|---|---|---|
| I. Evidence-backed answers | Same service and data as local, so the same quotes and quote checks (FR-001). The README states the limits (FR-012, FR-014). | Pass |
| II. Measured escalation | No new retrieval level. M3 deploys what was measured. | Pass |
| III. Test-first, reviewed changes | Each code task starts with a failing test. One reviewed pull request per change. | Pass |
| IV. Cost and account safety | Every resource priced on an official page (`price-gate.md`). Free plan only. Three spending limits and an automatic stop. The owner does every account step. An instance role, no keys. | Pass, with the open items in research.md, "Open questions before stage 2" |
| V. Sources and honest records | Every price tagged with its source. Unread items are marked "not read" and block the resource that needs them. | Pass |

Re-check after Phase 1 design: still passes.

## Cost table (expected month: 20 hours on, 100 questions)

| Item | Unit price | Use | USD a month | Source |
|---|---|---|---:|---|
| EC2 t4g.small | 0.0212 per hour | 20 hours | 0.42 | [read: price list] |
| EBS gp3 disk | 0.096 per GB-month | 16 GB, all month | 1.54 | [read: price list]. 16 GB leaves room: the database is 257 MB, the API image 409 MB (amd64) and the pgvector image 657 MB on the laptop [tested, T015]. The system's share is [inference] |
| Elastic IP (fixed public IPv4) | 0.005 per hour, in use or idle | 730 hours, also while stopped | 3.65 | [read: VPC pricing, Elastic IP doc] |
| Domain name (`.com`) | 11.81 per year | 1 domain | 0.98 | [read: Porkbun .com page, 27 Nov 2026]. Paid to Porkbun in money, not on the AWS bill. Australian GST not read (price-gate.md section 17, D39) |
| DNS hosted zone | 0.50 per month, plus 0.40 per million queries | 1 zone, few queries | 0.50 | [read: Route 53 pricing] |
| ECR image storage | 0.10 per GB-month | at most about 0.5 GB | 0.05 | Original estimate [read: price list]. The amd64 image is 96 MiB compressed [tested, T015]. The arm64 one is 100.46 MB in ECR [tested by the owner, seen in a screenshot, T019, D47]. The estimate assumed 5 retained images, with savings where layers are shared [inference]. D137 also protects two exact tags that can fall outside the newest five. |
| S3 database dump | 0.025 per GB-month, plus 0.0055 per 1,000 PUT and 0.0044 per 10,000 GET | 76.0 MiB (0.074 GiB), a few requests | 0.002 | [read: price list]. Dump size [tested, T015] |
| Parameter Store, standard | no charge | 2 parameters | 0.00 | [read: Systems Manager pricing] |
| CloudFormation and IAM | no additional charge for AWS resource types and IAM | 1 stack, 3 roles, 1 OIDC provider | 0.00 | [read: CloudFormation pricing, IAM FAQ] |
| AWS Budgets, alert and one action | free for the first two action budgets | 2 (one with an action) | 0.00 | [read: Budgets pricing] |
| Data transfer out | first 100 GB a month free | well under 1 GB | 0.00 | [read: price list] |
| Bedrock model calls | Level 3 average per question: USD 0.006 (development, D27) to 0.010 (test, D32). Token prices in `config/prices.json` (read 25 Nov 2026, D12) | 100 questions | 0.60 to 1.00 | [tested: run budgets, 0.8833 / 148 and 0.4977 / 50] |
| **Total** | | | **about 7.75 to 8.15** (about AUD 11.75 to 12.35 at the RBA rate of 25 Nov 2026, converted from the unrounded USD totals; recomputed with a script after T016) | |

- **If visitors mostly try the showcase "which companies" questions:** about USD 0.05 each [tested: D32, type D USD 0.3236 for 6 questions], so 100 of them would cost about USD 5. The monthly model cap of USD 3 (R8) stops that at about 60 questions. The total month is then about USD 10.15 (the fixed rows, USD 7.15, plus the USD 3 cap; corrected from USD 10.50 after D39 lowered the domain row, T023 audit).
- **Always-on, for comparison:** 730 hours of t4g.small is USD 15.48, plus USD 3.65 for the IP, plus the disk, storage, domain and DNS, so about USD 22 a month [inference from the read prices].
- **Worst normal month with the limits working:** 20 starts of 4 hours give about USD 6.93 of compute and fixed costs (R8), DNS adds USD 0.50, and the monthly model cap is USD 3. So about USD 10.43 at most (about AUD 15.82). The domain is not in this figure, because it is paid once a year, outside AWS.
- **The domain and the Budget:** the domain is bought at Porkbun for USD 11.81 a year, so its charge never reaches the AWS bill or the USD 12 Budget stop action. The earlier plan (a Route 53 domain left out by a Budget filter) did not work: AWS credits cannot pay for a Route 53 domain, and a Budget filter cannot be combined with the setting that keeps credits out (D39).
- **Cash versus credits:** the domain (USD 11.81 a year) is paid to Porkbun in money. Everything on the AWS bill, the hosted zone included, is paid from the Free plan credits while the plan lasts [inference: the credits cover "participating services", price-gate.md section 5].
- **Worst case if the 4-hour stop fails:** the month could reach about USD 21.21 plus models (always-on compute, IP, disk, storage and DNS, without the domain). The USD 12 Budget stop action is the backstop, but billing data lags [inference]. Model spending stays under its USD 3 monthly cap either way.
- **Until the Free plan ends at the expected use:** USD 115.65 of credit was left on 28 Nov 2026, and the plan ends on 15 Apr 2027 (D46), about 4.5 months later. At about USD 6.77 to 7.17 a month from the credits (the table total without the domain row), that is about USD 31 to 33 [inference, computed with Python]. The domain is paid to Porkbun, outside the credits. (Updated by the T023 audit: this line first gave six months and an older guess of the credit left.)
- **CPU credits:** the instance uses standard CPU credits, so a long CPU load slows it down instead of adding surplus-credit charges, which T4g's default "unlimited" mode would bill per vCPU-hour [read: EC2 "Unlimited mode concepts" and the standard mode pages, 27 Nov 2026; security review 2, finding 4]. The trade-off: a T4g gets no launch credits, so a new instance boots at its baseline speed, and the first boot is slower (OWNER_STEPS.md, "Later").
- **IAM and CloudFormation:** no additional charge. IAM roles and the OIDC provider are free, and CloudFormation is free for AWS resource types [read, price-gate.md section 15].
- **Not confirmed (T016):** whether a classic Free plan account may allocate an Elastic IP. No official page says. (Settled in D46: it may.) The owner checks it in the console before buying the domain (`deploy/DOMAIN_STEPS.md` steps 2 and 3, research, open question 5). The domain and DNS prices are read (price-gate.md sections 14 and 17). Session Manager has no additional charge for EC2 instances [read, PR #35 review].

## Project Structure

### Documentation (this feature)

```text
specs/002-aws-deploy/
├── spec.md
├── plan.md              # this file
├── price-gate.md        # official prices, read 26 Nov 2026
├── research.md          # design decisions R1 to R14 and open questions
├── data-model.md
├── contracts/api.md     # changes to the HTTP API and the question page
├── quickstart.md        # validation steps, local first, then on AWS by the owner
└── checklists/requirements.md
```

### Source Code (repository root)

```text
src/procrisk/api.py          # access code on /ask and /search, spending limits, /version, "starting" state, page; /docs off when deployed; AWS profile only if set
src/procrisk/spend.py        # thread-safe period and month budget backed by the spend_log table
src/procrisk/static/ask.html # the minimal question page
db/schema.sql                # adds the spend_log table
deploy/
├── template.yaml            # CloudFormation (R14): instance and instance profile, Elastic IP, security group, roles, OIDC provider, ECR, S3 bucket, Budget and stop action, a DNS record in the existing hosted zone. The alert email, domain and zone ID are stack parameters
├── compose.aws.yml          # the stack on the instance (no laptop paths, no published database port)
├── Caddyfile                # HTTPS for the domain with a free certificate, forwards to the API (R9)
├── OWNER_STEPS.md           # owner's one-time steps: parameters, "Create stack", first image push, dump upload (R14)
├── TEARDOWN.md              # owner's steps to end all recurring AWS costs (R13, FR-015)
├── RESTORE.md               # owner's steps to rebuild from the repository and the kept dump (R13, FR-015)
├── boot.sh                  # reads the parameters, pulls the image and starts (the 4-hour stop is a separate unit, D37)
└── restore_db.sh            # one-time restore from the S3 dump
.github/workflows/checks.yml # adds the arm64 image build; push on main only after tests and secret scan
tests/test_api_access.py     # access code on both endpoints, failed-try slow-down, starting state, version, page
tests/test_spend.py          # limits per question, period and month; restart keeps totals; concurrent requests; the real frozen make_call against the new budget
tests/test_api_spend.py      # every paid endpoint reserves before the call, including embeddings; the 429 messages
tests/test_db_connect.py     # database connections have a time limit
tests/test_deploy_files.py   # compose and Caddyfile publish no database or API port
tests/test_boot.py           # the start script exits cleanly when no image tag is chosen; the stop unit and `shutdown -h +240` in the template (D37)
requirements-dev.txt         # the template linter, for tests and CI only
tests/test_template.py       # the template parses and passes a template linter; inbound ports 80 and 443 only; IMDS hop limit 2; OIDC trust limited to main; no secret values in the template
docs/DECISIONS.md            # D34 onwards
README.md                    # visitor section (FR-014), setup and limits
```

**Structure Decision**: keep the single project. Deploy files go in a new `deploy/` folder, with the AWS setup as one CloudFormation template (owner's choice, 26 Nov 2026, research R14). No second service.

## Stage 2 outline (approved by the owner on 26 Nov 2026, tasks in `tasks.md`)

About 12 to 15 hours [guess]. Order:
1. Code, with tests, all local: access code, spending limits, `/version`, question page, arm64 image build in CI, and the CloudFormation template with its tests. No AWS.
2. Measure on the laptop: the API's memory, the image size, the dump size. Re-check the cost table.
3. Settle the open questions in research.md (Free plan rules for the Elastic IP and domain registration, the Budget exclusion, Caddy and Let's Encrypt).
4. Owner steps, few and small (R14): buy the domain, create the two SecureString parameters, deploy the template ("Create stack" with the file, typing the email, domain and zone ID, and ticking the IAM acknowledgement), and upload the dump.
5. First switch-on, the quickstart checks, a measured cost of one period, and the README and DECISIONS update.
6. A fresh audit before M3 is called done.

## Deployment reconciliation (10 Dec 2026)

For FR-017, reconcile the single template with the owner's verified deployment in D137. Reference the supplied AMI ID directly and use exact tag matches at higher priority than the general ECR cleanup rule. Retain the template's newer startup instructions for new instances. For an update on the existing stack that must leave the server alone, use its deployed template as the starting point and compare the proposed instance settings before applying anything.

Cover the AMI input, the lifecycle rules and the owner checks with local tests and the template linter (T025). The owner previews any later AWS change separately.

## Complexity Tracking

No constitution violations. One new folder (`deploy/`) holds files that only the owner's AWS steps use.
