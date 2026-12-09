"""Build the DRAFT question set (types A to D) with answer keys and evidence.

Reads data/processed/filings.jsonl, data/processed/chunks.jsonl, the xbrl_facts
table, eval/questions_handmade.jsonl and config/question_review.json. Writes
eval/questions_draft.jsonl (public data only). Local, no requests.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, questions  # noqa: E402


def main() -> int:
    config.load_env()
    with open(ROOT / "data" / "processed" / "filings.jsonl", encoding="utf-8") as f:
        filings = [json.loads(line) for line in f]
    with db.connect(config.db_conninfo()) as conn:
        cur = conn.execute("SELECT ticker, concept, unit, value, period_start, period_end, accession "
                           "FROM xbrl_facts WHERE concept = ANY(%s) AND form = '10-K'",
                           (list(questions.NET_INCOME + questions.REVENUE + questions.P_CONCEPTS),))
        cols = [d.name for d in cur.description]
        facts = {}
        for row in cur.fetchall():
            r = dict(zip(cols, row))
            facts.setdefault(r["ticker"], []).append(r)
    aliases = json.loads((ROOT / "config" / "companies.json").read_text())["aliases"]
    names = {t: a[0] for t, a in aliases.items()}     # plain names for question text
    qs = (questions.type_a(filings, names) + questions.type_b(filings, facts, names)
          + questions.type_c(filings, facts, names) + questions.type_d(filings)
          + questions.type_p(filings, facts, names))
    # Hand-made questions (risk wording): written once, checked again on every build.
    with open(ROOT / "eval" / "questions_handmade.jsonl", encoding="utf-8") as f:
        qs += [questions.Question(**json.loads(line)) for line in f]
    review = json.loads((ROOT / "config" / "question_review.json").read_text(encoding="utf-8"))
    questions.apply_review(qs, review, filings)
    bad = questions.check_evidence(qs, filings)
    if bad:
        print("Evidence not found in filing text:", bad)
        return 1
    with open(ROOT / "data" / "processed" / "chunks.jsonl", encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f]
    wrong = questions.check_choices(qs, questions.item_texts(filings, chunks))
    if wrong:
        print("Choice keys that no longer match the filings (qid, stored, recomputed):", wrong)
        return 1
    out = ROOT / "eval"
    out.mkdir(exist_ok=True)
    with open(out / "questions_draft.jsonl", "w", encoding="utf-8") as f:
        for q in qs:
            f.write(json.dumps(q.to_dict(), default=str, ensure_ascii=False) + "\n")
    print("Questions by type:", dict(sorted(Counter(q.qtype for q in qs).items())))
    print("Templates:", dict(Counter(q.qid.rsplit("-", 1)[0] for q in qs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
