"""The free check over all 48 M6 keys (D86 step 2, D87): made-up right replies through the frozen
scorer and comparison. No model call. It loads the unsealed set through testset."""
import importlib.util
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from procrisk import testset  # noqa: E402


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


sa, cm = script("score_answers"), script("compare_m6_runs")
keys = {q["qid"]: q for q in testset.load(ROOT, "m6")}
aliases, ranks = sa._aliases(), sa.filing_ranks()


def right_reply(q):
    k, a = q["answer_kind"], q["answer"]
    base = {"answer": "x", "value": None, "companies": [], "refused": False, "format_error": False}
    if k == "number":
        return {**base, "value": a}
    if k == "change":
        return {**base, "value": a["change"]}
    if k == "text":
        return {**base, "answer": a}
    if k == "terms":
        return {**base, "answer": f"The cause was a {a[0]}."}
    if k == "set":
        return {**base, "companies": list(a)}
    return {**base, "answer": a}                      # choice: read through its grade


grades, problems, outcomes = {}, [], Counter()
for qid, q in keys.items():
    reply = right_reply(q)
    g = q["answer"] if q["answer_kind"] == "choice" else None
    if g is not None:
        grades[qid] = {"choice": g, "source": "made-up"}
    rec = {"reply": reply, "quotes": []}
    try:
        ok = sa.correct(q, reply, aliases, grade=g)
        s = sa.quote_support(q, rec, ranks, aliases, g)
        if s is not None:
            sa.quote_has_term(q, rec, ranks, aliases, g)
        sa.set_metrics(q, reply, aliases)
        outcomes[(q["answer_kind"], ok)] += 1
        if not ok:
            problems.append((qid, "a right answer scored wrong"))
    except Exception as e:
        problems.append((qid, f"{type(e).__name__}: {e}"))
print("answer kinds and results:", dict(outcomes))
print("problems:", problems or "none")

logs = {name: [{"qid": qid, "qtype": q["qtype"], "reply": right_reply(q), "quotes": [], "cost_usd": 0.01,
                "seconds": 1.0, "path": q["kind"], "accessions": [], "model": "deepseek.v3.2",
                "input_tokens": 1000, "output_tokens": 50} for qid, q in keys.items()]
        for name in ("level4", "level3", "level2")}
for r in logs["level2"]:
    del r["cost_usd"]                                  # as run_answers.py writes Level 2 records
text = cm.report(logs, keys, {n: grades for n in logs}, aliases)
print("\n".join(line for line in text.splitlines() if line.startswith(("All", "Without", "  SC-", "Overall", "SC-004", "  Level 2"))))
