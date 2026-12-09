"""An agent swarm that reads whole reports, against the search (specs/007-search-tuning/swarm.md).

Usage (with the database running):
    python scripts/m8_swarm.py                              # free: the questions, the cost, and the results so far
    python scripts/m8_swarm.py --trial --confirm-cost       # only after the owner's yes (AGENTS.md rule 6)
    python scripts/m8_swarm.py --confirm-cost

The searches run first, then the swarm, one question at a time. Every reply is kept in
data/processed/m8_tune/swarm/replies.jsonl, so nothing is paid for twice. The first error stops the run.
"""
import argparse
import json
import os
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import m8_answers as tool  # noqa: E402
from procrisk import answer, config, db, embed, retrieve, route_scoring  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402

paid = tool.paid
FOLDER = ROOT / "data" / "processed" / "m8_tune" / "swarm"
REPLIES = FOLDER / "replies.jsonl"
CAP = 3.00                                                                # the owner's yes, 4 Dec 2026
SHARES = {"number": 11, "change": 3, "choice": 3, "text": 2, "terms": 1}  # 20 of the 88 questions, in proportion
SEARCHES = {"today": 1.0, "today166": 1.66, "new": 1.0, "new166": 1.66}   # share of today's amount of text
MAIN = "new166"
TRIAL = "C-ni-AAPL"                                                       # a tuning question: a table and two reports
PART, NOTE_TOKENS = 50_000, 3000
AGENT = (
    "You read one part of a company's 10-K report. Another model will answer a question from your notes, and it sees nothing "
    "else of this part. Copy word for word every sentence and table row that helps to answer the question. Write the marker of "
    "its Item first, for example [Item 1A]. Copy a table row together with the heading rows of its table, so that years and units "
    "are clear. Do not answer the question. If nothing in this part helps, reply with the one word NONE."
)


def draw(questions: list) -> list:
    """20 questions, each kind of answer in proportion. The order of the input does not matter."""
    out = []
    for kind, n in SHARES.items():
        of_kind = sorted((q for q in questions if q["answer_kind"] == kind), key=lambda q: q["qid"])
        out += random.Random(f"M8-swarm-{kind}").sample(of_kind, n)
    return out


def parts(text: str, items: list, size: int = PART) -> list[str]:
    """The text in parts of at most `size` characters where possible. A table stays whole, with the 3 lines above it.
    `items` is a sorted list of (start, Item name). Every part starts with the marker of its Item."""
    blocks, at, table = [], 0, False
    for line in text.splitlines(keepends=True):
        item = [name for start, name in items if start <= at][-1:] or ["cover"]
        at += len(line)
        row = " | " in line
        if row and not table:
            above = blocks[-3:]                                           # a title or a unit often stands right above
            if blocks and all(b[0] == item[0] for b in above):
                del blocks[-3:]
                blocks.append([item[0], "".join(b[1] for b in above) + line])
            else:
                blocks.append([item[0], line])
        elif row:
            blocks[-1][1] += line
        else:
            blocks.append([item[0], line])
        table = row
    out, now, used, shown = [], "", 0, None
    for item, block in blocks:
        if used and used + len(block) > size:
            out.append(now)
            now, used, shown = "", 0, None
        if item != shown:
            now, shown = now + f"[Item {item}]\n", item
        now, used = now + block, used + len(block)
    return out + [now]


def is_none(note: str) -> bool:
    """Nothing but the word NONE, or nothing but markers."""
    return re.fullmatch(r"\W*(none)?\W*", re.sub(r"\[Item [^\]]*\]", "", note), re.I) is not None


def note_rows(reports: list, notes: dict) -> list[dict]:
    """The entries the last call reads: one for each report, also when nothing was found in it."""
    rows = []
    for r in reports:
        kept = [n.strip() for n in notes[r["accession"]] if not is_none(n)]
        rows.append({"chunk_id": f"{r['accession']}:notes", "accession_id": r["accession"], "ticker": r["ticker"],
                     "fiscal_year": r["fiscal_year"], "item": "see the markers",
                     "text": "\n\n".join(kept) or "The whole report was read. Nothing in it helps to answer the question."})
    return rows


def cut_off(rows: list) -> list:
    """Questions with a note of an agent that the output limit cut off. The note is used as it is."""
    return [r["qid"].split("|")[0] for r in rows if r["prompt"] == "part/1" and r.get("stop") == "max_tokens"]


def cost(rows: list, version: str, questions: list) -> float:
    """The calls of one version for these questions. The swarm has many calls for each question."""
    names = ("part/1", "lead/1") if version == "swarm" else (f"{version}/1",)
    return sum(r["usd"] for r in rows if r["prompt"] in names and r["qid"].split("|")[0] in questions)


