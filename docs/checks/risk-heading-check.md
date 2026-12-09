# Risk-heading sample check: AAPL, BA, JPM (29 Nov 2026)

A separate Claude checker wrote this report. It was started by the building agent and saw only the check sheet and the six filings as HTML files on the laptop. It wrote its own small scripts to read Item 1A and to compare texts, and did not use this project's code. It made no network request and edited no repository file. The report is kept word for word. Only the local paths of the checker's own scripts were removed. Who made and who checked each result: docs/DECISIONS.md D50.

---

I checked the sheet against the local HTML only. I made no network call and edited no repository file. My scripts are extract.py and extract2.py (pull out Item 1A and mark bold, italic and lead-in text), body.py (compares the text under two headings) and jpm_compare.py. Everything below was [tested] on the files. Nothing comes from memory.

**Apple FY2025 to FY2026**

| Pair or change | Verdict | Reason (from the filing) |
|---|---|---|
| 1 | same risk | Text match 0.86. FY2026 adds "artificial intelligence agents that require access to personal data". |
| 2 | same risk | Match 0.81. Adds "rising costs for key components such as advanced semiconductors". |
| 3 | same risk, much wider | Match 0.50, and the text grew from 279 to 673 words. New part: "depends on access to sufficient compute capacity and storage resources". |
| 4 | same risk | Match 0.80. Adds "significant investments in artificial intelligence technologies". |
| 5 | same risk | Match 1.00. The text under the heading is word-for-word the same. |
| 6 | same risk | Match 0.94. Only the heading was shortened. |
| 7 | same risk | Match 0.81. Adds that governments "can impose sudden restrictions with limited or no notice". |
| 8 | same risk | Match 0.64. Much longer, with more on class actions and AI legal claims. |
| 9 | same risk | Match 0.63. Adds that AI is "inherently nondeterministic". |
| 10 | same risk | Match 0.69. Adds AI-driven phishing ("highly targeted phishing campaigns"). |
| Added: "Issues related to artificial intelligence..." | really added | The phrase is not in FY2025 Item 1A. FY2025 mentions AI only inside other risks, for example "such as artificial intelligence features, can increase these... risks". |

**Boeing FY2024 to FY2025**

| Pair or change | Verdict | Reason |
|---|---|---|
| 11 | same risk | Same text. Only "achieve and maintain" changed. FY2025 adds "increasing the 737 production rate to 47 per month". |
| 12 | same risk | Match 0.98. |
| 13 | same risk | Match 0.96. Adds "or cause reputational harm". |
| 14 | same risk | Match 0.67. The examples were updated, and the 2024 strike example was dropped. |
| 15 | same risk | Match 0.75. Tariff detail added: "certain customers in China paused accepting deliveries". |
| 16 | same risk | Same dilution risk. The cause changed from Spirit closing shares to "the Spirit Exchangeable Notes". |
| Removed: Spirit pending acquisition | really removed (heading), but the topic continues | "pending acquisition" and "Merger Agreement" appear 0 times in FY2025. But the general mergers risk in FY2025 says "The Spirit Acquisition closed in December 2025, and difficulties in integrating Spirit...". The risk that the deal might not close is gone. The integration risk stayed. |
| Removed: customer financing concentration | really removed | "customer financ", "concentrat", "717", "financing receivable" and "redeploy" all appear 0 times in FY2025 Item 1A. |

Heading counts confirm there are no other changes. Boeing has 26 risk headings in FY2024 and 24 in FY2025 (26 minus 2 removed). Apple has 27 and 28 (27 plus 1 added).

**Question 3 (JPMorganChase): I agree with "not compared", but the reason should change.**

The headline number is right. 7 headings are exactly the same in both years. I count 42 risk headings in FY2024 and 43 in FY2025, so "7 of 43" holds only for FY2025. Most of the other headings are the same risk with new wording. I checked by comparing the text under each heading.

I could not reproduce the sheet's example. My plain word-overlap of headings paired "Differences and inconsistencies..." with the right FY2025 heading, "Differences in the supervision and regulation...". It did not pick "Competition...". On best match alone, heading overlap agreed with the text overlap for 39 of 42 headings.

The real reason it fails: no cut-off score can separate new risks from reworded ones.
- Some true pairs score very low. "businesses are highly regulated, and the laws..." against "...significantly affected by applicable law" scores 0.17. "Resolving regulatory investigations..." against "Resolving an investigation by a governmental authority..." scores 0.21.
- A wrong best match scores higher: "Unfavorable changes in immigration or travel policies" against "Unfavorable market... wholesale businesses" scores 0.31.
- Risks were merged. The immigration risk moved into "Various factors could impact JPMorganChase's workforce", where FY2025 says "restrictive immigration or travel policies...". "Attract and retain qualified employees" best-matched the liquidity heading at 0.08. Heading overlap would report these as removed plus added. That is wrong.
- Some FY2025 headings really are new: "interconnectedness with clients..." and "advanced technologies such as AI". Under heading overlap they would look the same as the reworded ones.

**Disagreements with the sheet**
1. All 16 pairs are the same risk ("pairs OK"). But Apple pair 3 hides a large new part, the compute capacity and storage risk. Apple pairs 1, 2, 4, 9 and 10 also add new AI material. A label like "reworded" understates these changes.
2. Boeing Spirit "removed" is right for the heading. But the Spirit integration risk still exists in FY2025, inside the mergers risk and in pair 16. The page should not suggest the Spirit risk is gone.
3. Boeing pair 11 is an italic, not bold, lead-in sentence inside the larger "Commercial Airplanes" risk. So the sheet mixes two heading levels without saying so. Also, the main FY2024 heading is split across a page break into two bold paragraphs. I could not see from the sheet whether the script handles that split.
4. JPMorganChase: the decision is right. But the example in the reason did not come out of a plain heading overlap. Better reasons: (a) true pairs score as low as 0.17 while a wrong match scores 0.31, and (b) merged risks such as immigration into workforce.
5. I did not check the sheet's SEC links, because no network call was allowed.

---

Notes added by the building agent:
- Point 4: the sheet's example comes from this project's one-to-one matching (`src/procrisk/riskheadings.py`), which does pair those two headings [tested]. The checker used a plain best match, so the two methods fail on different headings (research R2).
- Point 3: the script joins a heading split over two blocks when only page furniture lies between them (research R2, PR #92 review, finding 1).
