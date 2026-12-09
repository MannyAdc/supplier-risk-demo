"""M7's one run tool: every level answers the same questions, one question at a time (specs/006-judge-fix/measurement-rules.md, section 2).

Usage (with the database running):
    python scripts/m7_runs.py --set m6                                  # free: the answers left and their likely cost
    python scripts/m7_runs.py --set m6 --confirm-cost --cap 2.50        # paid, after the owner's yes (AGENTS.md rule 6)
    python scripts/m7_runs.py --set m5 --m7-judge                       # the M7 judge on an older set, only if SC-A passed
    python scripts/m7_runs.py --set m6 --m9-judge                       # free: only Level 4 with M9's judge (specs/014-judge-year-check)

Sets: m6 (the 48 M6 questions, before the unseal), m7 (the 24 hidden questions, after the unseal), m5 (48) and test
(the 50 old test questions). Each question is asked at every level in turn, so that a slow hour of the AI service hits
every level. The levels: 0, 1, 2, Level 2 with 8 passages, 3 (AI router) and 4 with the M6 judge, and with the M7 judge
on the m6 and m7 sets, or with --m7-judge.

Each level writes its own log in eval/runs/m7/, in the format of the older run logs, so score_answers.py,
grade_choices.py and the comparison tools read them. Every answer is written at once, so nothing is paid for twice.
The first error, or Ctrl+C, is written with what it cost, and stops the run. A later run asks only what is missing. The
spending limit covers every log in the folder. A process killed during an answer writes nothing, so that answer's cost
is then missing from the limit. Only counts are printed, never a question, a key or a reply.
"""
import argparse
import json
import os
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from procrisk import answer, config, db, retrieve, search_text, testset  # noqa: E402
from procrisk.agent import graph4, level3_call, nodes, router, wiring, wiring4  # noqa: E402
from procrisk.agent.budget import CallCounter, RunBudget, load_prices  # noqa: E402
from procrisk.quotecheck import check_quote  # noqa: E402

DIMS, K = 1024, 8
SETS = {"m6": "m6", "m7": "m7", "m5": "m5", "test": True}
VARIANTS = ("L0", "L1", "L2", "L2-8", "L3", "L4-m6", "L4-m7")
M9 = "L4-m9"   # Level 4 with M9's judge (specs/014-judge-year-check), run alone and only with --m9-judge
LEVEL = {"L0": 0, "L1": 1, "L2": 2, "L2-8": 2, "L3": 3, "L4-m6": 4, "L4-m7": 4, M9: 4}
FOLDER = ROOT / "eval" / "runs" / "m7"
VECTORS = ROOT / "data" / "processed" / "question_vectors.json"
# The saved logs the estimate learns from: each question's path, and the cost of a question on each path (D88).
COST_LOGS = {3: "eval/runs/20261203_0642_level3_deepseek.v3.2_ai_m6.jsonl", 4: "eval/runs/20261203_0629_level4_deepseek.v3.2_m6.jsonl"}
# Each level's own saved routes. Level 4 never ran on the M5 set or the 50 old questions, so Level 3's routes stand in there.
_L3_ROUTES = {"m6": ["eval/runs/20261203_0642_level3_deepseek.v3.2_ai_m6.jsonl"], "m5": ["eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl"],
              "test": ["eval/runs/20261125_2316_level3_deepseek.v3.2_test.jsonl"], "m7": []}
PATH_LOGS = {3: _L3_ROUTES, 4: {**_L3_ROUTES, "m6": ["eval/runs/20261203_0629_level4_deepseek.v3.2_m6.jsonl"]}}
CHARS_PER_TOKEN, OUTPUT_TOKENS = 3.77, 160          # for Levels 0 to 2, from saved logs (as in M8)


def variants(which: str, m7_judge: bool, m9: bool = False) -> tuple:
    """The M7 judge answers the m6 and m7 sets, and an older set only when the owner asks for it (rules, section 2).
    With m9, only Level 4 with M9's judge answers: every other level keeps its saved log (specs/014-judge-year-check)."""
    if m9:
        return (M9,)
    return VARIANTS if which in ("m6", "m7") or m7_judge else VARIANTS[:-1]


