"""All five levels answer the same questions, and one table compares them (specs/007-search-tuning/levels.md).

Usage (with the database running):
    python scripts/m8_levels.py --rehearse                    # free: the answers left and their cost, on 7 open questions
    python scripts/m8_levels.py --rehearse --confirm-cost     # paid, after the owner's yes (AGENTS.md rule 6)
    python scripts/m8_levels.py --confirm-cost                # paid: the hidden questions
    python scripts/m8_levels.py --out eval/results/<name>.txt # free: the table, when every answer is there

Each level runs the product's own code. Every answer is saved at once in data/processed/m8_hidden/levels/ (git-ignored), so
nothing is paid for twice, and the first error stops the run. Only counts are printed, never a question, a key or a reply.
"""
import argparse
import hashlib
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

import m8_answers as paid_answers  # noqa: E402
import m8_grader  # noqa: E402
import m8_hidden  # noqa: E402
from procrisk import answer, config, db, hidden_m8, retrieve, search_text  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402
from procrisk.agent import graph4, level3_call, nodes, router, wiring, wiring4  # noqa: E402
from procrisk.agent.budget import CallCounter, RunBudget  # noqa: E402

LEVELS = (0, 1, 2, 3, 4)
DIMS, K = m8_hidden.DIMS, m8_hidden.K
SAVED = "today"                                              # Level 2 with 8 passages, answered in the final test
COMPARED = ((0, 1), (1, SAVED))                              # the two comparisons that may say "better"
P_LIMIT = 0.05 / len(COMPARED)
FOLDER = m8_hidden.REPLIES.parent / "levels"
CAP = 1.50                                                   # USD for everything in the folder. The owner's yes is still needed
USD_EACH = {0: 0.0003, 1: 0.0029, 2: 0.0041, 3: 0.0048, 4: 0.0050}      # for the estimate, from saved logs


@dataclass
class Bench:
    """What the levels need. The names and reports include the new companies, also for the routers."""
    conn: Any
    runtime: Any
    model: str
    vector_for: Callable[[str], str]
    aliases: dict
    filings: list
    texts: dict
    budget: RunBudget


def settings(level: int, model: str) -> dict:
    return {"model": model, "dims": DIMS if level else None, "k": K if level else None,
            "one_company_text": search_text.LIMIT if level >= 2 else None,
            "router": "ai" if level >= 3 else None, "judge": "m6" if level == 4 else None,
            # Level 0's old instruction contradicted itself, so its old answers do not count (specs/007-search-tuning/level0.md).
            **({} if level else {"level0_note": hashlib.sha256(answer.LEVEL0_NOTE.encode()).hexdigest()[:12]})}


def key(q: dict) -> dict:
    return paid_answers.key_of(q, "m8")


def answer_one(level: int, q: dict, b: Bench) -> dict:
    """One answer, with the time from the question to the answer (the search included) and the number of model calls."""
    start = time.perf_counter()
    if level <= 2:
        rows = []
        if level == 1:
            rows = retrieve.level1(b.conn, b.vector_for(q["question"]), DIMS, K, exact=True)
        elif level == 2:
            rows = search_text.level2_text(b.conn, q["question"], b.vector_for(q["question"]), DIMS, K, b.aliases)[0]
        if level and not rows:      # as in the product (api.py): no passage, no call. Else the AI would answer from memory
            text, calls = json.dumps({"answer": "No excerpts matched this question.", "refused": True}), 0
        else:
            call = nodes.make_call(b.runtime, b.model, b.budget, CallCounter("level2"), wiring.LEVEL2_MAX_TOKENS, answer.SYSTEM)
            text, calls = call(answer.build_prompt(q["question"], rows))["text"], 1
        out = {"text": text, "path": f"level{level}", "calls": calls, "checked_no": False}
    else:
        record = {"qid": q["qid"], "qtype": q["answer_kind"], "question": q["question"]}
        common = (b.conn, b.vector_for, DIMS, K, b.aliases, b.filings, b.texts, b.runtime, b.model)
        if level == 3:
            r = level3_call(record, deps=wiring.build_deps(*common, b.budget, router_name="ai", on_error="raise")).result
        else:
            budget = wiring4.QuestionBudget(b.budget, wiring4.QUESTION_CAP_USD)
            r = wiring4.level4_call(record, deps=wiring4.build_deps4(*common, budget, on_error="raise", cost_stop=wiring4.run_cost_stop,
                                                                     judge="m6")).result
        failed = [s["error"] for s in r["steps"] if s.get("ok") is False and "CapReached:" not in str(s.get("error"))]
        if failed:          # the product reports a failed search and goes on. Here it would count as a wrong answer
            raise RuntimeError(f"a step failed: {failed[0]}")
        out = {"text": json.dumps(r["reply"] or {}), "path": r["path"], "calls": wiring.count_calls(r["steps"]),
               "checked_no": graph4.checked_no_used(r["steps"])}
    return {**out, "refused": bool(answer.parse_reply(out["text"]).get("refused")), "seconds": round(time.perf_counter() - start, 2)}


