"""The fifth release, 1ff9c0e: security review 3 fixes and the plain level labels (1 Dec 2026, D58).

The owner read the whole image diff from 12ae616 (two files), found the image in ECR, set the image
tag and started the server. Claude checked the live site from the laptop. The owner then stopped it.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def d58():
    text = read("docs/DECISIONS.md")
    start = text.index("## D58.")
    nxt = text.find("\n## D", start + 1)
    return text[start:nxt if nxt != -1 else len(text)]


def test_the_release_is_recorded():
    text = d58()
    for part in ("1ff9c0ee14a6bf25a394e7aa00aaf2d6d9aca19d", "12ae616", "src/procrisk/api.py",
                 "src/procrisk/static/ask.html", "It matches, read the whole diff",
                 "[the owner's words in chat]", "started_at", "13:51:35", "11,336"):
        assert part in text, part


def test_the_live_checks_are_recorded():
    text = d58()
    for part in ("connect-src 'none'", "require-trusted-types-for 'script'", "trusted-types 'none'",
                 "404", "00:56:49", "[tested"):
        assert part in text, part
    # The owner was offered a phone check. Nothing says it was done, so the record must not claim it.
    assert "not reported" in text
    assert "on the owner's phone" not in text and "on the phone" not in text
    # PR #112 review, finding 5: pin the labels and every slash path checked.
    for part in ("fixed rules pick a search path", "/companies/", "/question/", "/profiles.json/"):
        assert part in text, part


# ---- PR #112 review fixes ----

def test_review_1_five_jobs_in_all():
    text = d58()
    assert "the other five jobs" not in text and "the other four jobs" in text


def test_review_2_and_3_only_what_was_read():
    text = d58()
    assert "worked at the first try" not in text and "about 00:49" not in text
    assert "not checked" in text and "NRestarts" in text
    assert "00:51:35 in Sydney, UTC+11" in text


def test_review_4_the_owner_is_quoted_exactly():
    text = d58()
    for words in ('"It matches, read the whole diff"', '"I see the image tag in ECR"',
                  '"Saved the new image tag"', '"It\'s running now"', '"It\'s stopped now"'):
        assert words in text, words


def test_status_and_the_review_point_to_the_release():
    row = next(l for l in read("docs/STATUS.md").splitlines() if l.startswith("| M4: release"))
    assert "image 1ff9c0e" in row and "D58" in row
    review = read("docs/security/review-3.md")
    assert "Released on 1 Dec 2026 (D58)" in review
    assert "A trailing slash answers 404" not in review and "three of the four page paths" in review


def test_the_three_mistakes_are_logged():
    assert read("docs/BUILD_LOG_ROWS.md").count("PR #112") >= 2