def log_path(variant: str, which: str, folder: Path = FOLDER) -> Path:
    """One log per level and set. Its name ends as testset.log_mismatch expects."""
    return folder / f"{variant}{testset.SUFFIX[SETS[which]]}.jsonl"


def settings(variant: str, model: str) -> dict:
    """What every saved answer of a level must hold. An answer with other settings is never counted (see problems)."""
    level = LEVEL[variant]
    out = {"level": level, "model": model, "dims": DIMS if level else None, "k": K if level else None,
           "one_company_text": search_text.LIMIT if variant in ("L2", "L3", "L4-m6", "L4-m7", M9) else None}
    if level >= 3:
        out["router"] = "ai" if level == 3 else "ai4"          # the values graph.py and graph4.py write
    if level == 4:
        out["judge"] = variant.removeprefix("L4-")
    return out


def matches(record: dict, variant: str, model: str) -> bool:
    return all(record.get(k) == v for k, v in settings(variant, model).items())


def lines(file) -> list[dict]:
    file = Path(file)
    return [json.loads(x) for x in file.read_text(encoding="utf-8").splitlines() if x.strip()] if file.exists() else []


def finished(file) -> dict:
    """Question ID to its answer that finished. A failed answer is not one. An answer with other settings still counts
    here, so it is never paid for twice by itself: problems() refuses it, and the owner decides what to do."""
    return {r["qid"]: r for r in lines(file) if not r.get("failed")}


def spent(folder: Path = FOLDER) -> float:
    """Everything the folder's logs cost, the failed answers included."""
    return round(sum(r.get("usd", 0.0) for f in Path(folder).glob("*.jsonl") for r in lines(f)), 6)


def left(questions: list, which: str, m7_judge: bool, folder: Path = FOLDER, m9: bool = False) -> list[tuple]:
    """(question, level) pairs still to answer, in the order they are asked: every level before the next question."""
    done = {v: finished(log_path(v, which, folder)) for v in variants(which, m7_judge, m9)}
    return [(q, v) for q in questions for v in variants(which, m7_judge, m9) if q["qid"] not in done[v]]


def problems(questions: list, which: str, model: str, m7_judge: bool, folder: Path = FOLDER, m9: bool = False) -> list[str]:
    """Why a level's log cannot be compared yet: an answer missing, one with other settings, or a question answered twice."""
    out = []
    for v in variants(which, m7_judge, m9):
        done = [r for r in lines(log_path(v, which, folder)) if not r.get("failed")]
        ids = [r["qid"] for r in done]
        missing = len({q["qid"] for q in questions} - set(ids))
        if missing:
            out.append(f"{v}: {missing} answers missing")
        other = sum(not matches(r, v, model) for r in done)
        if other:
            out.append(f"{v}: {other} answers with other settings")
        if len(ids) != len(set(ids)):
            out.append(f"{v}: a question was answered twice")
    return out


# The estimate (free). Levels 3 and 4: a question's path from its level's saved log of its set, and the mean cost of a question
# on that path in the M6 run of 3 Dec 2026. A question with no saved path gets the dearest path. Levels 0 to 2: the
# prompt's length.

def path_costs(rows: list) -> dict:
    """Path to (mean, highest) cost of a question, from one saved log."""
    by: dict = {}
    for r in rows:
        if not r.get("failed"):
            by.setdefault(r["path"], []).append(r["cost_usd"])
    return {p: (statistics.mean(c), max(c)) for p, c in by.items()}


def saved_paths(logs: list) -> dict:
    """Question ID to the path it took in a saved log. The first log that has the question decides."""
    out: dict = {}
    for rows in logs:
        for r in rows:
            if not r.get("failed") and r.get("path"):
                out.setdefault(r["qid"], r["path"])
    return out


