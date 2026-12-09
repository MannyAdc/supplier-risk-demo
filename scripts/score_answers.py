"""Score a run log from run_answers.py against the question keys.

Usage: python scripts/score_answers.py eval/runs/<log>.jsonl [--test-set | --m5-set | --m6-set]

--test-set scores against the test set's keys, loaded through the seal check (D29).
--m5-set scores against the M5 set's keys, loaded the same way (D65).
--m6-set scores against the M6 set's keys, loaded the same way (M6 task T8). It needs --grades.

Correctness by answer kind:
  number  value within 0.5 percent of the key
  text    the key, or a common short name of it, appears in the answer
          (auditors: "PwC", "EY", "Ernst and Young", with or without "LLP")
  change  signed value within 0.5 percent of the change in the key
  set     the companies list, mapped to tickers, equals the key
  choice  the option the answer gives equals the key: both, only fiscal X or neither, or yes or
          no (M5). With --grades, the hybrid grader's reading decides (D66): an answer that is
          exactly one option is taken as it is, and free text was read by one grader call
          (scripts/grade_choices.py). --m5-set needs --grades.
  terms   an accepted term appears and is not directly negated
Quote check: share of quotes found in the filing, and found inside the cited
excerpt. A found quote proves it exists in the filing, not that it supports the answer.
Mention questions (type D and two-year): whether each named filing has a passing quote,
and, stricter, whether that quote also contains the asked term (D44). On the M6 many-companies
two-year path, which filings need a quote follows the relation (specs/005-level3-search
measurement-rules.md). An M6 key with no pattern has no term check.
"""
import argparse
import functools
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import choice_grader, evaluate, htmltext, testset  # noqa: E402
from procrisk.choice_grader import INVALID  # noqa: E402

FIRM_NAMES = {
    "PricewaterhouseCoopers LLP": ["pricewaterhousecoopers", "pwc"],
    "Ernst & Young LLP": ["ernst & young", "ernst and young", "ey"],
    "Deloitte & Touche LLP": ["deloitte"],
    "KPMG LLP": ["kpmg"],
}


def _aliases() -> dict:
    return json.loads((ROOT / "config" / "companies.json").read_text())["aliases"]


# The unit rule (M7 task 1, D90). answer.SYSTEM asks for every amount in full units. A question that
# says "millions of dollars" or "billions of dollars" (or "in millions" or "in billions") has its key in
# that unit, so the key is converted to full units before the comparison. No question of the M2, M5
# or draft sets says so (tests/test_unit_rule.py), so their scores do not change. The "US dollars" and
# "USD" forms count too. The rule reads the whole question, not only the amount asked.
UNIT_RULE = re.compile(r"\b(millions|billions) of (?:U\.?S\.? )?dollars\b|\bin (millions|billions)\b"
                       r"|\bUSD (millions|billions)\b", re.I)
FULL_UNITS_FLOOR = 1e7   # a key this large under a unit question is already in full units


def unit_scale(question: str) -> float:
    """1e6 or 1e9 when the question names millions or billions as above, else 1."""
    m = UNIT_RULE.search(question or "")
    if not m:
        return 1.0
    return 1e6 if next(g for g in m.groups() if g).lower() == "millions" else 1e9


def _scaled(q: dict, keys: list) -> list[float]:
    """The keys in full units. A key that already looks like full units under a unit question would
    be scaled twice and score every right reply wrong, so it stops the scorer (PR #161 review)."""
    scale = unit_scale(q.get("question", ""))
    if scale != 1.0 and any(abs(float(k)) >= FULL_UNITS_FLOOR for k in keys):
        raise ValueError(f"{q.get('qid')}: the question names its unit, but its key is already in full "
                         f"units ({keys}). Write the key in the question's unit.")
    return [float(k) * scale for k in keys]


def to_tickers(items, aliases: dict) -> set:
    """Map a model's companies list (tickers or names, any case) to tickers."""
    out = set()
    for it in items or []:
        if not isinstance(it, str):
            continue
        s = it.strip()
        if s.upper() in aliases:
            out.add(s.upper())
            continue
        if s.upper() == "GOOG":
            out.add("GOOGL")
            continue
        for ticker, names in aliases.items():
            if any(re.search(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])", s, re.I) for n in names):
                out.add(ticker)
                break
    return out


