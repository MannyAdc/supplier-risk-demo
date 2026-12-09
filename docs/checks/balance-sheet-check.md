# Balance-sheet check of 3 companies (29 Nov 2026)

A separate Claude checker wrote this report. It was started by the building agent and saw only the check sheet and the three filings as HTML files on the laptop. It made no network request and edited no repository file. The report is kept word for word. Only the local paths of the checker's own scripts were removed. Who made and who checked each result: docs/DECISIONS.md D50.

---

All 37 rows match: 10 for Chevron, 14 for Boeing and 13 for Lockheed Martin. Every figure is in the FY2025 column and in USD millions, and every line label means what the sheet's "Input" says. Each figure was checked in the local HTML file [tested]. I made no network request and edited no repository file.

## Chevron (CVX)

| Input | Sheet | Found | Statement and line label | Match | Note |
|---|---|---|---|---|---|
| Current assets | 38,552 | 38,552 | Balance sheet, "Total Current Assets" | yes | |
| Inventories | 9,711 | 9,711 | Balance sheet, "Total inventories" | yes | Crude 6,640 + chemicals 571 + materials 2,500 |
| Current liabilities | 33,387 | 33,387 | Balance sheet, "Total Current Liabilities" | yes | |
| Long-term debt | 39,781 | 39,781 | Balance sheet, "Long-term debt" (footnote 1) | yes | Includes 659 of finance lease liabilities |
| Short-term debt | 977 | 977 | Balance sheet, "Short-term debt" | yes | Includes 786 of finance leases (leases note) |
| Total debt | 40,758 | 40,758 | MD&A tables, "Total debt" | yes | Not on the face of the balance sheet. Equals 977 + 39,781 |
| Operating lease liabilities | 5,985 | 5,985 | Leases note, "Total lease liabilities", Operating Leases column | yes | Current 1,831 (in Accrued liabilities) + noncurrent 4,154. Finance leases (1,445) are already inside debt |
| Cash, with restricted cash | 7,285 | 7,285 | Cash flow statement, "...at December 31", and cash note "Total cash, cash equivalents and restricted cash" | yes | Includes 992 of restricted cash (174 + 818). Plain cash on the balance sheet is 6,293 |
| Operating cash flow | 33,939 | 33,939 | Cash flow statement, "Net Cash Provided by Operating Activities" | yes | |
| Capital spending | 17,347 | 17,347 | Cash flow statement, "Capital expenditures" | yes | Chevron's definition: PP&E additions 16,830 + investments 225 + dry hole 292 |

## Boeing (BA)

| Input | Sheet | Found | Statement and line label | Match | Note |
|---|---|---|---|---|---|
| Current assets | 128,459 | 128,459 | Balance sheet, "Total current assets" | yes | |
| Inventories | 84,679 | 84,679 | Balance sheet, "Inventories" | yes | |
| Current liabilities | 108,115 | 108,115 | Balance sheet, "Total current liabilities" | yes | |
| Revenue | 89,463 | 89,463 | Income statement, "Total revenues" | yes | The label is "Total revenues", not "Revenues" |
| Operating profit | 4,281 | 4,281 | Income statement, "Earnings/(loss) from operations" | yes | Includes a 9,672 "Gain on dispositions, net". Without it, operations show a loss |
| Long-term debt | 45,637 | 45,637 | Balance sheet, "Long-term debt" | yes | |
| Current debt | 8,461 | 8,461 | Balance sheet, "Short-term debt and current portion of long-term debt" | yes | Includes finance leases (debt note) |
| Operating lease liabilities | 2,267 | 2,267 | Leases note, "Total operating lease liabilities" | yes | Current 335 + non-current 1,932. In a note, not on the face of the balance sheet |
| Cash | 10,921 | 10,921 | Balance sheet, "Cash and cash equivalents" | yes | Excludes 742 of restricted cash. With it: 11,663 |
| Short-term investments | 18,479 | 18,479 | Balance sheet, "Short-term and other investments" | yes | The line includes "other" investments |
| D&A | 1,953 | 1,953 | Cash flow statement, "Depreciation and amortization" | yes | |
| Interest paid | 2,630 | 2,630 | Debt note text: "interest payments, net of amounts capitalized" | yes | Sentence in a note, not a table. Interest incurred was 2,956, capitalized 185 |
| Operating cash flow | 1,065 | 1,065 | Cash flow statement, "Net cash provided/(used) by operating activities" | yes | |
| Capital spending | 2,942 | 2,942 | Cash flow statement, "Payments to acquire property, plant and equipment" | yes | Shown as (2,942) |

