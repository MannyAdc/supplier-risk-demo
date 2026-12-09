"""The final test of the new search on the hidden questions (specs/007-search-tuning/confirm.md, step 2).

Usage (with the database running):
    python scripts/m8_hidden.py --rehearse                              # on the open questions, free, opens nothing
    python scripts/m8_hidden.py --embed-questions --confirm-cost        # after the owner's unseal and yes
    python scripts/m8_hidden.py --out eval/results/<name>.txt           # the text found, once
    python scripts/m8_hidden.py --answers --confirm-cost                # the answers of the three versions, after the owner's yes
    python scripts/m8_hidden.py --answers --out eval/results/<name>.txt # free: the decision, when all answers are saved

Today's search is the real one in Postgres. The 4 new companies are not in the database, so a throwaway schema
(m8_hidden) holds the 40 filings and theirs, and is dropped at the end. The new search is the fixed setting
(scripts/m8_confirm.py). Both send at most 24,000 characters, and today's live search sends its 8 pieces. The hidden
questions load only after the owner's unseal (procrisk.hidden_m8). Nothing printed or written holds a question, a key
or a phrase, except the saved replies in data/processed/ (git-ignored).
"""
import argparse
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import m8_confirm  # noqa: E402
from procrisk import config, db, hidden_m8, retrieve  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402
from procrisk.agent import wiring  # noqa: E402

M8 = ROOT / "data" / "processed" / "m8_tune"
NEW = ROOT / "data" / "processed" / "m8_new"
CACHE = ROOT / "data" / "processed" / "question_vectors.json"
OPEN = ROOT / "eval" / "questions_m8_tune.jsonl"
FREEZE = ROOT / "eval" / "m8_final_test_freeze.json"
REPLIES = ROOT / "data" / "processed" / "m8_hidden" / "replies.jsonl"
SCHEMA, DIMS, K, TEXT = "m8_hidden", 1024, 8, 24_000
VERSIONS = ("today", "today24", "new24")
AGAINST = {"new24": ("today", "today24"), "today24": ("today",)}      # a candidate's answers are compared with these (rule 2)
MIN_MORE, MAX_HARM = 2, 1                                            # confirm.md, rules 1 and 2
CAP = 1.20                                                           # the owner's yes is still needed


def group_of(qid: str) -> str:
    return qid.split("-")[1]


def decisive(qids) -> list:
    """The 40 hidden questions about the 6 companies. The new companies (group N) decide nothing. In a rehearsal, which
    has no group C, the open questions (group T) stand in for them."""
    return [q for q in qids if group_of(q) == "C"] or [q for q in qids if group_of(q) == "T"]


def earned(found: dict) -> list:
    """Candidates that earned their place: each finds at least 2 more questions than the step before it."""
    def more(old, new):
        qids = decisive(found[old])
        return lab.compare({q: found[old][q] for q in qids}, {q: found[new][q] for q in qids})

    out = []
    for old, new in (("today24", "new24"), ("today", "today24")):
        r = more(old, new)
        if r["wins"] - r["losses"] >= MIN_MORE:
            out.append(new)
    return out


def harmless(r: dict) -> bool:
    """Rule 2: the answers lose at most 1 more question than they win."""
    return r["losses"] - r["wins"] <= MAX_HARM


def decide(found: dict, passes) -> str:
    """The first candidate that earned its place and passes the answer check. `passes` takes a candidate's name."""
    return next((c for c in earned(found) if passes(c)), "today")


def open_questions() -> list[dict]:
    with open(OPEN, encoding="utf-8") as f:
        return [{**q, "qid": q["id"], "tickers": [q["ticker"]]} for q in map(json.loads, f) if q]


