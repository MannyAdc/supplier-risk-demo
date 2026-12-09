scripts/compare_m6_runs.py --level4 eval\runs\20261203_0629_level4_deepseek.v3.2_m6.jsonl --level3 eval\runs\20261203_0642_level3_deepseek.v3.2_ai_m6.jsonl --level2 eval\runs\20261203_0652_level2_deepseek.v3.2_m6.jsonl

All 48 questions:
  Correct answers (95% Wilson interval), per kind:
    Level 4: 29 of 48 (0.46 to 0.73); level2 7 of 12 (0.32 to 0.81), many 7 of 12 (0.32 to 0.81), many_two_years 3 of 12 (0.09 to 0.53), two_years 12 of 12 (0.76 to 1.00)
    Level 3 (AI router, M5): 26 of 48 (0.40 to 0.67); level2 7 of 12 (0.32 to 0.81), many 9 of 12 (0.47 to 0.91), many_two_years 1 of 12 (0.01 to 0.35), two_years 9 of 12 (0.47 to 0.91)
    Level 2: 13 of 48 (0.17 to 0.41); level2 8 of 12 (0.39 to 0.86), many 0 of 12 (0.00 to 0.24), many_two_years 0 of 12 (0.00 to 0.24), two_years 5 of 12 (0.19 to 0.68)
  SC-001 (36 questions of many, two_years and level2): Level 4 26, Level 3 25; right only with Level 4 4, only with Level 3 3, exact McNemar p = 1: failed
  SC-002 (12 many_two_years questions): Level 4 3, Level 3 1, Level 2 0; right only with Level 4 2, only with Level 3 0, exact McNemar p = 0.5 (shown, does not decide): passed
  Paired comparisons on all these questions (right only in the first, only in the second, exact McNemar p):
    Level 4 against Level 3 (AI router, M5): 6 and 3, p = 0.508
    Level 4 against Level 2: 17 and 1, p = 0.000145
    Level 3 (AI router, M5) against Level 2: 14 and 1, p = 0.000977
  Level 4 and Level 3 differ on 9 questions: route changed 2 ['M6-B-07', 'M6-B-08'], same route 7 ['M6-M-05', 'M6-M-08', 'M6-M-09', 'M6-M-10', 'M6-T-03', 'M6-T-05', 'M6-T-06']
Without M6-L-12 (47 questions):
  Correct answers (95% Wilson interval), per kind:
    Level 4: 28 of 47 (0.45 to 0.72); level2 6 of 11 (0.28 to 0.79), many 7 of 12 (0.32 to 0.81), many_two_years 3 of 12 (0.09 to 0.53), two_years 12 of 12 (0.76 to 1.00)
    Level 3 (AI router, M5): 25 of 47 (0.39 to 0.67); level2 6 of 11 (0.28 to 0.79), many 9 of 12 (0.47 to 0.91), many_two_years 1 of 12 (0.01 to 0.35), two_years 9 of 12 (0.47 to 0.91)
    Level 2: 12 of 47 (0.15 to 0.40); level2 7 of 11 (0.35 to 0.85), many 0 of 12 (0.00 to 0.24), many_two_years 0 of 12 (0.00 to 0.24), two_years 5 of 12 (0.19 to 0.68)
  SC-001 (35 questions of many, two_years and level2): Level 4 25, Level 3 24; right only with Level 4 4, only with Level 3 3, exact McNemar p = 1: failed
  SC-002 (12 many_two_years questions): Level 4 3, Level 3 1, Level 2 0; right only with Level 4 2, only with Level 3 0, exact McNemar p = 0.5 (shown, does not decide): passed
  Paired comparisons on all these questions (right only in the first, only in the second, exact McNemar p):
    Level 4 against Level 3 (AI router, M5): 6 and 3, p = 0.508
    Level 4 against Level 2: 17 and 1, p = 0.000145
    Level 3 (AI router, M5) against Level 2: 14 and 1, p = 0.000977
  Level 4 and Level 3 differ on 9 questions: route changed 2 ['M6-B-07', 'M6-B-08'], same route 7 ['M6-M-05', 'M6-M-08', 'M6-M-09', 'M6-M-10', 'M6-T-03', 'M6-T-05', 'M6-T-06']
