# Quickstart: check the quote labels

1. Run the new test: `.venv\Scripts\python.exe -m pytest -q tests/test_quote_labels.py`. It passes when every quote result the server code can return has a label on the question page.
2. Run the full suite: `.venv\Scripts\python.exe -m pytest -q`. The database is not needed for these tests.
3. After the owner's next release, a Level 4 answer whose quote a page header split shows "Quote check: found with a page header in the middle of the quote, a weaker match", in the found style. This happens only when such a quote occurs, so it cannot be forced with a chosen question.