def text_correct(key: str, answer: str) -> bool:
    answer = str(answer or "").lower()
    names = FIRM_NAMES.get(key, [key.lower()])
    return any(re.search(r"(?<![a-z])" + re.escape(n) + r"(?![a-z])", answer) for n in names)


def choice_of(answer, options: list) -> str | None:
    """Which option a free-text answer picks, or None if it is unclear.

    Accepts common phrasings: "Only the fiscal 2025 10-K", "only in FY2025",
    "Both.", "neither". An answer that names two choices ("only fiscal 2025,
    not both") is unclear and scores wrong.
    """
    s = str(answer or "").lower()
    if set(options) == {"yes", "no"}:
        # M5 (D66): a yes or no question is read here only when the answer is exactly "yes" or
        # "no". Free text goes to the grader (scripts/grade_choices.py), not to word rules.
        return choice_grader.exact_option(answer, options)
    years = sorted({o.split()[-1] for o in options if o.startswith("only fiscal ")})
    said_years = [y for y in years if re.search(r"(?<!\d)" + y + r"(?!\d)", s)]
    picks = set()
    if re.search(r"\bboth\b", s):
        picks.add("both")
    if re.search(r"\bneither\b|\bnone\b", s):
        picks.add("neither")
    if re.search(r"\bonly\b", s) and len(said_years) == 1:
        picks.add(f"only fiscal {said_years[0]}")
    return picks.pop() if len(picks) == 1 else None


_NEGATION = re.compile(r"\b(?:not|no|never|cannot|won't|wouldn't|isn't|doesn't)\s+(?:\w+\s+)?$")


def terms_found(answer, terms: list) -> bool:
    """True if an accepted term appears and is not directly negated.

    A term may continue as a longer word ("paus" matches "paused", "pausing"),
    and "60 %" counts as "60%".
    """
    s = re.sub(r"(\d)\s+%", r"\1%", str(answer or "").lower())
    for t in terms:
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(t.lower()) + (r"\w*" if t[-1:].isalpha() else ""), s):
            if not _NEGATION.search(s[:m.start()]):
                return True
    return False


def correct(q: dict, reply: dict, aliases: dict | None = None, grade: str | None = None) -> bool:
    """Is the reply right? `grade` is the hybrid grader's reading of a choice answer (D66). When it
    is given, it decides a choice question. Without it, choice_of reads the answer."""
    if reply.get("format_error") or reply.get("refused"):
        return False
    kind = q["answer_kind"]
    # A checked "no" (Level 4, D81) says which words appear nowhere in one filing. For a yes or no
    # question the grader reads it, as any free-text answer. For every other kind it is not an
    # answer, even when the key's word sits inside the quoted search words (PR #151 review).
    if reply.get("checked_no") and not (kind == "choice" and set(q.get("options") or []) == {"yes", "no"}):
        return False
    if kind == "choice" and grade is not None:
        return grade == q["answer"]
    # Alternatives come from config/question_review.json: other values the filing also
    # supports. Only numeric kinds may have them (apply_review enforces this too).
    alts = q.get("alternatives") or []
    if alts and kind not in ("number", "change"):
        raise ValueError(f"{q.get('qid')}: alternatives are only supported for number and change questions")
    if kind == "number":
        if q.get("tolerance_abs") is not None:    # rounded ratios (type P)
            if alts:
                raise ValueError(f"{q.get('qid')}: alternatives are not supported with tolerance_abs")
            v = evaluate.parse_number(reply.get("value"))
            return v is not None and abs(v - float(q["answer"])) <= q["tolerance_abs"]
        return any(evaluate.number_correct(reply.get("value"), k) for k in _scaled(q, [q["answer"]] + alts))
    if kind == "change":
        return any(evaluate.number_correct(reply.get("value"), k) for k in _scaled(q, [q["answer"]["change"]] + alts))
    if kind == "text":
        return text_correct(str(q["answer"]), reply.get("answer"))
    if kind == "choice":
        return choice_of(reply.get("answer"), q["options"]) == q["answer"]
    if kind == "terms":
        return terms_found(reply.get("answer"), q["answer"])
    if kind == "set":
        return to_tickers(reply.get("companies"), aliases or _aliases()) == set(q["answer"])
    raise ValueError(kind)


