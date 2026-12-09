# M4 proposal: company risk profiles, with a story and an interactive UI

Status: proposal, written 29 Nov 2026. Stage 1 approved on 29 Nov 2026 ("Approve stage 1"): the spec, plan, price check and mockup are in `specs/003-company-risk-profiles/`. Stage 2 (building) is not approved. Nothing in this proposal is built.

Later measurements (29 Nov 2026, specs/003 research.md R4): the Item 1A text was measured and the price re-read, so the paid run is now estimated at about USD 1 to 2, not USD 1 to 4. After the PR #84 review, the plan's time estimate is about 26 to 34 hours for M4 in all. Sections 3, 5 and 6 below keep the original proposal text, with a note where the plan replaced it.

## 1. Why: the gap the owner found

On 29 Nov 2026 the owner opened the demo and asked: where are the risk summaries? They are right. The demo is a question page only. One question at a time does not make a procurement risk assessment.

- The intended user was always a risk or procurement analyst who screens companies from their own filings (README, specs/001 spec.md).
- But M1 to M3 were all specified and built as a question-and-answer tool. No spec has a per-company summary.
- Claude never pointed out that gap. It will be logged in BUILD_LOG.md as an AI mistake.

## 2. The real-world problem (the story the demo should tell)

Before a buyer signs a contract with a supplier, someone must check two things. Can the supplier stay in business? What could disrupt it?

- Public buyers have written guidance for this. The UK Government Commercial Function's note "Assessing and monitoring the Economic and Financial Standing of Suppliers" lists standard ratios such as the acid ratio, operating margin, net debt to EBITDA and interest cover [read 25 Nov 2026, D17]. It also says that credit scores alone are not enough for critical contracts, and that past accounts lack a forward view.
- For a listed US supplier, the best public source is its own 10-K. A 10-K is often more than 100 pages. The forward view sits in Item 1A Risk Factors, in the company's own words.
- So an analyst must read two long filings per supplier, pull out the figures, find the risks, and see what changed since last year. That is slow, and a summary without sources cannot be trusted [inference].

What the demo shows: a one-page risk profile for each of the 20 companies, where every figure comes from XBRL and every risk statement comes with a quote from the filing that a script has checked. The analyst checks, instead of trusting.

What it is not: not a credit rating, not advice, and never a trade recommendation. It has had no outside professional review.

## 3. What the visitor would see

Changed on 29 Nov 2026 by the PR #84 review: the overview has no "New risks this year" column (the changes appear on each company page), and the company page is at `/company?ticker=XXX`. See specs/003 contracts/pages.md and the mockup.

The first page tells the story in one screen, then lets the visitor explore.

```
+------------------------------------------------------------------+
|  Supplier risk from public filings                               |
|  "Before you sign a contract, can this supplier last, and what   |
|   could disrupt it?"  3 short steps, drawn as a picture:         |
|   10-K filings  ->  checked figures and quotes  ->  one page     |
+------------------------------------------------------------------+
|  20 companies   [ sector v ]  [ sort by: acid ratio v ]          |
|  +--------+--------+--------+-----------+-------------+          |
|  | Co.    | Acid   | Op.    | Net debt/ | New risks   |          |
|  |        | ratio  | margin | EBITDA    | this year   |          |
|  | AAPL   | bar    | bar    | bar       | 2           |  click   |
|  | BA     | bar    | bar    | bar       | 4           |  a row   |
|  +--------+--------+--------+-----------+-------------+          |
+------------------------------------------------------------------+

Company page (for example Boeing):
+------------------------------------------------------------------+
| Financial standing   two years side by side, small charts,       |
|                      each figure links to its XBRL fact          |
| Main risk themes     5 to 8 themes, each opens to its quotes     |
|                      [v] Supply chain: "..." (Item 1A, checked)  |
| Dependence           suppliers or customers the filing names     |
| Changed since last   risks added and removed between the two     |
| year                 10-Ks, with the quote from each year        |
| Ask a follow-up      the existing question box, with the company |
|                      filled in (needs the access code, as today) |
+------------------------------------------------------------------+
```

Interactive parts: sort and filter the overview, open a company, expand a theme to read its quotes, switch years, and ask a follow-up. Charts are drawn in the page itself (inline SVG), so no outside chart service is needed.

