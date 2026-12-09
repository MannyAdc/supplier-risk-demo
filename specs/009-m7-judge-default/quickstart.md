# Quickstart: check the M7 judge default

Free checks. No model call and no AWS. Only step 3 reads the database.

1. The setting and the defaults:

```powershell
.venv\Scripts\python.exe -m pytest -q tests\test_judge_note_m7.py tests\test_quote_check_m7.py
```

Expected: all pass. The tests show "m7" for a missing, empty or blank setting and for Level 4 built without a judge, "m6" still accepted, "m8" refused, and M8's level tool naming "m6".

2. The freeze records:

```powershell
.venv\Scripts\python.exe -m pytest -q tests\test_m6_freeze.py tests\test_m7_measure_freeze.py tests\test_level3_freeze.py
```

Expected: all pass, with one new step per edited frozen file.

3. A free dry run of Level 4 with no setting prints the judge first. It makes no model call, but it reads the database, so start it first (`docker compose up -d db`):

```powershell
.venv\Scripts\python.exe scripts\run_level4.py --dry-run
```

Expected: "Level 4 judge: m7". With `LEVEL4_JUDGE=m6` set, it prints "Level 4 judge: m6".

4. The whole suite:

```powershell
.venv\Scripts\python.exe -m pytest -q
```

The live demo changes only after the owner's next release (OWNER_STEPS.md).