# "across_page_header" comes only from Level 4's m7 quote check (M7 task 2, D92): found, and counted apart.
PASSING = ("exact", "normalized", "fragments", "across_page_header")


def quote_counts(quotes: list) -> tuple[int, int]:
    """(found, found only across a page header) for a record's checked quotes."""
    return (sum(x["status"] in PASSING for x in quotes),
            sum(x["status"] == "across_page_header" for x in quotes))


def set_metrics(q: dict, reply: dict, aliases: dict) -> dict | None:
    """For "which companies" questions: share of key companies listed, and companies listed wrongly.

    M2 task T005 (spec SC-002). None for other answer kinds.
    """
    if q.get("answer_kind") != "set":
        return None
    got, key = to_tickers(reply.get("companies"), aliases), set(q["answer"])
    return {"recall": len(got & key) / len(key) if key else 0.0, "wrong": len(got - key)}


def set_f1(q: dict, reply: dict, aliases: dict) -> float | None:
    """F1 of the listed companies against the key's (M9, specs/014-judge-year-check FR-004). None for other answer kinds.

    Both empty: 1. Only one empty: 0. A refused answer lists nothing. Shown next to exact scoring, never instead."""
    if q.get("answer_kind") != "set":
        return None
    got = set() if reply.get("refused") else to_tickers(reply.get("companies"), aliases)
    key = set(q["answer"])
    if not got and not key:
        return 1.0
    hit = len(got & key)
    if not hit:
        return 0.0
    p, r = hit / len(got), hit / len(key)
    return 2 * p * r / (p + r)


def filing_ranks(path: Path = ROOT / "data" / "filing_list.json") -> dict:
    """accession -> (ticker, "newer" or "older"), from the committed filing list.

    Each company has two 10-Ks; the later report date is "newer". Using the committed list
    means a fresh clone can score the committed logs (review of PR #10).
    """
    listed = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for t in {f["ticker"] for f in listed}:
        mine = sorted((f["report_date"], f["accession"]) for f in listed if f["ticker"] == t)
        for i, (_, acc) in enumerate(mine):
            out[acc] = (t, "newer" if i == len(mine) - 1 else "older")
    return out


@functools.lru_cache(maxsize=None)
def year_ranks(path: Path = ROOT / "data" / "filing_list.json") -> dict:
    """(ticker, fiscal year) -> "newer" or "older", with the fiscal year taken from the report date,
    as check_filings does (M5, S7d)."""
    ranks = filing_ranks(path)
    listed = json.loads(Path(path).read_text(encoding="utf-8"))
    return {(f["ticker"], int(f["report_date"][:4])): ranks[f["accession"]][1] for f in listed}


def _quote_accessions(record: dict) -> list:
    return [c["chunk_id"].split(":")[0] for c in record["quotes"] if c.get("chunk_id")]


def unknown_accessions(record: dict, ranks: dict) -> list:
    """Accessions of quotes that the filing map does not know (they would count as unsupported)."""
    return [a for a in _quote_accessions(record) if a not in ranks]


def quote_support(q: dict, record: dict, ranks: dict, aliases: dict, grade: str | None = None) -> str | None:
    """Does every company or filing the answer names have a passing quote from that filing?

    Returns "supported", "unsupported", "named nothing", "skipped" (refused or malformed
    reply), or None when the question type does not apply. Type D: every listed company needs
    a quote from its newer filing (the question asks about the most recent 10-K). Two-year
    mention questions: every filing the chosen option names (older year, newer year or both).
    M2 task T005 (spec SC-004), revised after the review of PR #10. `grade` is the hybrid
    grader's reading of a choice answer (D66), used in place of choice_of when given.
    """
    need = _named_filings(q, record["reply"], aliases, grade)
    if need is None or isinstance(need, str):
        return need
    return "supported" if _covered(need, _quoted_filings(record, ranks)) else "unsupported"


