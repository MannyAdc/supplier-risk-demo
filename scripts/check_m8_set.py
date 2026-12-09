"""The check of the new M8 questions (M8 step 1, specs/007-search-tuning/writer-format.md). No model call.

Usage (the separate writer session before the seal, then the owner; the building session runs only the
tuning file):
    python scripts/check_m8_set.py hidden eval\\sealed_m8\\questions_m8.jsonl
    python scripts/check_m8_set.py tune eval\\questions_m8_tune.jsonl

It prints only counts, rule names, question IDs and pass or fail, never a question, a key or a phrase. It
passes when:
- the IDs, the number of questions of each kind and the companies of each group are exactly right, every
  company of a group is used about equally, and no question is repeated
- a question names its company, and the fiscal year of its filing or the latest report (then the newest)
- each passage is in a filing of the question's company, one of them at least in the filing of its own year.
  A phrase is one sentence or one table row (procrisk.passages), really in that filing, at most 3 times
- an explanation has 2 to 4 facts, each with its own passages
- an accepted wording of a fact has at least 3 characters and is not in the question
- a number key follows the unit rule as the scorer reads it (D91), and the scorer marks its own key right
Exit code 0 on pass, 1 on fail. It reads the filing texts from data/processed/ (git-ignored).
"""
import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import passages  # noqa: E402


def _json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


_COMPANIES = _json("config/companies.json")
_NEW = _json("config/m8_new_companies.json")["companies"]
CONFIRM = ["AMD", "CAT", "COST", "GOOGL", "INTC", "XOM"]      # the seeded draw (plan.md)
NEW = [c["ticker"] for c in _NEW]
TUNE = [t for t in _COMPANIES["tickers"] if t not in CONFIRM]
NAMES = {**_COMPANIES["aliases"], **{c["ticker"]: c.get("aliases") or [c["company"]] for c in _NEW}}
# mode -> [(ID letter, questions per kind, companies)]
GROUPS = {"hidden": [("C", {"terms": 14, "number": 13, "explain": 13}, CONFIRM),
                     ("N", {"terms": 4, "number": 4, "explain": 4}, NEW)],
          "tune": [("T", {"terms": 7, "number": 6, "explain": 7}, TUNE)]}
FILES = (ROOT / "data" / "processed" / "filings.jsonl", ROOT / "data" / "processed" / "m8_new" / "filings.jsonl")
FIELDS = ("id", "question", "ticker", "fiscal_year", "answer_kind", "answer", "alternatives", "needs", "key_check")
MIN_WORDING, MAX_REPEATS = 3, 3
UNIT_WORD = re.compile(r"\b(thousand|million|billion|trillion)s?\b", re.I)
YEAR = re.compile(r"\b(20\d\d)\b")
LATEST = re.compile(r"\b(latest|newest|most recent|last report|last annual report|current report)\b", re.I)


def _scorer():
    spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _text(x) -> bool:
    return isinstance(x, str) and bool(x.strip())


def load_texts() -> dict:
    """accession -> its company, fiscal year and text, from the main filings and the new companies' ones."""
    out = {}
    for path in FILES:
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                out[r["accession"]] = {"ticker": r["ticker"], "fiscal_year": r["fiscal_year"], "text": r["text"]}
    return out


def _question_text(r, newest) -> list[str]:
    q, bad = r["question"], []
    names = NAMES.get(r["ticker"], []) + [str(r["ticker"])]
    if not any(re.search(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])", q, re.I) for n in names):
        bad.append("the question does not name its company")
    years = {int(y) for y in YEAR.findall(q)}
    if years:
        if r["fiscal_year"] not in years or any(not 0 <= r["fiscal_year"] - y <= 2 for y in years):
            bad.append("the question names another year")
    elif not LATEST.search(q) or r["fiscal_year"] != newest.get(r["ticker"]):
        bad.append("no year named, and the key is not the latest report")
    return bad


def _passages(r, texts) -> list[str]:
    bad = []
    if not isinstance(r["needs"], list) or not r["needs"]:
        return ["no passage"]
    for places in r["needs"]:
        own = False
        if not isinstance(places, list) or not places:
            bad.append("a fact without a passage")
            continue
        for p in places:
            info = texts.get(p.get("accession")) if isinstance(p, dict) else None
            if not info or info["ticker"] != r["ticker"]:
                bad.append("a passage from another company")
                continue
            phrase = p.get("phrase")
            why = passages.problem(phrase)
            n = 0 if why else passages.count(info["text"], phrase)
            if why:
                bad.append("a phrase that is not one sentence or one table row")
            elif n == 0:
                bad.append("a phrase that is not in the filing")
            elif n > MAX_REPEATS:
                bad.append("a phrase that repeats in the filing")
            own = own or info["fiscal_year"] == r["fiscal_year"]
        if not own:
            bad.append("no passage in the question's own filing")
    return bad


