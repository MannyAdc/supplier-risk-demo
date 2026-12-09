# proc-risk-assess-demo Constitution

## Core Principles

### I. Evidence-Backed Answers

Answers at Levels 1 to 4 usually quote the filing passage they came from, and code checks that the quote exists in
the filing. The tool explains filings and never recommends trades. Claims about the tool stay
honest: the quote check proves a quote exists, not that it supports the answer. The project is a
demo and is never called "production" or "scalable".

Rationale: the project's value is answers a reader can verify.

### II. Measured Escalation (NON-NEGOTIABLE)

A new retrieval level is built only when the level below has a measured failure on a question
type. Every level is compared with the levels below it on the same question set and the same
scoring. Negative results ("level N did not help on type X and cost Y") are reported.

Rationale: complexity must earn its place with evidence, not with expectation.

### III. Test-First, Reviewed Changes

New behaviour starts with a failing test, committed alone, then the code that makes it pass.
Every change reaches `main` through a pull request that a fresh reviewer has read, and the owner
merges. Evaluation keys are never visible to the system under test (for example, the XBRL tool
is switched off when XBRL is the answer key, and prompt examples are checked against all keys).

Rationale: tests that never failed prove nothing, and an answer key the model can see is a leak.

### IV. Cost and Account Safety

Every paid run (a batch of model calls, such as an evaluation run or a smoke run) needs the
owner's yes to its cost estimate first, as `AGENTS.md` rule 6 says. Every model is a named
setting, never hard-coded. No cloud resource is created before its price is read on the
official page. The AWS account stays on the Free plan. The owner does every sign-in, account step,
key and payment. Code asks the cloud library for credentials and never contains them.

Rationale: a personal demo cannot afford surprise bills or leaked keys.

### V. Sources and Honest Records

Facts about outside services come from their official pages or from a real call, and are tagged
[read], [tested] or [inference]. Times and counts come from tools, not memory. Every AI mistake
and every overruled suggestion is appended to `BUILD_LOG.md`.

Rationale: in the owner's earlier project, most lost time came from AI mistakes and from
platform assumptions nobody had checked.

## Constraints

- Public data only: SEC EDGAR filings, fetched with the declared User-Agent, under 10 requests
  per second.
- No personal data in the repository. Secrets stay out of files, commits, logs and chat.
- Region `ap-southeast-2`. Models: `deepseek.v3.2` (answers), `global.amazon.nova-2-lite-v1:0`
  (second model), `amazon.titan-embed-text-v2:0` (embeddings).
- One Postgres with pgvector for chunks, vectors, XBRL facts and later graph and evaluation tables.

## Development Workflow

- Work happens only inside a milestone the owner has approved. The one exception is the bug hunt before publishing, which the owner approved by name on 7 Dec 2026 (AGENTS.md rule 12, docs/DECISIONS.md D129).
- Feature branches, draft pull requests, one change per pull request, a loop of fresh reviews and
  fixes per pull request, owner merges with a merge commit.
- Local guards (pre-commit scan and tests, commit-msg check of the message and the commit's
  addresses, pre-push block on `main` and check of the pushed commits) and GitHub checks (tests and
  secret scan) catch mistakes. They do not stop a deliberate bypass.

## Governance

`AGENTS.md` holds the detailed rules and is read by every coding agent. This constitution states
the principles those rules serve. If the two disagree, the stricter rule applies until a pull
request fixes the disagreement. Amendments go through a pull request that the owner merges.
Versions follow semantic versioning: MAJOR for a removed or redefined principle, MINOR for a new
principle or section, PATCH for wording. Each pull request review checks the change against these
principles.

**Version**: 1.0.5 | **Ratified**: 2026-11-25 | **Last Amended**: 2026-12-08