def _covered(need, quoted: set) -> bool:
    """A set of filings needs all of them. A list of groups (the M6 relation "either") needs at least
    one filing of each group."""
    if isinstance(need, list):
        return all(group & quoted for group in need)
    return need <= quoted


def _new_path_filings(q: dict, reply: dict, aliases: dict):
    """The filings a many-companies two-year answer names (M6, measurement-rules.md section 3).

    Each listed company is said to fit the relation, so it needs a quote from each year the
    relation says "yes" for: both years for "both", the older year for "older_only", the newer
    year for "newer_only", and either year for "either". A "no" year needs no quote, because no
    passage shows that something is missing. With no year named, the two years are the company's
    older and newer filings. "either" gives a list of groups (see `_covered`)."""
    if reply.get("refused") or reply.get("format_error"):
        return "skipped"
    years, relation = q.get("fiscal_years") or [], q.get("expected_relation")
    ranks = year_ranks()

    def rank(t, i):
        return ranks.get((t, years[i]), "no filing") if len(years) == 2 else ("older", "newer")[i]
    tickers = to_tickers(reply.get("companies"), aliases)
    if not tickers:
        return "named nothing"
    if relation == "either":
        return [{(t, rank(t, 0)), (t, rank(t, 1))} for t in tickers]
    which = {"both": (0, 1), "older_only": (0,), "newer_only": (1,)}[relation]
    return {(t, rank(t, i)) for t in tickers for i in which}


def _named_filings(q: dict, reply: dict, aliases: dict, grade: str | None = None):
    """The (ticker, "newer" or "older") filings an answer names, or the outcome when there are none.

    Returns None when the question type does not apply, "skipped" for a refused or malformed
    reply, "named nothing" when the answer names no filing, and otherwise a set.

    M5 shapes (S7d). A set question limited to one fiscal year needs each company's filing for
    that year. A set question on the Level 2 path is about two years ("both filings mention X",
    or "X in one year but not the other"), so which filing a quote must come from depends on the
    wording, and the quote check does not apply. A yes or no question about one year is not
    quote-checked either: two_years needs two years.
    """
    kind = q.get("answer_kind")
    if kind == "set" and q.get("expected_path") == "many_two_years":
        return _new_path_filings(q, reply, aliases)
    two_years = kind == "choice" and len(q.get("fiscal_years") or []) == 2
    if kind != "set" and not two_years:
        return None
    if kind == "set" and q.get("expected_path") == "level2":
        return None
    if reply.get("refused") or reply.get("format_error"):
        return "skipped"
    if kind == "set":
        years = q.get("fiscal_years") or []
        if q.get("expected_path") and len(years) == 1:
            ranks = year_ranks()
            need = {(t, ranks.get((t, years[0]), "no filing")) for t in to_tickers(reply.get("companies"), aliases)}
        else:
            need = {(t, "newer") for t in to_tickers(reply.get("companies"), aliases)}
    else:
        old, new = q["fiscal_years"]
        pick = grade if grade is not None else choice_of(reply.get("answer"), q["options"])
        rank_of = {"both": ["older", "newer"], f"only fiscal {new}": ["newer"],
                   f"only fiscal {old}": ["older"]}.get(pick, [])
        need = {(q["tickers"][0], r) for r in rank_of}
    return need or "named nothing"


def _quoted_filings(record: dict, ranks: dict, term=None) -> set:
    """Filings with at least one passing quote (that also matches `term`, when given).

    The term is looked for in the quote as logged and in its cleaned form (the clean-up the
    quote check uses), so a non-breaking space or a special hyphen does not hide it.
    """
    def has_term(text: str) -> bool:
        return term is None or bool(term.search(text) or term.search(htmltext.normalize(text)))
    return {ranks[c["chunk_id"].split(":")[0]] for c in record["quotes"]
            if c.get("chunk_id") and c["status"] in PASSING and c["chunk_id"].split(":")[0] in ranks
            and has_term(c.get("quote") or "")}