class Test:
    def __init__(self):
        group_a, group_d, vectors, old, corpora, aliases = paid.m8_confirm.load()
        self.questions = {q["qid"]: q for q in draw(group_a + group_d)}
        self.search = paid.Search(list(self.questions.values()), vectors, old, corpora, aliases)
        self.vectors, self.model = vectors, config.model("ANSWER_MODEL")
        self.reports, self.items = {}, {}
        for line in (ROOT / "data" / "processed" / "filings.jsonl").read_text(encoding="utf-8").splitlines():
            if line:
                r = json.loads(line)
                self.reports[r["accession"]] = r
        for c in corpora[0].by_id.values():
            self.items.setdefault(c["accession"], []).append((c["char_start"], c["item"]))

    def reports_of(self, question: str) -> list:
        f = retrieve.extract_filters(question, tool.ALIASES)
        return [r for r in self.reports.values() if (not f.tickers or r["ticker"] in f.tickers)
                and (not f.fiscal_years or r["fiscal_year"] in f.fiscal_years)]

    def agents(self, qid: str, question: str) -> dict:
        """The prompt of every agent, "<question>|<report>|<part>" to text."""
        out = {}
        for r in self.reports_of(question):
            cut = parts(r["text"], sorted(self.items[r["accession"]]))
            for n, text in enumerate(cut):
                out[f"{qid}|{r['accession']}|{n}"] = (f"{r['company']} ({r['ticker']}), fiscal year {r['fiscal_year']}, "
                                                     f"part {n + 1} of {len(cut)}\n\n{text}\n\nQuestion: {question}")
        return out

    def searches(self) -> dict:
        """Version to {question ID: prompt}, for the four searches."""
        s, out = self.search, {v: {} for v in SEARCHES}
        with db.connect(config.db_conninfo()) as conn:
            ranked = {q: retrieve.level2(conn, x["question"], json.dumps([float(n) for n in self.vectors[q]]), 1024, 100, tool.ALIASES,
                                         exact=True)[0] for q, x in self.questions.items()}
        for q, x in self.questions.items():
            for version, share in SEARCHES.items():
                limit = int(s.limit[q] * share)
                if version.startswith("today"):
                    by = {c["chunk_id"]: c for c in ranked[q]}
                    rows = [by[i] for i in lab.fill(by, {i: c["text"] for i, c in by.items()}, limit)]
                else:
                    rows = [s.rows[i] for i in lab.fill_distinct(s.ranked[q], s.rows, limit)]
                out[version][q] = answer.build_prompt(x["question"], rows)
        return out

    def lead(self, qid: str, question: str, run: str) -> str:
        got = paid.replies(REPLIES, self.model, f"part/{run}")
        notes: dict = {}
        for key in self.agents(qid, question):
            notes.setdefault(key.split("|")[1], []).append(got[key])
        return answer.build_prompt(question, note_rows(self.reports_of(question), notes))

    def right(self, version: str) -> dict:
        name = "lead/1" if version == "swarm" else f"{version}/1"
        return {q: tool.right(tool.key_of(self.questions[q], "swarm"), text)
                for q, text in paid.replies(REPLIES, self.model, name).items() if q in self.questions}


def rows_of(file) -> list:
    return paid._lines(file)


def report(t: Test) -> str:
    rows, out = rows_of(REPLIES), []
    got = {v: t.right(v) for v in (*SEARCHES, "swarm")}
    for v, r in got.items():
        out.append(f"{v}: {sum(r.values())} of {len(r)} right, USD {cost(rows, v, list(r)) / max(1, len(r)):.4f} a question"
                   + ("" if len(r) == len(t.questions) else " (not finished)"))
    out.append(f"Notes cut off by the output limit, used as they are: {', '.join(cut_off(rows)) or 'none'}")
    a, b = got[MAIN], got["swarm"]
    if len(a) == len(b) == len(t.questions):
        wins, losses = sum(b[q] and not a[q] for q in b), sum(a[q] and not b[q] for q in b)
        out.append(f"swarm against {MAIN}: won {wins}, lost {losses}, p = {route_scoring.mcnemar(wins, losses):.2g}. "
                   f"Cost ratio {cost(rows, 'swarm', list(b)) / cost(rows, MAIN, list(a)):.0f}")
        out.append("Where they differ (swarm right): " + (", ".join(f"{q} ({b[q]})" for q in b if a[q] != b[q]) or "nowhere"))
    return "\n".join(out)


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--trial", action="store_true", help="one tuning question, to see that the code and the replies have the right form")
    ap.add_argument("--confirm-cost", action="store_true", help="only after the owner's yes on the cost")
    return ap.parse_args(argv)


def run_swarm(t: Test, ask, questions: dict, run: str) -> None:
    for qid, q in questions.items():
        ask(t.agents(qid, q), f"part/{run}", AGENT, NOTE_TOKENS)
        ask({qid: t.lead(qid, q, run)}, f"lead/{run}", answer.SYSTEM, tool.MAX_TOKENS)


def main(argv=None) -> int:
    args = parse_args(argv)
    config.load_env()
    t, code = Test(), 0
    prices = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"]
    if args.trial:
        trial = {TRIAL: paid.Search.tuning().questions[TRIAL]["question"]}
        texts, plan = {}, [(t.agents(q, x), AGENT) for q, x in trial.items()]
    else:
        texts = t.searches()
        plan = [(texts[v], answer.SYSTEM) for v in SEARCHES] + [(t.agents(q, x["question"]), AGENT) for q, x in t.questions.items()]
        print(f"The draw: {', '.join(t.questions)}")
    usd = sum(paid._usd(prices[t.model], (len(p) + len(s)) / 3.73, 100) for prompts, s in plan for p in prompts.values())
    print(f"{sum(len(p) for p, _ in plan)} calls, about USD {usd:.2f} before the last calls of the swarm (3.73 characters a token, 100 output tokens)")
    if args.confirm_cost:
        import boto3
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                                region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        runtime = session.client("bedrock-runtime", config=embed.no_retry_config())

        def ask(prompts, version, system, tokens):
            paid.ask(prompts, t.model, runtime, REPLIES, prices, CAP, version, system, tokens)

        try:
            if not args.trial:
                for v in SEARCHES:
                    ask(texts[v], f"{v}/1", answer.SYSTEM, tool.MAX_TOKENS)
            run_swarm(t, ask, trial if args.trial else {q: x["question"] for q, x in t.questions.items()}, "trial" if args.trial else "1")
        except Exception as e:                                          # noqa: BLE001
            print(f"Stopped: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
            code = 1
    print(report(t))
    print(f"Spent in all: USD {paid.spent(REPLIES):.4f} of {CAP:.2f}")
    return code


if __name__ == "__main__":
    sys.exit(main())
