"""The release of 12ae616 and the SC-005 check on the server (30 Nov 2026, M4, D56).

The owner read the spending log before and after 125 page loads from the laptop and a few on the
phone: 40 calls and 64,918 millionths of a dollar both times. So opening the pages adds nothing to
the spending total, and M4 SC-005 is met.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def d56():
    text = read("docs/DECISIONS.md")
    start = text.index("## D56.")
    nxt = text.find("\n## D", start + 1)
    return text[start:nxt if nxt != -1 else len(text)]


def test_the_release_and_the_spending_log_check_are_recorded():
    text = d56()
    for part in ("12ae6160b29d136c95b9b7021c3b6b23ed9a9b3b", "40|64918", "125", "SC-005 is met",
                 "[tested by the owner, output pasted in chat]", "spend_log"):
        assert part in text, part


def test_the_record_tags_each_claim():
    # PR #104 review: the before and after readings, the inference about the 40 calls, the source
    # of the line content, the M4 name and the "no question" source.
    text = d56()
    assert text.count("`40|64918`") == 2
    assert "M4 SC-005" in text and "[tested: `git diff --stat`]" not in text and "`git diff 657cc8f 12ae616" in text
    calls = text[text.index("The 40 calls"):]
    assert "[inference" in calls.split("\n", 1)[0]
    assert "No question was asked [tested by the owner: the unchanged `spend_log`]" in text


def test_only_sc001_is_left_for_m4():
    # The README names no codes (first-time-reader review). STATUS keeps them.
    assert "SC-005 is met (D56)" in read("docs/STATUS.md")
    assert "one test of the demo's first page with a new reader" in read("README.md")
    for path in ("README.md", "docs/STATUS.md"):
        assert "(SC-001, SC-005)" not in read(path) and "SC-001 and SC-005" not in read(path), path


def test_the_wrong_line_count_is_logged():
    build_log = read("docs/BUILD_LOG_ROWS.md")
    assert any(l.startswith("| 30 Nov") and "exactly 8" in l and "OWNER_STEPS.md" in l
               and "the files that go into the image" in l for l in build_log.splitlines())