def term_rule(q: dict) -> re.Pattern:
    """The term a mention question asks about, as the pattern stored with the question.

    Type D: the pattern and case flag stored with each evidence item. Two-year questions:
    mention_pattern, case-insensitive. Both are used as src/procrisk/questions.py uses them to
    make the keys. One difference: two-year keys looked only in Item 1A, while a quote from any
    part of the filing counts here. A question without a pattern raises, so no term is guessed.
    """
    if q.get("answer_kind") == "set":
        rules = {(e.get("pattern"), bool(e.get("nocase"))) for e in q.get("evidence") or []
                 if e.get("pattern")}
        if len(rules) != 1:
            raise ValueError(f"{q.get('qid')}: expected one evidence pattern, found {len(rules)}")
        pattern, nocase = rules.pop()
        return re.compile(pattern, re.I if nocase else 0)
    if not q.get("mention_pattern"):
        raise ValueError(f"{q.get('qid')}: no mention_pattern")
    return re.compile(q["mention_pattern"], re.I)


def quote_has_term(q: dict, record: dict, ranks: dict, aliases: dict, grade: str | None = None) -> str | None:
    """Stricter than quote_support: each named filing needs a passing quote that contains the term.

    quote_support counts a quote from the right filing even when the quote does not mention the
    term (the NVIDIA "Mellanox" answer on the test set, found by an outside review on 27 Nov
    2026). Returns "term quoted", "term missing", "named nothing", "skipped", or None. This
    still does not prove that the quote supports the answer: a person or a judge decides that.
    """
    need = _named_filings(q, record["reply"], aliases, grade)
    if need is None or isinstance(need, str):
        return need
    if "needs_meaning" in q and not _has_pattern(q):
        return None      # an M6 key with no pattern: there is no term to look for
    return "term quoted" if _covered(need, _quoted_filings(record, ranks, term_rule(q))) else "term missing"


def _has_pattern(q: dict) -> bool:
    if q.get("answer_kind") == "set":
        return any(e.get("pattern") for e in q.get("evidence") or [])
    return bool(q.get("mention_pattern"))


def scorable(log: list[dict]) -> tuple[list[dict], list[dict]]:
    """Records to score, and records left out: a question stopped by an error ("failed"), or a
    Level 3 record with no answer built yet (empty reply, before tasks T012 and T014)."""
    kept = [r for r in log if not r.get("failed") and r.get("reply")]
    return kept, [r for r in log if r not in kept]