def _answer(r, sa) -> list[str]:
    kind, answer, alts, bad = r["answer_kind"], r["answer"], r["alternatives"], []
    if kind != "number" and alts:
        bad.append("alternatives are only for a number")
    if kind == "explain":
        if not (isinstance(answer, list) and 2 <= len(answer) <= 4 and all(_text(a) for a in answer)):
            bad.append("an explanation needs 2 to 4 facts")
        if not isinstance(answer, list) or not isinstance(r["needs"], list) or len(r["needs"]) != len(answer):
            bad.append("each fact needs its own passages")
        return bad
    if isinstance(r["needs"], list) and len(r["needs"]) != 1:
        bad.append("a fact or number needs exactly one set of passages")
    if kind == "terms":
        if not (isinstance(answer, list) and answer and all(_text(a) and len(a.strip()) >= MIN_WORDING for a in answer)):
            return bad + ["an accepted wording is missing or too short"]
        if any(a.lower() in r["question"].lower() for a in answer):
            bad.append("an accepted wording is in the question")
        reply = {"answer": answer[0]}
    else:
        keys = [answer] + list(alts or [])
        if not all(_number(k) for k in keys):
            return bad + ["a number key that is not a number"]
        scale = sa.unit_scale(r["question"])
        if scale != 1.0 and any(abs(k) >= sa.FULL_UNITS_FLOOR for k in keys):
            return bad + ["a full-unit key under a unit question"]
        if scale == 1.0 and UNIT_WORD.search(r["question"]):
            return bad + ["a unit word the scorer does not read"]
        reply = {"answer": "x", "value": answer * scale}
    reply = {"value": None, "companies": [], "refused": False, "format_error": False, **reply}
    try:
        if not sa.correct({**r, "qid": r["id"], "options": [], "tolerance_abs": None}, reply, {}):
            bad.append("the scorer marks its own key wrong")
    except Exception:                                         # its name only, never the error text
        bad.append("the scorer refuses the key")
    return bad


def check(lines, mode: str, texts: dict) -> tuple[list[str], bool]:
    """(printed lines, passed). No printed line holds text from the file except question IDs."""
    sa = _scorer()
    newest = {}
    for info in texts.values():
        newest[info["ticker"]] = max(newest.get(info["ticker"], 0), info["fiscal_year"])
    rows, general, broken = [], Counter(), defaultdict(list)
    for line in lines:
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except ValueError:
            r = None
        if (isinstance(r, dict) and all(f in r for f in FIELDS) and _text(r["question"]) and r["ticker"] in NAMES
                and isinstance(r["fiscal_year"], int)):
            rows.append(r)
        else:
            general["a line without every field"] += 1
    wanted = {f"M8-{p}-{n:02d}" for p, kinds, _ in GROUPS[mode] for n in range(1, sum(kinds.values()) + 1)}
    if sorted(str(r["id"]) for r in rows) != sorted(wanted):
        general["the IDs are not exactly right"] += 1
    if len({r["question"].strip().lower() for r in rows}) != len(rows):
        general["a repeated question"] += 1
    counts = []
    for p, kinds, tickers in GROUPS[mode]:
        group = [r for r in rows if str(r["id"]).startswith(f"M8-{p}-")]
        have = Counter(r["answer_kind"] for r in group)
        counts.append(f"{p}: " + ", ".join(f"{k} {have[k]}" for k in kinds))
        if any(have[k] != n for k, n in kinds.items()) or set(have) - set(kinds):
            general["the kinds of a group are not exactly right"] += 1
        per = Counter(r["ticker"] for r in group)
        if set(per) != set(tickers) or max(per.values()) - min(per.values()) > 1:
            general["the companies of a group are not used equally"] += 1
    for r in rows:
        known = str(r["id"]) if str(r["id"]) in wanted else "?"
        for rule in _question_text(r, newest) + _passages(r, texts) + _answer(r, sa):
            broken[rule].append(known)
    out = [f"questions: {len(rows)}", "kinds: " + "; ".join(counts),
           "general rules broken: " + (", ".join(f"{k}: {v}" for k, v in sorted(general.items())) or "none")]
    out += [f"{rule}: {len(ids)} ({', '.join(sorted(set(ids)))})" for rule, ids in sorted(broken.items())]
    passed = not general and not broken and len(rows) == len(wanted)
    return out + [f"check: {'pass' if passed else 'fail'}"], passed


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2 or argv[0] not in GROUPS:
        print("Give the mode (hidden or tune) and the path of the file.", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as f:
            lines, passed = check(f.read().splitlines(), argv[0], load_texts())
    except Exception as e:                                    # its name only, never text from the file
        print(f"check: fail ({type(e).__name__})")
        return 1
    print("\n".join(lines))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