Overall, SC-001: failed
Overall, SC-002: passed
SC-004: the most one question cost, USD: Level 4 0.0990, Level 3 (AI router, M5) 0.0640, Level 2 0.0047 (cap 0.25): passed
  Level 2 has no cost per record, so it is priced from its tokens (config/prices.json).
Median cost per question, USD: Level 4 0.0128, Level 3 (AI router, M5) 0.0079, Level 2 0.0028
Median seconds per question: Level 4 7.4, Level 3 (AI router, M5) 7.4, Level 2 3.9
Per question (qid, kind, Level 4, Level 3, Level 2; then the Level 4 and Level 3 paths):
  M6-M-01 many: wrong, wrong, wrong; many, many
  M6-M-02 many: right, right, wrong; many, many
  M6-M-03 many: wrong, wrong, wrong; many, many
  M6-M-04 many: right, right, wrong; many, many
  M6-M-05 many: wrong, right, wrong; many, many
  M6-M-06 many: right, right, wrong; many, many
  M6-M-07 many: right, right, wrong; many, many
  M6-M-08 many: right, wrong, wrong; many, many
  M6-M-09 many: wrong, right, wrong; many, many
  M6-M-10 many: wrong, right, wrong; many, many
  M6-M-11 many: right, right, wrong; many, many
  M6-M-12 many: right, right, wrong; many, many
  M6-T-01 two_years: right, right, right; two_years, two_years
  M6-T-02 two_years: right, right, wrong; two_years, two_years
  M6-T-03 two_years: right, wrong, wrong; two_years, two_years
  M6-T-04 two_years: right, right, wrong; two_years, two_years
  M6-T-05 two_years: right, wrong, wrong; two_years, two_years
  M6-T-06 two_years: right, wrong, wrong; two_years, two_years
  M6-T-07 two_years: right, right, right; two_years, two_years
  M6-T-08 two_years: right, right, right; two_years, two_years
  M6-T-09 two_years: right, right, right; two_years, two_years
  M6-T-10 two_years: right, right, wrong; two_years, two_years
  M6-T-11 two_years: right, right, right; two_years, two_years
  M6-T-12 two_years: right, right, wrong; two_years, two_years
  M6-B-01 many_two_years: wrong, wrong, wrong; many_two_years, many
  M6-B-02 many_two_years: wrong, wrong, wrong; many_two_years, many
  M6-B-03 many_two_years: wrong, wrong, wrong; many_two_years, level2
  M6-B-04 many_two_years: wrong, wrong, wrong; many_two_years, many
  M6-B-05 many_two_years: wrong, wrong, wrong; many_two_years, many
  M6-B-06 many_two_years: wrong, wrong, wrong; many_two_years, level2
  M6-B-07 many_two_years: right, wrong, wrong; many_two_years, many
  M6-B-08 many_two_years: right, wrong, wrong; many_two_years, level2
  M6-B-09 many_two_years: wrong, wrong, wrong; many_two_years, many
  M6-B-10 many_two_years: wrong, wrong, wrong; many_two_years, level2
  M6-B-11 many_two_years: wrong, wrong, wrong; many_two_years, many
  M6-B-12 many_two_years: right, right, wrong; many_two_years, many
  M6-L-01 level2: right, right, right; level2, level2
  M6-L-02 level2: right, right, right; level2, level2
  M6-L-03 level2: right, right, right; level2, level2
  M6-L-04 level2: wrong, wrong, wrong; level2, level2
  M6-L-05 level2: right, right, right; level2, level2
  M6-L-06 level2: wrong, wrong, wrong; level2, level2
  M6-L-07 level2: wrong, wrong, wrong; level2, level2
  M6-L-08 level2: wrong, wrong, wrong; level2, level2
  M6-L-09 level2: right, right, right; level2, level2
  M6-L-10 level2: wrong, wrong, right; level2, level2
  M6-L-11 level2: right, right, right; level2, level2
  M6-L-12 level2: right, right, right; level2, level2