def aliases() -> dict:
    out = dict(json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"])
    for c in json.loads((ROOT / "config" / "m8_new_companies.json").read_text(encoding="utf-8"))["companies"]:
        out[c["ticker"]] = c["aliases"]
    return out


def prepare_schema(conn) -> int:
    """A throwaway schema with the 40 filings and the new companies' filings, today's pieces and vectors."""
    conn.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
    conn.execute(f"CREATE SCHEMA {SCHEMA}")
    conn.execute(f"SET search_path TO {SCHEMA}, public")
    db.apply_schema(conn)
    cols = ", ".join(db.FILING_COLS)
    conn.execute(f"INSERT INTO {SCHEMA}.filings ({cols}) SELECT {cols} FROM public.filings")
    cc = ", ".join(db.CHUNK_COLS)
    conn.execute(f"INSERT INTO {SCHEMA}.chunks ({cc}, emb_{DIMS}) SELECT {cc}, emb_{DIMS} FROM public.chunks")
    with open(NEW / "filings.jsonl", encoding="utf-8") as f:
        db._upsert(conn, "filings", db.FILING_COLS, "accession", (json.loads(line) for line in f), False)
    corpus = lab.Corpus.read(M8 / "today_new")
    rows = [(c["chunk_id"], *[c[k] for k in db.CHUNK_COLS[1:]]) for c in corpus.by_id.values()]
    with conn.cursor() as cur:
        cur.executemany(f"INSERT INTO {SCHEMA}.chunks ({cc}, emb_{DIMS}) VALUES ({', '.join(['%s'] * len(db.CHUNK_COLS))}, %s::vector)",
                        [(*r, "[" + ",".join(map(str, corpus.vectors[r[0]])) + "]") for r in rows])
    conn.commit()
    return len(rows)


def committed(root, file: str) -> bool:
    """Is the file in git, as it is now? So a change after the first run shows in the history."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=root, capture_output=True).returncode == 0
    return git("cat-file", "-e", f"HEAD:{file}") and git("diff", "--quiet", "HEAD", "--", file)


def database_hash(conn) -> str:
    """Of the reports and pieces that today's search reads in Postgres, with their vectors."""
    out = []
    for table, cols, key in (("filings", db.FILING_COLS, "accession"), ("chunks", [*db.CHUNK_COLS, f"emb_{DIMS}"], "chunk_id")):
        row = ", ".join(f"coalesce({c}::text, '')" for c in cols)
        out.append(conn.execute(f"SELECT md5(string_agg(md5(concat_ws('|', {row})), '' ORDER BY {key})) FROM public.{table}").fetchone()[0])
    return "/".join(out)


def same_database(conn) -> None:
    if database_hash(conn) != json.loads(FREEZE.read_text(encoding="utf-8"))["database"]:
        raise SystemExit("Stopped: the database is not the one that was frozen (scripts/m8_freeze.py).")


def search(questions, cache) -> dict:
    """Version to {question ID: the pieces that reach the answer model}."""
    names = aliases()
    keys = {q["qid"]: wiring.vector_key(DIMS, q["question"]) for q in questions}
    if any(k not in cache for k in keys.values()):
        raise SystemExit("question vectors are missing: run --embed-questions first")
    with db.connect(config.db_conninfo()) as conn:
        same_database(conn)
        try:
            n = prepare_schema(conn)
            ranked = {q["qid"]: retrieve.level2(conn, q["question"], cache[keys[q["qid"]]], DIMS, 100, names, exact=True)[0] for q in questions}
        finally:
            conn.rollback()
            conn.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
            conn.commit()
    print(f"today's search is ready: 40 filings and {n:,} pieces of 8 new ones")
    today = lab.Corpus.read(M8 / "today", M8 / "today_new")
    corpora = [today] + [lab.Corpus.read(*[M8 / f"{v}{s}" for s in ("", "_confirm", "_new")]) for v in m8_confirm.VERSIONS]
    pieces = {i: c for corpus in corpora for i, c in corpus.by_id.items()}
    out: dict = {v: {} for v in VERSIONS}
    for q in questions:
        rows = {c["chunk_id"]: c for c in ranked[q["qid"]]}
        out["today"][q["qid"]] = list(rows.values())[:K]
        out["today24"][q["qid"]] = [rows[i] for i in lab.fill(rows, {i: c["text"] for i, c in rows.items()}, TEXT)]
        vector = json.loads(cache[keys[q["qid"]]])
        best = lab.merge([c.search(q["question"], vector, names, m8_confirm.SETTING) for c in corpora])
        out["new24"][q["qid"]] = [pieces[i] for i in lab.fill_distinct(best, pieces, TEXT)]
    return out


def found_in(questions, sent) -> dict:
    """Version to {question ID: is the text of every fact in its pieces?}"""
    return {v: {q["qid"]: lab.found(q, sent[v][q["qid"]]) for q in questions} for v in VERSIONS}


def summary(questions, found) -> list[str]:
    lines = []
    for g in sorted({group_of(q["qid"]) for q in questions}):
        ids = [q["qid"] for q in questions if group_of(q["qid"]) == g]
        kinds = defaultdict(lambda: [0] * 4)
        for q in questions:
            if q["qid"] in ids:
                k = kinds[q["answer_kind"]]
                for n, v in enumerate(VERSIONS):
                    k[n] += bool(found[v][q["qid"]])
                k[3] += 1
        lines.append(f"{g}: text found " + ", ".join(f"{v} {sum(bool(found[v][i]) for i in ids)}" for v in VERSIONS) + f" of {len(ids)}. By kind: "
                     + "; ".join(f"{k} {a}, {b}, {c} of {n}" for k, (a, b, c, n) in sorted(kinds.items())))
        for old, new in (("today", "today24"), ("today24", "new24")):
            r = lab.compare({i: found[old][i] for i in ids}, {i: found[new][i] for i in ids})
            lines.append(f"  {new} against {old}: won {r['wins']}, lost {r['losses']}, p = {r['p']:.2g}")
    return lines


def embed_questions(questions, cache) -> int:
    """The questions that have no vector yet, through the same paid embedder as the pieces (AGENTS.md rule 6)."""
    from procrisk import embed
    import boto3
    import os
    session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"), region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
    embedder = embed.TitanEmbedder(session.client("bedrock-runtime", config=embed.no_retry_config()), config.model("EMBED_MODEL"))
    used = 0
    try:
        for q in questions:
            key = wiring.vector_key(DIMS, q["question"])
            if key not in cache:
                vector, tokens = embedder.embed(q["question"], DIMS)
                cache[key], used = embed.vector_literal(vector), used + tokens
    finally:
        CACHE.write_text(json.dumps(cache), encoding="utf-8")
    return used


def answer_stage(questions, sent, found, file, confirm: bool, out=None) -> int:
    """The answers of the three versions, with repeats where two of them differ, and the decision. Counts go to `out`.
    The limit covers every replies file in the folder, so a rehearsal counts too. No result is printed before every answer
    and mark is there, so nobody can choose anything after seeing a part of it."""
    import boto3
    import os
    import m8_answers as tool
    import m8_grader as marker
    from procrisk import answer, embed
    paid = tool.paid
    prices = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"]
    model = config.model("ANSWER_MODEL")
    keys = {q["qid"]: tool.key_of({**q, "qid": q["qid"]}, "m8") for q in questions}
    prompts = {v: {q: answer.build_prompt(keys[q]["question"], rows) for q, rows in sent[v].items()} for v in VERSIONS}
    tool.check_texts(file.with_suffix(".texts.json"), prompts)
    marks = marker.Marks(keys, file.with_name(f"{file.stem}_grades.jsonl"))
    lines: list[str] = []
    say = lines.append

    def room(f):
        return CAP - sum(paid.spent(x) for x in f.parent.glob("*.jsonl") if x != f)

    def replies(run):
        return [paid.replies(file, model, f"{v}/{run}") for v in VERSIONS]

    def quality():
        """Of the first run only, so that the repeats cannot change which questions count."""
        return marks.quality(replies(1), decisive(keys))

    def right(version, run=1):
        """Question ID to right or wrong. Explanations count only while the graders are usable. One that the graders leave
        open is left out of the first run, and is None in the repeat, so it is neither a win nor a loss."""
        got = paid.replies(file, model, f"{version}/{run}")
        out = {q: tool.right_or_stated(keys[q], text) for q, text in got.items() if tool.markable(keys[q])}
        if quality()["usable"]:
            out |= {q: v for q, v in marks.verdicts(got).items() if run > 1 or v is not None}
        return out

    def pairs():
        return [("today", "today24"), ("today", "new24"), ("today24", "new24")]

    def plan(run):
        if run == 1:
            return {v: list(keys) for v in VERSIONS}
        again: dict = {}
        for a, b in pairs():
            for q in tool.differing(right(a), right(b)):
                again.setdefault(a, []).append(q)
                again.setdefault(b, []).append(q)
        return {v: list(dict.fromkeys(qs)) for v, qs in again.items()}

    new = [p for v in VERSIONS for q, p in prompts[v].items() if q not in paid.replies(file, model, f"{v}/1")]
    usd = sum(paid._usd(prices[model], (len(p) + len(answer.SYSTEM)) / 3.77, 160) for p in new)
    print(f"{len(new)} calls, about USD {usd:.2f}, plus the repeats and about USD 0.02 for the graders (3.77 characters a token and 160 output tokens, "
          "from saved logs)")
    if confirm:
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"), region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
        try:
            for run in (1, 2):
                for v, qids in plan(run).items():
                    paid.ask({q: prompts[v][q] for q in qids}, model, runtime, file, prices, room(file), f"{v}/{run}", answer.SYSTEM,
                             tool.MAX_TOKENS)
                marks.ask(replies(run), runtime, room(marks.file))          # graded before the repeats are chosen
        except Exception as e:                                          # noqa: BLE001
            print(f"Stopped: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
            return 1
    complete = all(len(got) == len(keys) and not marks.missing(got) for got in replies(1))
    answered = {v: right(v) for v in VERSIONS}
    explained = {v: {q: x for q, x in marks.verdicts(got).items() if x is not None} for v, got in zip(VERSIONS, replies(1))}
    scored = {v: {q: x for q, x in answered[v].items() if q not in marks.questions} for v in VERSIONS}
    for g in sorted({group_of(q) for q in keys}):
        for what, by in (("answers", scored), ("explanations", explained)):      # each on the questions that all three versions have
            same = [q for q in keys if group_of(q) == g and all(q in by[v] for v in VERSIONS)]
            if what == "answers" or any(group_of(q) == g for q in marks.questions):
                say(f"{g}: {what} right " + ", ".join(f"{v} {sum(by[v][q] for q in same)}" for v in VERSIONS) + f" of {len(same)}")
    q = quality()
    say(f"Explanations {'count' if q['usable'] else 'decide nothing'}: {q['answers']} different answers marked by both graders, "
        f"{q['undecided']} replies could not be read, the graders disagree on {q['apart']} answers")

    def check(old, new):
        qids = [q for q in decisive(keys) if q in answered[old] and q in answered[new]]
        return tool.settled({q: answered[old][q] for q in qids}, {q: answered[new][q] for q in qids}, right(old, 2), right(new, 2))

    results = {(a, b): check(a, b) for a, b in pairs()}
    for (a, b), r in results.items():
        say(f"{b} against {a}: won {r['wins']}, lost {r['losses']} (both runs), p = {r['p']:.2g}")
    say("Rule 1, earned: " + (", ".join(earned(found)) or "none"))
    say("The search for the product: " + decide(found, lambda c: all(harmless(results[o, c]) for o in AGAINST[c])))
    spent = f"Spent in all: USD {CAP - room(file) + paid.spent(file):.4f} of {CAP:.2f}"
    if not complete or any(r["open"] for r in results.values()):
        print(f"No decision yet: answers or marks are missing. Run it again with --confirm-cost.\n{spent}")
        return 0
    text = "\n".join([*lines, spent])
    print(text)
    if out:
        Path(out).write_text(text + "\n", encoding="utf-8")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rehearse", action="store_true", help="the open questions instead of the hidden ones")
    ap.add_argument("--embed-questions", action="store_true", help="with --confirm-cost: the question vectors only")
    ap.add_argument("--answers", action="store_true", help="the answers and the decision, paid only with --confirm-cost")
    ap.add_argument("--confirm-cost", action="store_true")
    ap.add_argument("--out", help="result file, never overwritten")
    args = ap.parse_args(argv)
    config.load_env()
    if not args.rehearse and (ROOT / hidden_m8.KEYS).exists() and not committed(ROOT, hidden_m8.KEYS):
        print(f"Stopped: commit {hidden_m8.KEYS} first. The keys must not change after a result is known.", file=sys.stderr)
        return 2
    questions = open_questions() if args.rehearse else hidden_m8.final(ROOT)
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    if args.embed_questions:
        if not args.confirm_cost:
            print("Give --confirm-cost, after the owner's yes.", file=sys.stderr)
            return 2
        print(f"{embed_questions(questions, cache):,} tokens used for {len(questions)} questions")
        return 0
    if not args.rehearse and not args.out and not args.answers:
        print("Give --out, the result file, or --answers.", file=sys.stderr)
        return 2
    if args.out and Path(args.out).exists():
        print(f"Stopped: {args.out} exists. The test runs once.", file=sys.stderr)
        return 2
    sent = search(questions, cache)
    found = found_in(questions, sent)
    if args.answers:
        if args.rehearse:
            print("Rehearsal on the open questions: its decision counts for nothing.")
        file = REPLIES.with_name("rehearsal.jsonl") if args.rehearse else REPLIES
        return answer_stage(questions, sent, found, file, args.confirm_cost, args.out)
    lines = [f"Rehearsal on the {len(questions)} open questions." if args.rehearse else "The final test on the hidden questions (confirm.md, step 2)."]
    lines += summary(questions, found)
    if not args.rehearse:
        lines.append("Rule 1, earned: " + (", ".join(earned(found)) or "none: today's search stays") + ". The answers decide next.")
    text = "\n".join(lines)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