## Lockheed Martin (LMT)

| Input | Sheet | Found | Statement and line label | Match | Note |
|---|---|---|---|---|---|
| Current assets | 25,362 | 25,362 | Balance sheet, "Total current assets" | yes | |
| Inventories | 3,524 | 3,524 | Balance sheet, "Inventories" | yes | Contract assets (13,001) are a separate line |
| Current liabilities | 23,335 | 23,335 | Balance sheet, "Total current liabilities" | yes | |
| Revenue | 75,048 | 75,048 | Income statement, "Total sales" | yes | |
| Operating profit | 7,731 | 7,731 | Income statement, "Operating profit" | yes | |
| Long-term debt | 20,532 | 20,532 | Balance sheet and debt note, "Long-term debt, net" | yes | Net of 1,214 discounts and costs. Gross debt is 22,914 |
| Current debt | 1,168 | 1,168 | Balance sheet, "Current maturities of long-term debt" | yes | |
| Operating lease liabilities | 1,071 | 1,071 | Leases note, maturity table "Total" after imputed interest | yes | Discounted value: 1,212 payments minus 141 interest. The text rounds it to "$1.1 billion" |
| Cash | 4,121 | 4,121 | Balance sheet, "Cash and cash equivalents" | yes | |
| D&A | 1,687 | 1,687 | Cash flow statement, "Depreciation and amortization" | yes | Same in the segment note |
| Interest paid | 1,000 | about 1,000 | Debt note text: "interest payments of approximately $ 1.0 billion" | yes | Rounded in the filing. The true figure could be about 950 to 1,049. Interest expense is 1,118 |
| Operating cash flow | 8,557 | 8,557 | Cash flow statement, "Net cash provided by operating activities" | yes | |
| Capital spending | 1,649 | 1,649 | Cash flow statement, "Capital expenditures" | yes | Shown as (1,649) |

## Things a reader should know

1. **Cash is measured differently for Chevron.** Chevron's figure includes 992 of restricted cash. Boeing and Lockheed use plain cash, and Boeing excludes 742 of restricted cash. Plain cash for Chevron would be 6,293. This changes any net debt comparison across the three.
2. **Boeing's operating profit comes from a one-time gain.** The 4,281 includes a 9,672 gain on dispositions. Without it, operations show a loss of about 5,391. An operating margin or interest cover built on 4,281 overstates how the business performed.
3. **Lockheed's interest paid is a rounded figure.** The filing says only "approximately $1.0 billion".
4. **Chevron's capital spending is broader than PP&E.** It also counts investments and dry holes. PP&E additions alone are 16,830.
5. **Finance leases are already inside debt.** For Chevron and Boeing, finance leases sit in the debt lines. Adding the operating lease figures to debt does not count them twice.
6. **Some figures are not on the face of a statement.** Chevron total debt is in MD&A. Every lease figure is in a leases note. Both interest paid figures are sentences in a debt note.

Nothing surprising beyond these notes. The sheet's "Search for" text for Boeing revenue is "Revenues", while the income statement says "Total revenues". The number is the same.

---

Note added by the building agent: point 2 above is the checker's wording. research R1 tells the same fact more neutrally, and adds the 5,283 of reach-forward losses in the same operating profit (PR #94 review, finding 4).
