# Answer key review sheet (M5 hidden set)

For the owner. Each entry gives the question, the key, how the key was made and the filing passages it rests on.
Please mark each one: **agree**, **disagree** (with a reason), or **can't tell**.

**The owner's marks (2 Dec 2026):** agree on all 8. The owner's words in chat: "Just note as I agree for the 8 keys."

Contested keys: N-M-16, N-M-12, N-M-01. Random sample of confirmed keys: N-L-01, N-L-09, N-L-11, N-M-05, N-T-12 (`random.Random(20261202).sample` over the 43 confirmed keys sorted by id).

## N-M-16 (contested)

**Question:** Which of these companies say anything about hurricanes in their latest annual report?

**Key:** ['CAT', 'COST', 'CVX', 'JNJ', 'WMT', 'XOM']

**How the key was made:** full text scan of the newest 10-K of each company, pattern `\bhurricanes?\b`

**Passages the key rests on:**
  - CAT (0000018230-26-000008): "...g war, acts of terrorism or violence, civil unrest, fires, tornadoes, tsunamis, hurricanes, earthquakes, floods and other forms of severe weather in the United States or..."
  - COST (0000909832-26-000093): "...ents, including those impacted by climate change, such as extreme temperatures, hurricanes, typhoons, floods, earthquakes, wildfires, droughts; acts of terrorism or viole..."
  - CVX (0000093410-26-000078): "...isruption from natural or human causes beyond its control, including risks from hurricanes, severe storms, floods, heat waves, and other forms of severe weather; wildfire..."
  - JNJ (0000200406-26-000016): "...r shortages, site-specific incidents (such as fires), natural disasters such as hurricanes and other severe weather events, raw material shortages, lack of available insp..."
  - WMT (0000104169-26-000055): "...Natural disasters and weather conditions, which may include hurricanes, tropical storms, typhoons, floods, wildfires, cyclones, tornadoes, winter stor..."
  - XOM (0000034088-26-000045): "...eather events, natural disasters, human error, and similar events. For example, hurricanes may damage our offshore production facilities or coastal refining and petrochem..."

**Blind checkers:** team A ['AMD', 'CAT', 'COST', 'CVX', 'JNJ', 'JPM', 'WMT', 'XOM'], team B ['CAT', 'COST', 'CVX', 'JNJ', 'WMT', 'XOM'].

**Judges:** both_defensible; both_defensible; both_defensible.

- Other fair answer: AMD, CAT, COST, CVX, JNJ, JPM, WMT, XOM

**Your mark:** 

## N-M-12 (contested)

**Question:** Which companies discussed generative AI in their fiscal 2026 10-K filings?

**Key:** ['MSFT', 'NVDA']

**How the key was made:** full text scan of the fiscal 2026 10-K of each company that holds one, pattern `\bgenerative (?:AI|artificial intelligence)\b`

**Passages the key rests on:**
  - MSFT (0001193125-26-323660): "...Providing training on generative AI and greater access to digital learning and resources through skilling programs..."
  - NVDA (0001045810-26-000021): "...mmensely difficult or even impossible with traditional coding. Examples include generative AI, which can create new content such as text, code, images, audio, video, molecul..."

**Blind checkers:** team A ['MSFT', 'NVDA'], team B ['MSFT', 'NVDA'].

**Judges:** both_defensible; key_right; both_defensible.

- Other fair answer: AAPL, MSFT, NVDA

**Your mark:** 

## N-M-01 (contested)

**Question:** Lithium shows up in which companies' filings?

**Key:** ['CVX', 'F', 'JNJ', 'TSLA', 'XOM']

**How the key was made:** full text scan of the newest 10-K of each company, pattern `\blithium\b`

**Passages the key rests on:**
  - CVX (0000093410-26-000078): "...ormation in Northeast Texas and Southwest Arkansas for the purpose of exploring lithium development...."
  - F (0000037996-26-000015): "...tural gas), plastics/resins (e.g., polypropylene), battery raw materials (e.g., lithium, cobalt, nickel), and rare earth minerals (e.g., magnets, neodymium, dysprosium..."
  - JNJ (0000200406-26-000016): "...ciated with bipolar I or bipolar II disorder (bipolar depression) alone or with lithium or valproate; or to treat schizophrenia; CONCERTA (methylphenidate HCl) extende..."
  - TSLA (0001628280-26-003952): "...Powerwall and Megapack are our lithium-ion battery energy storage products. Powerwall, which we sell and lease to cust..."
  - XOM (0000034088-26-000045): "...fuels, ProxximaTM resin systems, carbon materials, low-carbon data centers, and lithium. Affiliates of ExxonMobil conduct extensive research programs in support of the..."