def lines(file) -> list[dict]:
    file = Path(file)
    return [json.loads(x) for x in file.read_text(encoding="utf-8").splitlines() if x] if file.exists() else []


def finished(file) -> dict:
    """(Question ID, level) to its saved answer."""
    return {(r["qid"], r["level"]): r for r in lines(file) if "text" in r}


def spent(folder) -> float:
    return sum(r["usd"] for f in Path(folder).glob("*.jsonl") for r in lines(f))


def take_over(old, new) -> None:
    """The graders' marks of the final test's answers, which are paid for already."""
    if not Path(new).exists():
        Path(new).parent.mkdir(parents=True, exist_ok=True)
        Path(new).write_text("".join(json.dumps({**r, "usd": 0.0}) + "\n" for r in lines(old)), encoding="utf-8")


def drop_schema() -> None:
    """On a new connection, because the old one can be broken."""
    with db.connect(config.db_conninfo()) as conn:
        conn.execute(f"DROP SCHEMA IF EXISTS {m8_hidden.SCHEMA} CASCADE")
        conn.commit()


def run(questions: list, b: Bench, file) -> None:
    """Every question at all levels before the next question. An error is saved with what it cost, and stops the run."""
    file = Path(file)
    file.parent.mkdir(parents=True, exist_ok=True)
    done = finished(file)
    for q in questions:
        for level in LEVELS:
            if done.get((q["qid"], level), {}).get("settings") == settings(level, b.model):
                continue
            before = b.budget.spent_usd
            row = {"qid": q["qid"], "level": level, "settings": settings(level, b.model)}
            try:
                row |= answer_one(level, q, b)
            except Exception as e:
                row["error"] = f"{type(e).__name__}: {e}"
                raise
            finally:
                row["usd"] = round(b.budget.spent_usd - before, 6)
                with open(file, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")


def problems(questions: list, rows: dict, model: str) -> list[str]:
    """Why the table cannot be printed yet: a missing answer, or one with other settings."""
    out = []
    for q in questions:
        for level in LEVELS:
            r = rows.get((q["qid"], level))
            if r is None:
                out.append(f"Level {level} has not answered one question")
            elif r["settings"] != settings(level, model):
                out.append(f"one answer of Level {level} has other settings")
    return out


def better(old: dict, new: dict) -> bool:
    r = lab.compare(old, new)
    return r["wins"] > r["losses"] and r["p"] < P_LIMIT


def name(level) -> str:
    return "Level 2, 8 passages" if level == SAVED else f"Level {level}"


def report(questions: list, rows: dict, saved: dict, marks) -> list[str]:
    """Counts only. `saved` holds Level 2's answers of the final test: with 8 passages, and with today's amount of text."""
    keys = {q["qid"]: key(q) for q in questions}
    groups: dict = {}
    for q in keys:
        groups.setdefault(m8_hidden.group_of(q), []).append(q)
    got = {level: {q: rows[q, level] for q in keys} for level in LEVELS} | {v: saved[v] for v in saved}
    texts = {v: {q: r["text"] for q, r in g.items()} for v, g in got.items()}
    right = {v: {q: paid_answers.right_or_stated(keys[q], t) for q, t in g.items() if paid_answers.markable(keys[q])} for v, g in texts.items()}
    explained = {v: {q: x for q, x in marks.verdicts(g).items() if x is not None} for v, g in texts.items()}
    decisive = m8_hidden.decisive(keys)
    quality = marks.quality(list(texts.values()), decisive)
    if quality["usable"]:
        right = {v: right[v] | explained[v] for v in right}
    order = [0, 1, SAVED, 2, 3, 4]
    marked = {q for q in keys if all(q in (explained if q in marks.questions else right)[v] for v in got)}      # the same questions everywhere
    out = []
    for group, qids in sorted(groups.items()):
        both = [[q for q in qids if q in marked and (q in marks.questions) == explain] for explain in (False, True)]
        out += [f"Group {group}: {len(qids)} questions, {len(both[0])} facts and numbers, {len(both[1])} explanations marked for every level",
                "| Level | Facts and numbers right | Explanations right | Refused | Checked no | Cost of an answer | Time, median | Time, slowest | Model calls |",
                "|---|---|---|---|---|---|---|---|---|"]
        for v in order:
            r = [got[v][q] for q in qids]
            timed = [x["seconds"] for x in r if "seconds" in x]
            time_cells = [f"{statistics.median(timed):.1f} seconds", f"{max(timed):.1f} seconds"] if timed else ["not measured", "not measured"]
            counted = [f"{sum(bool(by[v][q]) for q in some)} of {len(some)}" for by, some in ((right, both[0]), (explained, both[1]))]
            refused = sum(bool(answer.parse_reply(x["text"]).get("refused")) for x in r)
            calls = f"{statistics.mean(x['calls'] for x in r):.1f}" if timed else "1.0"
            out.append("| " + " | ".join([name(v), *counted, str(refused), str(sum(x.get("checked_no", False) for x in r)),
                                          f"USD {statistics.mean(x['usd'] for x in r):.4f}", *time_cells, calls]) + " |")
    counted = [q for q in decisive if q in marked and q in right[0]]

    def verdicts(v):
        return {q: right[v][q] for q in counted}
    for old, new in COMPARED:
        r = lab.compare(verdicts(old), verdicts(new))
        new_name = "Level 2 with 8 passages" if new == SAVED else name(new)
        said = "better" if better(verdicts(old), verdicts(new)) else "no clear difference"
        out.append(f"{new_name} against {name(old)}: won {r['wins']}, lost {r['losses']}, p = {r['p']:.2g} of {r['n']}: {said}")
    wrong = {n: sum(not right[n][q] and not answer.parse_reply(got[n][q]["text"]).get("refused") for q in counted) for n in LEVELS}
    out.append(f"Wrong and not refused, of the {len(counted)} marked questions that decide: " + ", ".join(f"Level {n} {wrong[n]}" for n in LEVELS))
    out.append("The time of Level 0 comes from a later run than the other levels' times, because its instruction changed")
    refusals = [a for a in (answer.parse_reply(got[0][q]["text"]) for q in decisive) if a.get("refused")]
    named = sum("excerpt" in str(a.get("answer", "")).lower() for a in refusals)
    out.append(f"Refusals of Level 0 that name missing excerpts: {named} of {len(refusals)}")      # many of them would mean that the new instruction did not work
    r = lab.compare(verdicts("today24"), verdicts(2))
    out.append(f"Noise: Level 2 answered twice, and {r['wins'] + r['losses']} of {r['n']} answers changed between right and wrong")
    for level in (3, 4):
        here = [q for q in decisive if rows[q, level]["path"] == "level2"]
        same = [q for q in counted if q in here]
        differ = sum(right[level][q] != right[2][q] for q in same)
        away = [q for q in counted if q not in here]
        r = lab.compare({q: right[2][q] for q in away}, {q: right[level][q] for q in away})
        out.append(f"Level {level} sent {len(here)} of {len(decisive)} questions down the Level 2 path. There its answers differ from Level 2 for "
                   f"{differ} of {len(same)} compared (noise). On the other paths it won {r['wins']} and lost {r['losses']} of {r['n']} compared")
    out.append(f"Explanations {'count' if quality['usable'] else 'decide nothing'}: the graders disagree on {quality['apart']} and could not read "
               f"{quality['undecided']} of {quality['answers']} different answers")
    out.append("The amount of text of Level 2 was chosen on these questions, so the rows of Levels 2 to 4 are not a fresh test of it")
    return out


def saved_answers(file, model: str, version: str) -> dict:
    """Question ID to Level 2's answer of the final test, or of its rehearsal."""
    return {r["qid"]: {"text": r["text"], "usd": r["usd"]} for r in lines(file) if r["model"] == model and r["prompt"] == f"{version}/1" and "text" in r}


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rehearse", action="store_true", help="7 of the open questions instead of the hidden ones. Its result counts for nothing")
    ap.add_argument("--confirm-cost", action="store_true", help="answer the questions that are left, after the owner's yes")
    ap.add_argument("--out", help="result file, never overwritten")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    config.load_env()
    model = config.model("ANSWER_MODEL")
    if not args.rehearse and not m8_hidden.committed(ROOT, hidden_m8.KEYS):
        print(f"Stopped: commit {hidden_m8.KEYS} first.", file=sys.stderr)
        return 2
    if args.out and Path(args.out).exists():
        print(f"Stopped: {args.out} exists.", file=sys.stderr)
        return 2
    questions = m8_hidden.open_questions()[::3] if args.rehearse else hidden_m8.final(ROOT)
    stem = "rehearsal" if args.rehearse else "hidden"
    file = FOLDER / f"{stem}.jsonl"
    old = m8_hidden.REPLIES.with_name("rehearsal.jsonl") if args.rehearse else m8_hidden.REPLIES
    saved = {v: saved_answers(old, model, v) for v in (SAVED, "today24")}
    if any(q["qid"] not in got for got in saved.values() for q in questions):
        print("Stopped: the final test's answers are missing.", file=sys.stderr)
        return 2
    saved = {v: {q["qid"]: got[q["qid"]] for q in questions} for v, got in saved.items()}
    marks = m8_grader.Marks({q["qid"]: key(q) for q in questions}, FOLDER / f"{stem}_grades.jsonl")
    take_over(old.with_name(f"{old.stem}_grades.jsonl"), marks.file)

    def texts():
        done = finished(file)
        return [{q["qid"]: done[q["qid"], n]["text"] for q in questions if (q["qid"], n) in done} for n in LEVELS] + [
            {q: r["text"] for q, r in got.items()} for got in saved.values()]

    done = finished(file)
    left = [level for q in questions for level in LEVELS if done.get((q["qid"], level), {}).get("settings") != settings(level, model)]
    print(f"{len(left)} answers left, about USD {sum(USD_EACH[n] for n in left):.2f}, plus about USD 0.05 for the graders. "
          f"Spent so far USD {spent(FOLDER):.4f} of {CAP:.2f}.")
    if args.confirm_cost:
        import boto3
        from procrisk import embed
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"), region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
        cache = json.loads(m8_hidden.CACHE.read_text(encoding="utf-8"))
        try:
            with db.connect(config.db_conninfo()) as conn:
                m8_hidden.same_database(conn)
                m8_hidden.prepare_schema(conn)
                run(questions, Bench(conn, runtime, model, lambda t: cache[wiring.vector_key(DIMS, t)], m8_hidden.aliases(), router.load_filings(conn),
                                     dict(conn.execute("SELECT accession, text FROM filings").fetchall()), RunBudget(CAP - spent(FOLDER))), file)
            others = spent(FOLDER) - sum(r["usd"] for r in lines(marks.file))
            marks.ask(texts(), runtime, CAP - others)
        except Exception as e:                                                  # noqa: BLE001
            print(f"Stopped: {type(e).__name__}. A failed answer says why in its row of {file.name}.", file=sys.stderr)
            return 1
        finally:
            drop_schema()
    rows = finished(file)
    why = problems(questions, rows, model) or (["explanations are not marked yet"] if any(marks.missing(t) for t in texts()) else [])
    if why:
        print(f"No table yet: {len(why)} reasons, the first: {why[0]}.")
        return 0
    text = "\n".join((["Rehearsal on open questions. It counts for nothing."] if args.rehearse else []) + report(questions, rows, saved, marks))
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