def parse_args(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    sets = ap.add_mutually_exclusive_group()
    sets.add_argument("--test-set", action="store_true", help="score against the M2 test set's keys")
    sets.add_argument("--m5-set", action="store_true", help="score against the M5 set's keys")
    sets.add_argument("--m6-set", action="store_true", help="score against the M6 set's keys")
    sets.add_argument("--m7-set", action="store_true", help="score against the M7 set's keys")
    ap.add_argument("--grades", help="the grades file from scripts/grade_choices.py (needed with --m5-set, "
                                     "--m6-set and --m7-set)")
    return ap.parse_args(argv)


def needs_grades(test_set) -> bool:
    """D66: on the M5, M6 and M7 sets, free-text choice answers are read only by the grader."""
    return test_set in ("m5", "m6", "m7")


def load_keys(test_set: bool | str) -> dict:
    return {q["qid"]: q for q in testset.questions(test_set, ROOT)}


def load_grades(path) -> dict:
    """qid -> grade record, from grade_choices.py's file."""
    return json.loads(Path(path).read_text(encoding="utf-8"))["grades"]


def main() -> int:
    args = parse_args(sys.argv[1:])
    args.test_set = testset.which(args)
    problem = testset.log_mismatch(args.log, args.test_set)
    if problem:
        print(f"Stopped: {problem}", file=sys.stderr)
        return 2
    log, left_out = scorable([json.loads(line) for line in open(args.log, encoding="utf-8")])
    if left_out:
        print(f"Left out {len(left_out)} records (failed, or no answer built): "
              f"{', '.join(r['qid'] for r in left_out[:10])}")
    keys = load_keys(args.test_set)
    grades = load_grades(args.grades) if args.grades else {}
    if needs_grades(args.test_set) and not args.grades:
        print(f"Stopped: {testset.FLAG[args.test_set]} needs --grades (scripts/grade_choices.py).", file=sys.stderr)
        return 2
    aliases = _aliases()
    ranks = filing_ranks()
    unknown = []
    grade_sources = defaultdict(int)
    by_type = defaultdict(lambda: defaultdict(int))
    for r in log:
        q = keys[r["qid"]]
        t = by_type[r["qtype"]]
        g = grades.get(r["qid"])
        grade = g["choice"] if g else None
        if g:
            grade_sources[g["source"] if g["choice"] not in ("unclear", INVALID) else g["choice"]] += 1
        m = set_metrics(q, r["reply"], aliases)
        if m:
            t["set_n"] += 1
            t["recall_sum"] += m["recall"]
            t["wrong_sum"] += m["wrong"]
        s = quote_support(q, r, ranks, aliases, grade)
        if s is not None:
            t["support_n"] += 1
            t["support_" + s.replace(" ", "_")] += 1
            term = quote_has_term(q, r, ranks, aliases, grade)
            t["term_" + (term or "no pattern").replace(" ", "_")] += 1
        unknown += unknown_accessions(r, ranks)
        t["n"] += 1
        t["correct"] += correct(q, r["reply"], aliases, grade=grade)
        t["refused"] += bool(r["reply"].get("refused"))
        t["format_error"] += bool(r["reply"].get("format_error"))
        t["quotes"] += len(r["quotes"])
        found, across = quote_counts(r["quotes"])
        t["quotes_found"] += found
        t["quotes_across_page_header"] += across
        t["quotes_in_chunk"] += sum(x["in_cited_chunk"] for x in r["quotes"])
        t["input_tokens"] += r["input_tokens"]
        t["output_tokens"] += r["output_tokens"]
    width = max([5] + [len(t) for t in by_type])   # 5, as before, unless a type name is longer
    print(f"{'type':{width}} {'n':>4} {'correct':>8} {'refused':>8} {'format':>7} {'quotes':>7} {'found':>6} {'in chunk':>9}")
    for t, v in sorted(by_type.items()):
        found = v["quotes_found"] / v["quotes"] if v["quotes"] else 0
        in_chunk = v["quotes_in_chunk"] / v["quotes"] if v["quotes"] else 0
        print(f"{t:{width}} {v['n']:>4} {v['correct'] / v['n']:>8.2f} {v['refused']:>8} {v['format_error']:>7} "
              f"{v['quotes']:>7} {found:>6.2f} {in_chunk:>9.2f}")
    print("Tokens in/out:", sum(v["input_tokens"] for v in by_type.values()),
          sum(v["output_tokens"] for v in by_type.values()))
    across = sum(v["quotes_across_page_header"] for v in by_type.values())
    if across:   # only Level 4's m7 quote check gives this status (D92), so older reports do not change
        print(f"Quotes found only across a page header (counted as found): {across}")
    for t, v in sorted(by_type.items()):
        if v["set_n"]:
            print(f"{t}: company recall {v['recall_sum'] / v['set_n']:.2f}, "
                  f"wrong companies per question {v['wrong_sum'] / v['set_n']:.2f} ({v['set_n']} questions)")
        if v["support_n"]:
            print(f"{t}: quote from its own filing for every named company or filing: "
                  f"{v['support_supported']} supported, {v['support_unsupported']} unsupported, "
                  f"{v['support_named_nothing']} named nothing, {v['support_skipped']} skipped "
                  f"(refused or malformed), of {v['support_n']} questions")
            print(f"{t}: ... and the quote also contains the asked term: "
                  f"{v['term_term_quoted']} term quoted, {v['term_term_missing']} term missing, "
                  f"{v['term_named_nothing']} named nothing, {v['term_skipped']} skipped, "
                  f"{v['term_no_pattern']} with no pattern (an M6 key not built from one pattern), "
                  f"of {v['support_n']} questions")
    if grades:
        print("Choice answers read: " + ", ".join(f"{k} {v}" for k, v in sorted(grade_sources.items())))
    if unknown:
        print(f"WARNING: {len(unknown)} quotes cite accessions missing from data/filing_list.json "
              f"(counted as unsupported): {sorted(set(unknown))[:5]}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
