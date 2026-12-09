# Data model: Run the filings demo on AWS (M3)

The filings data is the same as local (FR-002). M3 adds one small table (`spend_log`), runtime state and settings. Revised after the PR #35 review.

## Spend log (new table)

| Column | Meaning |
|---|---|
| at | time of the call |
| level | 0 to 3, or "search" |
| kind | answer (Levels 0 to 2), level3 (every Level 3 call, because the frozen Level 3 code does not say which step it is) or embedding |
| cost_micro | the cost in whole micro-dollars (as in RunBudget, so sums do not drift): the worst case while the call runs, then the real cost from the tokens and `config/prices.json` |

Period total: rows since `PERIOD_START`, which boot.sh will set to the instance boot time (T013), so on AWS an API restart inside one switch-on keeps the period. Month total: rows since the first of the calendar month. On AWS both survive a restart. On the laptop, without `PERIOD_START`, the period starts with the process.

## Live service

| Field | Meaning | Where it lives |
|---|---|---|
| state | stopped or running | the EC2 instance state, changed only by the owner (start) or by the 4-hour stop and the Budget action (stop) |
| commit | the `main` commit the image was built from | build argument in the image, returned by `GET /version` |
| started_at | when the service started | API memory, set at start |
| stop_at | started_at plus 4 hours | the operating-system timer set at boot |

State changes: stopped → running (owner starts it). running → stopped (owner, the 4-hour timer, or the Budget action). There is no other state.

## Access code

| Field | Meaning | Rule |
|---|---|---|
| value | the code a visitor types | generated at random, at least 128 bits, stored by the owner in Parameter Store, never in the repository, logs or answers |
| loaded_at | when the API read it | at start. A changed code takes effect at the next start |
| failed tries | wrong or missing codes across all clients in the last minute | after 20, each further failed try waits 2 seconds. A valid code is never blocked |

## Spending limits

| Limit | Default | Scope | Enforced by |
|---|---|---|---|
| per question | USD 0.25 at Level 3, token-limit worst case at Levels 0 to 2 | one request | a reservation before each call |
| per period (models) | USD 1 | from start to stop | the API, from `spend_log`, under a lock |
| per month (models) | USD 3 | calendar month | the API, from `spend_log`, under a lock |
| per month (whole project) | USD 12 (the domain is bought outside AWS, D39) | the AWS account | AWS Budget stop action, plus the existing USD 10 alert. A backstop only, because billing data lags |
| compute | 4 hours per start | each switch-on | the operating-system stop scheduled first at boot |

## Price gate record

One row per AWS resource in `price-gate.md`: the price, unit, region, source address and date read, and whether the Free plan allows it. A resource without a read price is not created (FR-008).
