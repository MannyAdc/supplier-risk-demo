# Quickstart: check the API's guards

1. `.venv\Scripts\python.exe -m pytest -q tests/test_api_guards.py`. It passes when the Level 2 path of Levels 3 and 4 checks at most 10 quotes with one cleaned copy per filing, when `/search` answers a failure with JSON 502, and when a worst-case overrun at Levels 3 and 4 gets the contract's message. It uses fakes, with no database and no model.
2. `.venv\Scripts\python.exe -m pytest -q`: the full suite, with the freeze tests.