**Blind checkers:** team A ['CVX', 'F', 'JNJ', 'TSLA', 'XOM'], team B ['CVX', 'F', 'TSLA', 'XOM'].

**Judges:** key_right; key_right; key_right.


**Your mark:** 

## N-L-01 (random sample)

**Question:** Which companies brought up a government shutdown in each of their two latest annual reports?

**Key:** ['BA', 'INTC', 'JPM', 'LMT', 'XOM']

**How the key was made:** full text scan of both 10-Ks of each of the 20 companies, pattern `\bgovernment shut ?downs?\b|\bshut ?downs? of the (?:U\.?S\.? )?(?:federal )?government\b|\bfederal government shut ?down`

**Passages the key rests on:**
  - BA (0001628280-26-004357): "...ations for government departments or agencies would result in a full or partial government shutdown, which could impact our operations. In the event of a prolonged shutdown, requi..."
  - BA (0000012927-25-000015): "...ations for government departments or agencies would result in a full or partial government shutdown, which could impact our operations. In the event of a prolonged shutdown, requi..."
  - INTC (0000050863-26-000011): "...initiated an accounting consultation with the staff of the SEC. Due to the U.S. government shutdown, we were unable to conclude our consultation with the staff prior to our Q3 202..."
  - INTC (0000050863-25-000009): "...cts, congressional approval of appropriations, and can be adversely impacted by shutdowns of the US federal government and changes in US administration, including administrative priorities. Governme..."
  - JPM (0001628280-26-008131): "...•result in periodic shutdowns of the U.S. government..."
  - JPM (0000019617-25-000270): "...•result in periodic shutdowns of the U.S. government..."
  - LMT (0001628280-26-004195): "...ld adversely affect our business. Budget uncertainty, extended or repeated U.S. Government shutdowns, the use of continuing resolutions, and the federal debt ceiling can adversely..."
  - LMT (0000936468-25-000009): "...could adversely affect our business. Budget uncertainty, the potential for U.S. Government shutdowns, the use of continuing resolutions, and the federal debt ceiling can adversely..."
  - XOM (0000034088-26-000045): "...nd for energy and petrochemicals. Sovereign debt downgrades, defaults, extended government shutdowns, inability to access debt markets due to rating, banking, or legal constraints,..."
  - XOM (0000034088-25-000010): "...nd for energy and petrochemicals. Sovereign debt downgrades, defaults, extended government shutdowns, inability to access debt markets due to rating, banking, or legal constraints,..."

**Blind checkers:** team A ['BA', 'INTC', 'JPM', 'LMT', 'XOM'], team B ['BA', 'INTC', 'JPM', 'LMT', 'XOM'].

**Your mark:** 

## N-L-09 (random sample)

**Question:** How much cash did Lockheed Martin generate from operating activities in fiscal year 2025?

**Key:** 8557000000.0

**How the key was made:** XBRL NetCashProvidedByUsedInOperatingActivities

**Passages the key rests on:**
  - LMT (0001628280-26-004195): "...8,557..."

**Blind checkers:** team A 8557000000, team B 8557.

**Your mark:** 

## N-L-11 (random sample)

**Question:** How many shareholders of record did Caterpillar have at the end of 2025?

**Key:** 19227

**How the key was made:** filing text, read by hand

**Passages the key rests on:**
  - CAT (0000018230-26-000008): "...Shareholders of record at the end of 2025 totaled 19,227..."

**Blind checkers:** team A 19227, team B 19227.

**Your mark:** 

## N-M-05 (random sample)

**Question:** Which of the carmakers covered here cite the GDPR in their latest filing?

**Key:** ['TSLA']

**How the key was made:** full text scan of the newest 10-K of each company, among F, TSLA, pattern `\bGDPR\b|General Data Protection Regulation`

**Passages the key rests on:**
  - TSLA (0001628280-26-003952): "...offer, or result in adverse publicity and harm our reputation. For example, the General Data Protection Regulation applies to the processing of personal information collected from individuals lo..."

**Blind checkers:** team A ['TSLA'], team B ['TSLA'].

**Your mark:** 

## N-T-12 (random sample)

**Question:** Is cobalt still mentioned in Tesla's FY25 10-K the way it was in FY24?

**Key:** only fiscal 2024

**How the key was made:** Item 1A scan of both 10-Ks (the full text gives the same result), pattern `\bcobalt\b`

**Passages the key rests on:**
  - TSLA (0001628280-25-003063): "...part upon the prices and availability of raw materials such as lithium, nickel, cobalt and/or other metals. The prices for these materials fluctuate and their availab..."

**Blind checkers:** team A only fiscal 2024, team B only fiscal 2024.

**Your mark:** 