The profiles are made once, on the laptop, and stored in Postgres. Reading them makes no model call. So, unlike questions, the overview and the company pages could be open to every visitor, without the access code. The question box keeps the access code. This is the owner's choice (open point 2).

## 4. How it would be built (rule 9: simpler first, measured)

| Part | How | How it is checked |
|---|---|---|
| Financial standing | More of the GOV.UK ratios, computed by code from the XBRL facts already in the database (all facts from FY2022 on are stored). No model. | Exact values, tested against the XBRL key, as type P is now. A ratio a company does not report is shown as "not reported", never guessed. |
| Risk themes | One paid run per filing over Item 1A: the main model groups the risks into themes and picks quotes. | Every quote goes through the existing quote check. Themes cannot be keyed by a script. So the owner reviews a sample, and the README says so (rule 8). |
| Dependence | The same run lists the suppliers and customers the filing names. | Quote check. Known limit (D17): large companies rarely name suppliers, so this is often empty. The page says so instead of hiding it. |
| Changed since last year | First a script compares the risk sub-headings of the two 10-Ks. A model step is added only if the script measurably fails (rule 9). | The script's result is a key that can be tested. Note: the chunker keeps Items, not the sub-headings inside Item 1A. Extracting them is new work and may fail on some filings. |
| Overview and company pages | New static pages and two read-only routes in the existing app. | Page tests, as for the question page now. |
| Story section | Text and one simple diagram on the first page and in the README. | Owner review. |

Level 3 is frozen (D28). M4 must not change its 16 frozen files. If one must change, a new hash is recorded, as in D29 and D31.

## 5. Cost

Replaced on 29 Nov 2026 by specs/003 research R4, R5 and R7: the paid run is about USD 1 to 2, and no new database dump is uploaded, because the profiles ship in the image.

- Paid model run, once: the main model over the Item 1A text of 40 filings. Estimate about USD 1 to 4 [inference: Item 1A sizes were not measured tonight, the database was down. DeepSeek v3.2 Sydney is USD 0.6386 per million input and USD 1.9055 per million output tokens, read 25 Nov 2026, D12]. A free dry run measures the real token count first. The run happens only after the owner says yes to that figure (rule 6).
- AWS: no new resource [inference, to be checked in the plan]. The same instance, database and domain. The profiles add a small table to the database dump, so the owner uploads a new dump once, and the image is rebuilt once.
- Each switch-on costs the same as now. Opening a profile makes no model call.

## 6. Time estimate

Replaced on 29 Nov 2026 by the specs/003 plan: about 26 to 34 hours for M4 in all, after a task for the access paths and page security was added.

About 25 to 32 hours [inference]. That is more than the 15 to 25 hours I said earlier, because the story section and the interactive UI are now in.

| Step | Hours |
|---|---|
| Stage 1: spec and plan with Spec Kit, price check, a clickable mockup for the owner to approve | 3 to 4 |
| Financial standing ratios and tests | 3 to 4 |
| Risk theme and dependence run, with tests on fakes, then the paid run | 5 to 7 |
| Changed since last year (sub-heading script and tests) | 3 to 4 |
| Overview, company pages and story section, with tests | 6 to 8 |
| Owner review of a sample, deploy (new image and dump), README, reviews and the "done" audit | about 5 |

Honest warning: M3 grew from about 12 hours to about 47.5. Most of the growth came from review fixes and account steps. M4 has fewer account steps, but the same review rules. The estimate is re-checked after stage 1, and any raise needs the owner's yes.

## 7. Order

1. Finish M3 first (the cost figure in PR #81, one switch-on, the last small PR). About 1 more hour.
2. If approved: M4 stage 1 (spec, plan, mockup). No code, no paid call, no AWS change.
3. The owner approves the mockup and the plan, then stage 2 builds it.

## 8. Open points for the owner

1. Approve M4 at all, and at what budget?
2. Should the profile pages be open to every visitor (no model cost), with only the question box behind the access code?
3. A red, amber or green flag per ratio would look clearer, but it starts to look like a rating. Proposal: show only the values, the two-year trend, and the GOV.UK guidance's own wording, with no score. Agree?
4. Keep the 20 companies, or change some to companies that are more typical suppliers?
