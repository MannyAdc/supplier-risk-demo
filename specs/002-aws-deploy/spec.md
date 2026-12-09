# Feature Specification: Run the filings demo on AWS (M3)

**Feature Branch**: `docs/m3-spec-price-gate`

**Created**: 2026-11-26

**Status**: Built and deployed (M3 stage 2, approved 26 Nov 2026, deployed 28 Nov 2026, D47), all tasks done (D57) on 30 Nov 2026. First written as the stage 1 draft.

**Input**: User description: "M3: deploy proc-risk-assess-demo on AWS so the filings question-and-answer demo runs without the owner's laptop. Goal: live questions, live service off by default and switched on when needed, with a short cost cap (option C). Constraints: Free plan, no upgrade, every resource priced first, the owner does all account steps, Claude never reads credentials, one attempt per model call, per-request cost cap. Must-haves: a visitor can ask a question and see the answer with its checked quotes; an owner-controlled on/off switch; a hard cost limit; CI/CD that builds and checks the image from GitHub; README and DECISIONS with real limits." (reworded 29 Nov 2026, owner's instruction)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A visitor asks a question and sees a checked answer (Priority: P1)

While the service is on, the owner shares a link. The visitor types a question about one of the 20 companies' 10-K filings, picks a retrieval level (0 to 3), and sees the answer, each quote, whether the quote check found it in the filing, and the cost of the question. The owner's laptop can be off.

**Why this priority**: this is the whole point of M3. Without it, the demo still depends on the laptop.

**Independent Test**: with the service switched on, ask 5 fixed questions (one per level and one Level 3 "which companies" question) from a device that is not the owner's laptop, and compare each answer, quote and quote-check result with the same question asked on the laptop.

**Acceptance Scenarios**:

1. **Given** the service is on, **When** the visitor asks a one-fact question from the development set (type A) at Level 2, **Then** they see an answer, at least one quote with its quote-check result, the filing it came from, and the cost.
2. **Given** the service is on, **When** the visitor asks a Level 3 "which companies mention X" question, **Then** they see the company list, a quote per company, and the route Level 3 took.
3. **Given** a question about a company or year outside the 40 filings, **When** it is asked, **Then** the answer is a refusal that names what is held, as it does locally.

---

### User Story 2 - The owner switches the live service on and off (Priority: P1)

Before a visit, the owner turns the service on. After it, the owner turns it off. While it is off, it costs as little as the design allows and answers no questions.

**Why this priority**: the owner chose "off by default, on when needed" so that the demo costs little and cannot run up model costs unseen.

**Independent Test**: the owner follows the written on and off steps, and then checks that the link answers when on and does not answer when off, and that the billing view shows no compute charge for the off period [the exact check is set by the plan].

**Acceptance Scenarios**:

1. **Given** the service is off, **When** the owner follows the "switch on" steps, **Then** the link answers a question within the time in SC-002.
2. **Given** the service is on, **When** the owner follows the "switch off" steps, **Then** the link stops answering, and the compute part of the cost stops.
3. **Given** the owner forgets to switch it off, **When** the automatic limit in FR-006 is reached, **Then** the service stops on its own.

---

### User Story 3 - Spending can never pass a hard limit (Priority: P1)

Whatever happens (a forgotten switch, many questions, a misuse of the link), the project's spending stays under a limit the owner set.

**Why this priority**: the account is a personal Free-plan account. A surprise bill or used-up credits would close the account (constitution IV).

**Independent Test**: show, from the plan's limits and the price gate, the worst-case spending in one month, and test each limit (per question, per switch-on period, per month) where a test is possible without paying.

**Acceptance Scenarios**:

1. **Given** one question would cost more than the per-question cap, **When** it is asked, **Then** it stops before the model call that would pass the cap, and says so.
2. **Given** the questions in one switch-on period reach that period's cap, **When** another question is asked, **Then** it is refused with a plain message.

---

### User Story 4 - Every change is built and checked from GitHub (Priority: P2)

When a pull request changes the code, GitHub builds the service image and runs the checks. Only what passed on `main` is what runs on AWS.

**Why this priority**: the owner's rules already require tests and a secret scan on every pull request. The deployed service must come from checked code, not from the laptop.

**Independent Test**: open a pull request that changes the service, and see the image build and checks run and pass. Then show that the deployed version names the commit it was built from.

**Acceptance Scenarios**:

1. **Given** a pull request, **When** it is opened, **Then** the image is built and the tests and secret scan run.
2. **Given** the service is on, **When** someone asks for its version, **Then** it names the `main` commit it was built from.

---

### User Story 5 - A reader of the repository sees the real limits (Priority: P2)

The README and `docs/DECISIONS.md` say what runs where, what it costs, how it is switched on and off, and its limits, including that the Free plan ends after six months or when credits run out and the account then closes.

**Why this priority**: the project's honesty rules (constitution I and V).

**Independent Test**: a fresh read-only reviewer checks every cost, limit and step in those files against the price gate and the deployed setup.

**Acceptance Scenarios**:

1. **Given** the deploy is finished, **When** a reader opens the README, **Then** they find the link policy, the on and off model, the monthly cost at the expected use, and the Free-plan end date risk.
2. **Given** a visitor who wants to try the demo, **When** they open the README, **Then** near the top they learn what the demo shows, that a question needs an access code, and how to ask the owner for one (FR-014).

### Edge Cases

- The service is switched on but the database is not ready yet: the link says "starting", not an error page with internal details.
- Bedrock is slow (as on 25 Nov 2026, when calls took about 3 times as long): a question waits up to the read timeout (120 s) and then fails with a plain message, one attempt only.
- The Free-plan credits run low: the project must not create new charges. The owner sees an alert before the limit (the existing USD 10 monthly budget alert, plus the plan's limits).
- The account closes when the Free plan ends: the deploy stops with it. The repository, README and results stay on GitHub. The plan says what a visitor sees then.
- Someone finds the link and sends many questions: without the access code (FR-004) they get no model call, and the per-period cap stops the cost even if a code leaks.
- A wrong access code is tried many times: refused each time, with no model call. The plan sets a simple rate limit on failed tries.
- A question tries to make the model reveal settings or credentials: the service holds no credentials in its files or answers. It gets them from the cloud role at run time.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The deployed service MUST answer the same question types at Levels 0 to 3 with the same answers, quotes and quote checks as the local service for the same commit, models and data.
- **FR-002**: The deployed service MUST hold the same 40 filings, chunks, vectors and XBRL facts as the local database, loaded from the repository's own scripts or a copy of the local database. No new SEC download is needed for the deploy.
- **FR-003**: A visitor MUST be able to ask a question and see the answer, each quote with its quote-check result, the filing named, the route (Level 3) and the cost, without any setup on their side. M3 includes a minimal question page for this: a question box, a level choice, and the answer with its quotes, quote checks, filing, route and cost (owner's answer, 26 Nov 2026: "Q1 A"). A fuller UI is a later milestone.
- **FR-004**: While the service is on, only someone with a valid access code may use any endpoint that can cause a paid call (asking and searching) (owner's answer, 26 Nov 2026: "Q2 B"). The owner sets the code and gives it to each visitor, and can change it before each switch-on. A question without a valid code is refused before any model call. The code never appears in the repository, a log or an answer.
- **FR-005**: The owner MUST be able to switch the live service on and off with written steps that take no more than the times in SC-002, using only the owner's own sign-in. Claude writes the steps and never performs account steps.
- **FR-006**: The service MUST stop on its own after a maximum time switched on, set by the owner (default: 4 hours), so a forgotten switch cannot run for days.
- **FR-007**: **Model spending** MUST have three limits, each enforced before the model call that would pass it, with a plain message: per question (the existing USD 0.25 for Level 3, and a reservation from the token limits for Levels 0 to 2), per switch-on period (default USD 1), and per calendar month (default USD 3). The period and month totals MUST survive a restart of the service. **Compute spending** (the machine, disk and address) cannot be refused per call. It MUST be bounded by the automatic stop (FR-006) and by the owner's starts, and the README states that. An AWS Budget stop action (USD 12 a month, above the worst normal month with all limits working, about USD 10.43) is a backstop only, because billing data arrives late (PR #35 review). The domain is bought outside AWS, so its yearly charge is not on the AWS bill (D39). The existing USD 10 alert stays.
- **FR-008**: Every AWS resource the plan uses MUST appear in the price gate with its price read on the official AWS page, in the Sydney region where the page gives one, with the date read. A resource whose price was not read is not created.
- **FR-009**: The deploy MUST keep the AWS account on the Free plan, and MUST use only services and sizes the Free plan allows, as read on the official Free plan page.
- **FR-010**: The service MUST get AWS credentials from the cloud role at run time. No access key is copied into the image, the repository, a log or chat.
- **FR-011**: GitHub MUST build the service image and run the tests and the secret scan on every pull request. The deployed image MUST come from a `main` commit that passed them, and the service MUST report that commit.
- **FR-012**: The README and `docs/DECISIONS.md` MUST state the setup, the on and off steps, the measured cost of one switch-on period, the expected monthly cost, every limit, and the Free-plan end risk. A fresh read-only audit checks them before M3 is called done.
- **FR-013**: The service MUST keep the existing model settings (named settings, never hard-coded), one attempt per model call, and the 120-second read timeout.
- **FR-014**: The README MUST have a short section for visitors, near the top, that says in plain words (owner's request, 26 Nov 2026):
  - what the demo does and what it shows: the main features and outputs (an answer from the company's own 10-K, each quote with its quote-check result, the filing it came from, the retrieval level and route, and the cost of the question)
  - that the live demo is off most of the time and is switched on from time to time
  - that asking a question needs an access code
  - how to ask the owner for a code: a contact route the owner chooses at build time, which never puts the owner's email address in the repository (AGENTS.md rule 2)

  It does not describe how the access code works inside the system. That belongs in `docs/DECISIONS.md`.
- **FR-015**: The owner MUST be able to end all recurring AWS costs with written teardown steps, and to rebuild the same service later from the repository and a copy of the database dump kept outside AWS, with written restore steps (owner's question, 26 Nov 2026). The README says when the live demo is off for good.
- **FR-016**: The AWS setup MUST be described as code in the repository, in one template that the owner deploys (owner's choice, 26 Nov 2026: "Yes, CloudFormation"). The template is checked by tests and reviewed in pull requests. Steps that the template cannot do (buying the domain, the secret parameters, uploading the data) are written as short owner steps. Values that must not be in the repository, such as the alert email address, are stack parameters the owner types at deploy time.

- **FR-017**: The template MUST take the chosen EC2 AMI ID as a required input with no automatic latest-image lookup. The ECR lifecycle policy MUST protect the exact recorded release and rollback tags while retaining the general five-image cleanup threshold. Before a routine stack update, the owner MUST review the proposed changes and stop if they include the instance.

### Key Entities

- **Live service**: the deployed question-and-answer service. Attributes: on or off, the commit it was built from, the time it was switched on, the spending in this period.
- **Filings data**: the 40 filings, 11,336 chunks with vectors, and XBRL facts, the same as local.
- **Cost limits**: per question, per switch-on period, per month. Each has a value and a current total.
- **Price gate record**: for each AWS resource, the official price, region, unit, page address and date read, and whether the Free plan allows it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With the service on and the owner's laptop off, 5 fixed test questions (Levels 0 to 3) asked from another device give the same answers and quote-check results as on the laptop for the same commit (Level 3 replies may vary from run to run, so its check is "same route, and every quote passes").
- **SC-002**: The owner can switch the service on, and it answers its first question within 10 minutes. Switching it off takes under 2 minutes of the owner's time.
- **SC-003**: Model spending stays under each limit in FR-007 in every test, including after a restart. The plan shows the worst-case month for compute and fixed costs at 20 starts of 4 hours each, and it is under USD 7, plus the domain.
- **SC-004**: At the expected use (about 20 hours switched on and 100 questions a month), the measured cost of one real switch-on period, scaled to a month, is within the price gate's estimate, and under USD 8 a month plus the domain.
- **SC-005**: A typical question at Level 2 answers in under 15 seconds, and the median Level 3 question in under 60 seconds, when Bedrock is at its usual speed.
- **SC-006**: A fresh read-only audit finds no cost, limit or step in the README and DECISIONS that the price gate or the deployed setup contradicts.

## Assumptions

- The owner's end state is option C (owner, 25 Nov 2026, docs/DECISIONS.md D40): one small machine running the existing service and database, off by default, switched on when needed. Always-on is out of scope unless the price gate shows it is cheap enough and the owner asks for it.
- HTTPS: a domain, a fixed public address and a free certificate (owner's choice, 26 Nov 2026: "Domain and fixed IP"). The link stays the same between switch-ons.
- Database inside the same machine versus a managed database is decided in the plan, by the price gate and the Free-plan rules, not in this spec.
- S3 is used only if the plan needs it (for example, to hold a database copy for a fast restore). It is not a goal by itself.
- The older plan lines that put model comparisons (long context against retrieval, model against model) in M3 are out of scope. The owner's milestone table says M3 is the deploy.
- The data does not change during M3. No new filings are downloaded.
- The account stays on the Free plan. The Free plan ends six months after the account was made, or earlier when credits run out, and the account then closes automatically [read, AWS Free plan page, 24 Nov 2026]. The deploy accepts that limit and states it.
- The existing USD 10 monthly budget alert stays. It is an alert, not a cap.
- M3 stage 1 (this spec, the plan, the price gate) creates no AWS resource and makes no paid call.
