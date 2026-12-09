"""Phrases that mark a passage in a filing (M8). Each is one sentence or one table row, so a phrase does not
depend on how the filing is cut into chunks (PR #169 review, findings 2 and 3).

`quotecheck.check_quote` cannot do this job: it drops the table bars, so short rows are refused. Here the
bars count, spacing does not, and a phrase never matches inside a longer word or number.
"""
import re

MIN_SENTENCE, MAX_PHRASE, MIN_ROW = 25, 300, 10
# The end of a sentence inside a phrase: a small letter, a digit or a closing sign, then a full stop, then a
# capital. "U.S. Government" is not one.
_INSIDE_END = re.compile(r"(?<=[a-z0-9%)\]\"'’”][.!?])\s+(?=[A-Z(\"'“])")


def _one_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def problem(phrase) -> str | None:
    """Why a phrase cannot mark a passage, or None."""
    if not isinstance(phrase, str) or not phrase.strip():
        return "the phrase is not text"
    if "\n" in phrase.strip():
        return "the phrase covers more than one line"
    p = _one_line(phrase)
    if len(p) > MAX_PHRASE:
        return f"the phrase is too long (over {MAX_PHRASE} characters)"
    if "|" in p:
        if len(p) < MIN_ROW or not re.search(r"[A-Za-z]", p) or not re.search(r"\d", p):
            return "a table row needs a label and a figure"
        return None
    if len(p) < MIN_SENTENCE:
        return f"the phrase is too short (under {MIN_SENTENCE} characters)"
    if _INSIDE_END.search(p):
        return "the phrase covers more than one sentence"
    return None


def _pattern(phrase: str) -> re.Pattern:
    p = re.escape(_one_line(phrase))
    return re.compile((r"(?<!\w)" if p[:1].isalnum() else "") + p + (r"(?!\w)" if p[-1:].isalnum() else ""))


def count(text: str, phrase: str) -> int:
    """How many times the phrase is in the text, line by line."""
    pat = _pattern(phrase)
    return sum(len(pat.findall(_one_line(line))) for line in text.split("\n") if line.strip())


def found(text: str, phrase: str) -> bool:
    """Is the phrase in this text, for example in a chunk?"""
    return count(text, phrase) > 0