def path_estimate(qid: str, costs: dict, paths: dict) -> tuple:
    """(likely, highest) cost of one Level 3 or 4 answer. A path the costs do not know gets the dearest path."""
    known = costs.get(paths.get(qid))
    if known:
        return known
    return max(m for m, _ in costs.values()), max(h for _, h in costs.values())


def prompt_cost(prompt: str, price: dict) -> float:
    tokens_in = (len(prompt) + len(answer.SYSTEM)) / CHARS_PER_TOKEN
    return (tokens_in * price["input_per_million"] + OUTPUT_TOKENS * price["output_per_million"]) / 1_000_000


def estimate(todo: list, prompt_for: Callable, costs: dict, paths: dict, price: dict) -> dict:
    """Level to [answers left, likely USD, highest USD]. `costs` and `paths` are by level (3 and 4). The highest assumes
    every Level 3 and 4 answer costs as much as the dearest question on its path in M6. Levels 0 to 2 have no highest of
    their own: one call each."""
    out: dict = {}
    for q, v in todo:
        level = LEVEL[v]
        if level <= 2:
            likely = high = prompt_cost(prompt_for(v, q), price)
        else:
            likely, high = path_estimate(q["qid"], costs[level], paths[level])
        row = out.setdefault(v, [0, 0.0, 0.0])
        row[0] += 1
        row[1] += likely
        row[2] += high
    return out


# The answers (paid).

@dataclass
class Bench:
    conn: Any
    runtime: Any
    model: str
    vector_for: Callable[[str], str]
    aliases: dict
    filings: list
    texts: dict
    tickers: dict
    budget: RunBudget


def passages(variant: str, q: dict, conn, vector_for, aliases: dict) -> tuple:
    """What Levels 0 to 2 send the answer model, and the filters. Level 2 is the product's search. Level 2 with 8
    passages is the search before M8's amount of text, so it differs from Level 2 only on questions about one company."""
    if variant == "L0":
        return [], None
    vec = vector_for(q["question"])
    if variant == "L1":
        return retrieve.level1(conn, vec, DIMS, K, exact=True), None
    if variant == "L2":
        return search_text.level2_text(conn, q["question"], vec, DIMS, K, aliases, exact=True)
    return retrieve.level2(conn, q["question"], vec, DIMS, K, aliases, exact=True)


def quote_texts(q: dict, chunks: list, texts: dict, tickers: dict) -> dict:
    """The filings a Level 0 to 2 reply's quotes are checked against: run_answers.quote_filings itself, so the older runs and
    these check quotes the same way."""
    import run_answers
    return run_answers.quote_filings(q, chunks, texts, tickers)


