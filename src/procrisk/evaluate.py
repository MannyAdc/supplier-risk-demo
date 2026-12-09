"""Scoring for the evaluation harness.

Retrieval is scored without any answer model: does the top-k contain the
evidence passages? A piece of evidence counts as found when a retrieved chunk
comes from the same filing (accession) and contains the evidence phrase.

Per question, the score is the share of its evidence that was found:
  A, B: one piece of evidence, so 0 or 1
  C:    two filings, so 0, 0.5 or 1
  D:    one piece per company, so the share of companies found (recall)
  R:    hand-made risk-wording questions. Evidence marked with an Item ("1A")
        counts only in a chunk of that Item. A "neither" question has no
        evidence, so it has no retrieval score (None) and is left out of the means.
"""
from statistics import mean

from .questions import chunk_matches


def evidence_found(question: dict, retrieved: list[dict]) -> list[bool]:
    return [any(r["accession"] == e["accession"] and (not e.get("item") or r.get("item") == e["item"])
                and chunk_matches(r["text"], e) for r in retrieved)
            for e in question["evidence"]]


def retrieval_score(question: dict, retrieved: list[dict]) -> float | None:
    found = evidence_found(question, retrieved)
    return sum(found) / len(found) if found else None


def summarize(rows: list[dict]) -> dict:
    """rows: {qtype, score} -> per type: mean score, share with full score, count.

    "ABCD" leaves out the hand-made type R, so it stays comparable with runs made
    before R existed. Rows with score None (nothing to retrieve) are skipped.
    """
    out = {}
    scored = [r for r in rows if r["score"] is not None]
    for t in sorted({r["qtype"] for r in scored}) + ["ABCD", "all"]:
        sel = [r["score"] for r in scored if t == "all" or r["qtype"] == t or (t == "ABCD" and r["qtype"] in "ABCD")]
        if sel:
            out[t] = {"mean": round(mean(sel), 3), "full": round(sum(s == 1.0 for s in sel) / len(sel), 3),
                      "n": len(sel)}
    return out


def parse_number(text) -> float | None:
    """A number from a model's 'value' field: 1234.5, "1,234.5", "$1.2 billion", "-267"."""
    import re
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    # A Unicode minus or dash before a number is a minus sign ("−4.2").
    s = str(text).replace(",", "").replace("$", "").replace("−", "-").replace("–", "-").strip().lower()
    m = re.search(r"(-|\()?\s*(\d+(?:\.\d+)?)\s*(trillion|billion|million|thousand)?", s)
    if not m:
        return None
    v = float(m.group(2)) * {"trillion": 1e12, "billion": 1e9, "million": 1e6,
                             "thousand": 1e3, None: 1}[m.group(3)]
    return -v if m.group(1) else v


def number_correct(value, key: float, rel_tol: float = 0.005) -> bool:
    """Within 0.5 percent of the key (filings round to millions; models round too)."""
    v = parse_number(value)
    if v is None:
        return False
    return abs(v - key) <= rel_tol * max(abs(key), 1.0)


def set_scores(predicted: list, key: list) -> dict:
    p, k = set(predicted or []), set(key)
    tp = len(p & k)
    return {"precision": tp / len(p) if p else 0.0, "recall": tp / len(k) if k else 0.0}
