# The owner's check of 6 M7 keys (measurement-rules section 5)

**The owner's verdict:** agree with all 6 ("Agree all", in chat, 6 Dec 2026, D125). The verdict lines below are left as the owner saw them.

The 6 questions were drawn before the set existed, from the IDs alone, with the seed 20261203. M7-L-01, which is left out (D124), was not drawn. For each one, please say **agree** or **disagree**, and for a disagree, why. The writer and both blind agent teams agreed on all 6 keys (`key_check`).

A key you reject leaves its question out of every result, by ID (`--drop`), and the reason goes in `docs/DECISIONS.md`. No key is corrected after the unseal.

**Claude's word search, to help (free, over the full text of all 40 filings, 6 Dec 2026) [tested].** It checks the 2 keys built on one word, not the 2 that need meaning (`M7-B-03`, `M7-M-08`) or the 2 figures, whose passages are below:
- `M7-B-01`: "Argentina" is in both of the last two filings of exactly the 4 key companies: CVX, JNJ and XOM (fiscal 2024 and 2025) and PG (fiscal 2025 and 2026). No other company has it in either of its last two.
- `M7-M-03`: "forced labor" is in the fiscal 2024 filing of exactly the 5 key companies. AAPL, COST, MSFT, NVDA, PG and WMT hold no fiscal 2024 filing here, so they cannot be named.

---

## 1. `M7-B-01` (many companies, two years)

**Question:** Show me the companies that talk about Argentina in each of their last two 10-Ks.

**Key:** 4 companies: CVX, JNJ, PG, XOM.

**Rule:** the word "Argentina", in any case, in both of the company's last two filings.

**Evidence (one passage per filing):**
- PG fiscal 2025 and 2026: "...primarily in certain Enterprise Markets, including Argentina and Nigeria..."
- JNJ fiscal 2024 and 2025: "...The Company has accounted for operations in Argentina, Venezuela, Turkey and Egypt..."
- XOM fiscal 2024: "...2024 $215 million gain mainly due to Argentina divestment..." and fiscal 2025: "...2024 $0.2 billion gain mainly due to Argentina divestment..."
- CVX fiscal 2024: "...business activities in the following countries: Angola, Argentina, Australia..." and fiscal 2025: "...In Argentina, a negative revision of 33 million BOE..."

**Your verdict:**

## 2. `M7-B-03` (named companies, two years, needs meaning)

**Question:** Amazon, Boeing, Caterpillar, Chevron, Intel, Lockheed Martin, Pfizer: who went without any stock buyback in both 2024 and 2025?

**Key:** 4 companies: AMZN, BA, INTC, PFE. Caterpillar, Chevron and Lockheed Martin bought back shares in at least one of the two years.

**Rule:** a filing counts as yes when it shows that the company bought back none of its own common stock under a repurchase program or in the open market during that fiscal year. Shares kept back to pay employee taxes do not count as a buyback.

**Evidence:**
- AMZN fiscal 2024: "There were no repurchases of common stock in 2023 or 2024." Fiscal 2025: "There were no repurchases of our common stock in 2023, 2024, or 2025."
- BA fiscal 2024: "We did not purchase any shares of our common stock in the open market pursuant to a repurchase program." Fiscal 2025: "Our open market common stock repurchase program was terminated in March 2020."
- INTC fiscal 2024: "no shares were repurchased during the fiscal year ending December 28, 2024". Fiscal 2025: "no shares were repurchased during the fiscal year ending December 27, 2025".
- PFE fiscal 2024: "...$3.3 billion with no repurchases in 2024". Fiscal 2025: "...$3.3 billion with no repurchases in 2025".

**Your verdict:**

## 3. `M7-M-03` (many companies, one year)

**Question:** Please list the businesses that refer to forced labor in the annual report for fiscal year 2024.

**Key:** 5 companies: AMD, F, GOOGL, INTC, TSLA.

**Rule:** the words "forced labor", in any case, in the company's fiscal 2024 filing.

**Evidence:**
- AMD: "...continue to focus on eliminating risks of forced labor in supply chains..."
- INTC: "...governed by regulations prohibiting the use of forced labor (e.g., mining conflict minerals)..."
- GOOGL: "...trade disputes and barriers, forced labor concerns, sustainability sourcing requirements..."
- TSLA: "...We have a zero-tolerance policy when it comes to child or forced labor and human trafficking..."
- F: "...in compliance with the Uyghur Forced Labor Prevention Act and similar regulations..."

**Your verdict:**

## 4. `M7-M-08` (named companies, latest filings, needs meaning)

**Question:** Which of Alphabet, Apple, Intel, Microsoft, Nvidia and Tesla are being taken to court by the US federal government for unfairly shutting out rivals? Go by the latest filings.

**Key:** 2 companies: GOOGL and AAPL. Intel, Microsoft, Nvidia and Tesla are not.

**Rule:** a filing counts as yes when it describes a court case, not yet finally decided, that a US federal agency brought against the company under competition (antitrust) law.

**Evidence:**
- GOOGL (latest filing): "In October 2020, the DOJ and a number of state Attorneys General filed a lawsuit in the US District Court for the District of Columbia"
- AAPL (latest filing): "the DOJ and a number of state and district attorneys general filed a civil antitrust lawsuit"

**Your verdict:**

## 5. `M7-L-02` (one company, a figure)

**Question:** By what amount did the inventories on Caterpillar's balance sheet go up or down over fiscal 2025, comparing year-end with the year-end before?

**Key:** up by USD 1,308 million (from 16,827 to 18,135 million). The question names no unit, so the key is in full dollars: 1,308,000,000.

**Evidence:** Caterpillar fiscal 2025, Item 7: "Inventories | 18,135 | 16,827" (USD millions).

**Your verdict:**

## 6. `M7-L-03` (one company, a figure)

**Question:** What number of its own shares did Costco buy back during fiscal year 2026?

**Key:** 891,000 shares.

**Evidence:** Costco fiscal 2026, Item 7: "During 2026 and 2025, we repurchased 891,000 and 943,000 shares of common stock"

**Your verdict:**
