# The owner's check of 8 M6 keys (measurement-rules section 7)

The 8 questions were drawn before the unseal, from the IDs alone, with the seed 20261202. For each one, please say **agree** or **disagree**, and for a disagree, why. The writer and both blind agent teams agreed on all 8 keys (`key_check`). No question here has a negative key: the one question without evidence, `M6-T-08`, was not drawn.

A key you reject leaves its question out of every result, by ID (`--drop`), and the reason goes in `docs/DECISIONS.md`. No key is corrected after the unseal.

**Claude's word search, to help (free, over the chunk text of all 40 filings, 3 Dec 2026) [tested].** It checks the 4 keys built on one word pattern, not the 3 that need meaning (`M6-M-10`, `M6-B-12`, `M6-L-09`) or `M6-L-04`, whose answer is a name in its passage:
- `M6-M-03`: "earthquake" appears in the fiscal 2025 filings of exactly the 14 key companies.
- `M6-T-01`: "Red Sea" appears in Tesla's fiscal 2024 filing only.
- `M6-T-05`: "deepfake" appears in Apple's fiscal 2026 filing only.
- `M6-B-03`: "One Big Beautiful Bill" appears in the fiscal 2025 filing of exactly the 10 key companies, and in no fiscal 2024 filing. CAT, GOOGL, JPM and XOM name it in neither year.

---

## 1. `M6-M-03` (many companies, one year)

**Question:** In the FY25 filings, which firms bring up earthquakes?

**Key:** 14 companies: AAPL, AMD, CAT, COST, CVX, GOOGL, INTC, JNJ, LMT, MSFT, NVDA, TSLA, WMT, XOM. The other 6 (AMZN, BA, F, JPM, PFE, PG) do not mention "earthquake" in their fiscal 2025 filing.

**Rule:** the word "earthquake" or "earthquakes", in any case. "FY25" means the fiscal 2025 filing of each company.

**Evidence (one passage per company, all in Item 1A):**
- AAPL: "...are in locations that are prone to earthquakes and other natural disasters..."
- MSFT: "...because of a major earthquake, weather event, cyberattack..."
- NVDA: "...closures related to heat waves, earthquakes, fires, or other natural disasters..."
- AMD: "...located in areas that are susceptible to earthquakes and tsunamis..."
- INTC: "...in locations that are prone to earthquakes and other natural disasters..."
- GOOGL: "...data centers are located in areas with a high risk of major earthquakes..."
- TSLA: "...major disasters such as earthquakes, floods or other climate-related events..."
- WMT: "...other natural disasters such as earthquakes and tsunamis..."
- COST: "...hurricanes, typhoons, floods, earthquakes, wildfires, droughts..."
- JNJ: "...such as a hurricane, tornado, earthquake, wildfire or flooding..."
- XOM: "...extreme rainfall events, and earthquakes..."
- CVX: "...fires; earthquakes; system failures; cyber threats..."
- LMT: "...certain natural hazards such as earthquakes, fires or extreme weather..."
- CAT: "The occurrence of a major earthquake, fire, flood, tsunami..."

**Your verdict:**

---

## 2. `M6-M-10` (many companies, newest filings, needs meaning)

**Question:** Going by the latest annual reports of Lockheed Martin, Exxon Mobil, Johnson & Johnson, Ford, Boeing and Caterpillar, which of them handed part of their pension obligations over to insurers during that year?

**Key:** LMT, XOM.

**Rule (yes_rule):** a filing counts as yes when it says the company or its pension plan bought a group annuity contract from an insurer, or otherwise transferred pension obligations to an insurance company, during the fiscal year the filing covers. Holding annuity contracts as plan assets, or a transfer completed in an earlier year, does not count.

**Evidence:**
- LMT (Item 7): "transfer of $943 million of our gross defined benefit pension obligations and related plan assets to insurance companies in December 2025"
- XOM (Item 8): "The U.S. ExxonMobil Pension Plan purchased a group annuity contract from an insurer in 2025 for $767 million to transfer obligations to pay future benefits."

**Your verdict:**

---

## 3. `M6-T-01` (one company, two years)

**Question:** Did Tesla mention the Red Sea in its 2024 or 2025 annual report?

**Key:** only fiscal 2024. Options: both, only fiscal 2024, only fiscal 2025, neither.

**Rule:** the words "Red Sea", in any case.

