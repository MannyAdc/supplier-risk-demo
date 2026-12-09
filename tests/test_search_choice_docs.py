"""The README compares the three searches on several criteria (the owner, 4 Dec 2026: not only the score, also the cost,
the architecture and the lead time). Its figures must be the saved ones."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FINAL = ROOT / "eval" / "results" / "m8_final_2026-12-04"
README = (ROOT / "README.md").read_text(encoding="utf-8")


def part():
    start = README.index("**How the search was chosen.**")
    return README[start:README.index("\n\n**Why there is no re-ranking.**", start)]


def read(name):
    return (FINAL / name).read_text(encoding="utf-8")


def row(label, *cells):
    return "| " + " | ".join([label, *cells]) + " |"


def test_the_quality_rows_match_the_final_test():
    found = re.search(r"^C: text found today (\d+), today24 (\d+), new24 (\d+) of 40", read("text_found.txt"), re.M).groups()
    right = re.search(r"^C: answers right today (\d+), today24 (\d+), new24 (\d+) of 27", read("answers.txt"), re.M).groups()
    assert row("Needed text found, of 40 hidden questions", *found) in part()
    assert row("Facts and numbers answered right, of 27", *right) in part()
    explained = re.search(r"^C: explanations right today (\d+), today24 (\d+), new24 (\d+) of 11", read("answers.txt"), re.M).groups()
    assert row("Explanations answered right, of 11", *explained) in part()


def test_the_cost_and_time_rows_match_the_measurements():
    cost = [re.search(rf"^{v}: .* average USD ([\d.]+)", read("cost_per_answer.txt"), re.M).group(1) for v in ("today", "today24", "new24")]
    assert row("Cost of one answer", *[f"USD {c}" for c in cost]) in part()
    ms = int(re.search(r"one company: median (\d+) ms", read("search_time.txt")).group(1))
    assert ms < 100 and "0.02 seconds" in part()
    fit = (ROOT / "eval" / "results" / "m8_final_rules_2026-12-04" / "server_fit.txt").read_text(encoding="utf-8")
    parts = [float(x) for x in re.findall(r"^one company, .*: median (\d+) ms", fit, re.M)]
    assert len(parts) == 2 and 0.4 < sum(parts) / 1000 < 0.6 and "about 0.5 seconds" in part()


def test_the_size_row_matches_the_saved_numbers():
    now = int(re.search(r"(\d+) MB in Postgres", read("search_time.txt")).group(1))
    fit = (ROOT / "eval" / "results" / "m8_final_rules_2026-12-04" / "server_fit.txt").read_text(encoding="utf-8")
    new = int(re.search(r"table \('(\d+) MB'", fit).group(1))
    assert row("Size of the database", *[f"about {10 * round(n / 10)} MB" for n in (now, now, new)]) in part()


NAMES = ("Standard search, 8 passages (until 5 Dec 2026)", "Standard search, more passages (live now)", "Multi-size search, more passages")


def test_the_names_say_what_each_search_does():
    """The owner, 4 Dec 2026: names such as "today's search with more text" tell a reader nothing."""
    assert "| | " + " | ".join(NAMES) + " |" in part()
    evaluation = (ROOT / "docs" / "EVALUATION.md").read_text(encoding="utf-8")
    how = (ROOT / "docs" / "HOW_IT_WORKS.md").read_text(encoding="utf-8")
    for text in (README, evaluation, how):
        found = re.findall(r"today's (?:live )?search|\bnew search\b|new version of the search", text, re.I)
        assert found == [], found


def test_the_choice_gives_more_than_the_score():
    """The rules of the test ask for "no clear difference" (confirm.md, rule 3), and the test could not judge the third search."""
    text = part()
    for word in ("no clear difference", "exactly one company", "about half more", "early version", "only one was left to find", "79", "72"):
        assert word in text, word


def test_a_larger_test_is_named_with_its_size():
    needed = re.findall(r": (\d+) questions for an 80% chance", read("questions_needed.txt"))
    assert needed == ["98", "315"]
    ideas = (ROOT / "docs" / "FUTURE_IDEAS.md").read_text(encoding="utf-8")
    assert "docs/FUTURE_IDEAS.md#a-larger-test-of-the-search" in part() and "## A larger test of the search" in ideas
    for text in (part(), ideas):
        assert "about 100" in text and "about 300" in text


def test_the_script_that_counts_the_questions_is_right():
    import importlib.util
    spec = importlib.util.spec_from_file_location("questions_needed", FINAL / "questions_needed.py")
    q = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(q)
    assert q.WINS == 6 and 2 * 0.5 ** 6 < 0.05 < 2 * 0.5 ** 5
    assert q.needed(1.0) == 6 and q.chance(6, 0.5) == 0.5 ** 6
    assert q.chance(q.needed(0.08), 0.08) >= 0.8 > q.chance(q.needed(0.08) - 1, 0.08)


def test_no_internal_codes_in_this_part():
    text = part()
    assert re.findall(r"\b(?:M\d+|Milestone \d+|D\d{2,3}|SC-\d+)\b", text) == []