def basic_record(variant: str, q: dict, b: Bench) -> dict:
    """Levels 0 to 2: one call, as in the product (api.py). With no passage there is no call, else the AI would answer
    from memory."""
    start = time.perf_counter()
    chunks, filters = passages(variant, q, b.conn, b.vector_for, b.aliases)
    if LEVEL[variant] and not chunks:
        raw, res = json.dumps({"answer": "No excerpts matched this question.", "refused": True}), {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
    else:
        call = nodes.make_call(b.runtime, b.model, b.budget, CallCounter("level2"), wiring.LEVEL2_MAX_TOKENS, answer.SYSTEM)
        res = call(answer.build_prompt(q["question"], chunks))
        raw = res["text"]
    reply = answer.parse_reply(raw)
    quotes = answer.check_quotes(reply, {c["chunk_id"]: c for c in chunks}, quote_texts(q, chunks, b.texts, b.tickers), check_quote)
    return {"qid": q["qid"], "qtype": q["qtype"], "variant": variant, **settings(variant, b.model),
            "filters": filters.__dict__ if filters else None, "retrieved": [c["chunk_id"] for c in chunks], "path": f"level{LEVEL[variant]}",
            "reply": reply, "raw": raw, "quotes": quotes, "calls": int(bool(res["input_tokens"])), "cost_usd": round(res["cost_usd"], 6),
            "input_tokens": res["input_tokens"], "output_tokens": res["output_tokens"],
            "seconds": round(time.perf_counter() - start, 2), "failed": False}


def agent_record(variant: str, q: dict, b: Bench) -> dict:
    """Levels 3 and 4: the product's graphs. Level 4 gets the API's question limit of USD 0.25, with its graceful stop."""
    start = time.perf_counter()
    record = {"qid": q["qid"], "qtype": q["qtype"], "question": q["question"]}
    common = (b.conn, b.vector_for, DIMS, K, b.aliases, b.filings, b.texts, b.runtime, b.model)
    if variant == "L3":
        call = level3_call(record, deps=wiring.build_deps(*common, b.budget, router_name="ai", on_error="raise"))
    else:
        deps = wiring4.build_deps4(*common, wiring4.QuestionBudget(b.budget, wiring4.QUESTION_CAP_USD), on_error="raise",
                                   cost_stop=wiring4.run_cost_stop, judge=variant.removeprefix("L4-"))
        call = wiring4.level4_call(record, deps=deps)
    failed = [s["error"] for s in call.result["steps"] if s.get("ok") is False and "CapReached:" not in str(s.get("error"))]
    if failed:          # the product reports a failed step and goes on. Here it would count as a wrong answer
        raise RuntimeError(f"a step failed: {failed[0]}")
    make = wiring.level3_record if variant == "L3" else wiring4.level4_record
    return {**make(call, b.model, DIMS, K, time.perf_counter() - start), "variant": variant}


def run(todo: list, b: Bench, which: str, folder: Path = FOLDER, answer_fn=None) -> int:
    """Answers the pairs in order. Each answer is written at once, with what it cost. The first error is written as a failed
    answer and stops the run. Returns the number of answers written."""
    answer_fn = answer_fn or (lambda v, q: basic_record(v, q, b) if LEVEL[v] <= 2 else agent_record(v, q, b))
    folder.mkdir(parents=True, exist_ok=True)
    written = 0
    for q, v in todo:
        before = b.budget.spent_usd
        try:
            row = answer_fn(v, q)
        except BaseException as e:          # Ctrl+C too, so its spending stays in the folder's limit. A killed process writes nothing
            trace = getattr(e, "trace", [])
            row = {**wiring.failed_record(q["qid"], q["qtype"], e, trace, b.model, DIMS if LEVEL[v] else None, K if LEVEL[v] else None),
                   "variant": v, **settings(v, b.model)}
            row["usd"] = round(b.budget.spent_usd - before, 6)
            with open(log_path(v, which, folder), "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            raise
        row["usd"] = round(b.budget.spent_usd - before, 6)
        with open(log_path(v, which, folder), "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        written += 1
    return written


def frozen_problem(conn, freeze: Path = ROOT / "eval" / "level3_freeze.json") -> str | None:
    """None when the m7_measure section exists and the database is the frozen one (rules, section 7), else the reason."""
    import m7_freeze
    import m8_hidden
    record = json.loads(freeze.read_text(encoding="utf-8")).get(m7_freeze.SECTION)
    if not record:
        return "the tools are not frozen yet (scripts/m7_freeze.py)"
    if freeze.resolve() == (ROOT / "eval" / "level3_freeze.json").resolve() and not m8_hidden.committed(ROOT, "eval/level3_freeze.json"):
        return "eval/level3_freeze.json differs from its committed version, so a freeze could have been written again unseen"
    changed = m7_freeze.file_problems(record)
    if changed:
        return f"a frozen file changed without a recorded step: {changed[0]}"
    if m7_freeze.database_hash(conn) != record["database"]:
        return "the database is not the one that was frozen (scripts/m7_freeze.py)"
    return None


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="M7's runs: every level on one set, one question at a time.")
    ap.add_argument("--set", choices=sorted(SETS), required=True)
    ap.add_argument("--m7-judge", action="store_true", help="the M7 judge on the m5 or test set, only after SC-A passed")
    ap.add_argument("--m9-judge", action="store_true", help="only Level 4 with M9's judge, on the m6 or m7 set (specs/014-judge-year-check)")
    ap.add_argument("--confirm-cost", action="store_true", help="answer what is left, after the owner's yes on the estimate")
    ap.add_argument("--cap", type=float, help="USD for every log in the folder, set by the owner's yes. Needed with --confirm-cost")
    args = ap.parse_args(argv)
    if args.confirm_cost and args.cap is None:
        ap.error("--confirm-cost needs --cap, the limit the owner said yes to")
    if args.m7_judge and args.set in ("m6", "m7"):
        ap.error("--m7-judge is for the m5 and test sets. The m6 and m7 sets always have both judges")
    if args.m9_judge and args.set not in ("m6", "m7"):
        ap.error("--m9-judge is for the m6 and m7 sets only (specs/014-judge-year-check)")
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    config.load_env()
    model = config.model("ANSWER_MODEL")
    which = SETS[args.set]
    try:
        questions = testset.questions(which, ROOT)
    except testset.SealError as e:
        print(f"Stopped: {e}.", file=sys.stderr)
        return 2
    cache = json.loads(VECTORS.read_text(encoding="utf-8")) if VECTORS.exists() else {}
    missing = sum(wiring.vector_key(DIMS, q["question"]) not in cache for q in questions)
    if missing:
        print(f"Stopped: {missing} question vectors are missing. Run scripts/eval_retrieval.py with the set's flag first.", file=sys.stderr)
        return 2
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]

    def vector_for(text):
        return cache[wiring.vector_key(DIMS, text)]

    todo = left(questions, args.set, args.m7_judge, m9=args.m9_judge)
    listed = json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))
    with db.connect(config.db_conninfo()) as conn:
        filings = router.load_filings(conn)
        wrong = wiring.check_filings(filings, listed)
        if wrong:
            print(f"Stopped before any model call: the filings table does not match data/filing_list.json ({len(wrong)} problems).", file=sys.stderr)
            return 1
        price = load_prices()[model]
        costs = {n: path_costs(lines(ROOT / p)) for n, p in COST_LOGS.items()}
        paths = {n: saved_paths([lines(ROOT / p) for p in logs[args.set]]) for n, logs in PATH_LOGS.items()}

        def prompt_for(v, q):
            return answer.build_prompt(q["question"], passages(v, q, conn, vector_for, aliases)[0])

        est = estimate(todo, prompt_for, costs, paths, price)
        for v in variants(args.set, args.m7_judge, args.m9_judge):
            n, likely, high = est.get(v, [0, 0.0, 0.0])
            print(f"{v}: {n} answers left, likely USD {likely:.2f}, at most about USD {high:.2f}")
        print(f"All: {len(todo)} answers left, likely USD {sum(r[1] for r in est.values()):.2f}, at most about USD {sum(r[2] for r in est.values()):.2f}. "
              f"Spent so far in {FOLDER.relative_to(ROOT).as_posix()}: USD {spent():.4f}.")
        if not args.confirm_cost:
            return 0
        why = frozen_problem(conn)
        if why:
            print(f"Stopped before any model call: {why}", file=sys.stderr)
            return 1
        room = round(args.cap - spent(), 6)
        if room <= 0:
            print(f"Stopped: the folder has spent its limit of USD {args.cap:.2f}.", file=sys.stderr)
            return 1
        import boto3
        from procrisk import embed
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"), region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
        rows = conn.execute("SELECT accession, ticker, text FROM filings").fetchall()
        bench = Bench(conn, runtime, model, vector_for, aliases, filings, {a: t for a, _, t in rows}, {a: tk for a, tk, _ in rows}, RunBudget(room))
        try:
            n = run(todo, bench, args.set)
        except Exception as e:                                                  # noqa: BLE001
            print(f"Stopped: {type(e).__name__}. The failed answer says why in its log. Spent so far USD {spent():.4f}.", file=sys.stderr)
            return 1
    print(f"Wrote {n} answers. Spent so far USD {spent():.4f} of {args.cap:.2f}.")
    why = problems(questions, args.set, model, args.m7_judge, m9=args.m9_judge)
    print("Every level has answered every question." if not why else f"Not complete: {len(why)} problems, the first: {why[0]}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