**Evidence:**
- TSLA fiscal 2024 (Item 7): "...shipping diversions caused by the Red Sea conflict and an arson attack..."
- The fiscal 2025 filing does not mention it.

**Your verdict:**

---

## 4. `M6-T-05` (one company, two years)

**Question:** Apple's annual reports for fiscal 2025 and fiscal 2026: which of them mention deepfakes?

**Key:** only fiscal 2026.

**Rule:** "deepfake" or "deepfakes", in any case.

**Evidence:**
- AAPL fiscal 2026 (Item 1A): "...generate deepfake content designed to bypass authentication protocols..."
- The fiscal 2025 filing does not mention it.

**Your verdict:**

---

## 5. `M6-B-03` (many companies, two years, the new path)

**Question:** Which companies name the One Big Beautiful Bill in their fiscal 2025 report but not in their fiscal 2024 report?

**Key:** 10 companies: AMD, AMZN, BA, CVX, F, INTC, JNJ, LMT, PFE, TSLA. Relation: newer only.

**Not compared**, because they hold a fiscal 2025 filing but no fiscal 2024 filing here (their two filings are fiscal 2025 and 2026): AAPL, MSFT, NVDA, WMT, COST, PG.

**Rule:** the words "One Big Beautiful Bill", in any case. The other 4 companies that hold both years (CAT, GOOGL, JPM, XOM) do not fit, because they name it in neither year.

**Evidence (fiscal 2025 filings):**
- AMD (Item 7): "In July 2025, the One Big Beautiful Bill Act (OBBBA) was enacted into law..."
- INTC (Item 7): "On July 4, 2025, the One Big Beautiful Bill Act... was signed into law..."
- AMZN (Item 7): "The One Big Beautiful Bill Act of 2025 (the 2025 Tax Act) made changes..."
- TSLA (Item 1): "IRA incentives were subsequently substantially curtailed by the One Big Beautiful Bill Act..."
- JNJ (Item 8): "The United States enacted into law on July 4, 2025, the One Big Beautiful Bill Act..."
- PFE (cover): "OBBBA | One Big Beautiful Bill Act"
- CVX (Item 8): "...provided by the One Big Beautiful Bill Act of 2025..."
- BA (Item 7): "In July 2025, the One Big Beautiful Bill Act appropriated an additional $156 billion for national defense"
- LMT (Item 7): "The One Big Beautiful Bill Act was signed by the President on July 4, 2025..."
- F (Item 7): "On July 4, 2025, P.L. 119-21 (otherwise known as the One Big Beautiful Bill Act) was signed into law..."

**Your verdict:**

---

## 6. `M6-B-12` (many companies, two years, the new path, needs meaning)

**Question:** Did US export rules force Nvidia, AMD, Intel, Apple or Microsoft to book a charge in either of their last two reports? Name them.

**Key:** AMD, NVDA. Relation: either (in at least one of each company's two filings).

**Rule (yes_rule):** a filing counts as yes when it says the company recorded a charge (for example an inventory write-down or related charges) because of U.S. export controls or licence requirements. A risk that such charges could happen does not count.

**Evidence:**
- AMD (Item 1A): "As a result of the restriction, we incurred approximately $800 million in inventory and related charges in the second quarter of 2025."
- NVDA (Item 1): "we incurred a $4.5 billion charge in the first quarter of fiscal year 2026 associated with H20"

**Your verdict:**

---

## 7. `M6-L-04` (Level 2 path)

**Question:** Which accounting firm audited JPMorgan Chase's financial statements for 2025?

**Key:** PricewaterhouseCoopers LLP.

**Evidence:**
- JPM (Item 7): "has been audited by PricewaterhouseCoopers LLP, an independent registered public accounting firm"

**Your verdict:**

---

## 8. `M6-L-09` (Level 2 path, needs meaning)

**Question:** In Boeing's 2024 annual report, what made the company pause most of its commercial airplane production late that year?

**Key:** an answer that holds "strike", "work stoppage" or "walkout", not negated.

**Rule (yes_rule):** the answer counts when it names the strike (work stoppage) by Boeing's own IAM District 751 machinists as the cause.

**Evidence:**
- BA fiscal 2024 (Item 1): "As a result of the strike, we paused production of our commercial aircraft (other than the 787 production in Charleston)"

**Your verdict:**
