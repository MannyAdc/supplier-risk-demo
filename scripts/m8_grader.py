"""The test of the explanation graders on answers with known marks (specs/007-search-tuning/grader.md). No database.

Usage:
    python scripts/m8_grader.py                     # free: the cost, and the results so far
    python scripts/m8_grader.py --confirm-cost      # only after the owner's yes (AGENTS.md rule 6)

It marks eval/explain_check.jsonl, and eval/explain_real.jsonl once it exists (real answers to the open questions, marked
by readers), with both models. Every reply is kept in data/processed/m8_tune/grader/replies.jsonl, so nothing is paid for
twice. The first error stops the run. Both rules for "right" are shown, and grader.md says how one is chosen.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import m8_rerank as paid  # noqa: E402
from procrisk import answer, config, embed  # noqa: E402
from procrisk import explain_grader as grader  # noqa: E402

REPLIES = ROOT / "data" / "processed" / "m8_tune" / "grader" / "replies.jsonl"
REHEARSAL = ROOT / "data" / "processed" / "m8_hidden" / "rehearsal.jsonl"   # answers to the open questions (m8_hidden.py --rehearse)
MODELS = paid.MODELS                                                      # both prices and names, config/rerank_models.json
CAP = 0.50
MAX_UNDECIDED, MAX_APART = 0.05, 0.2                                       # grader.md, "In the final test"
OUTPUT = 300                                                               # output tokens guessed for the cost, both models reason a little


def lines(file) -> list:
    return [json.loads(x) for x in Path(file).read_text(encoding="utf-8").splitlines() if x] if Path(file).exists() else []


def keys() -> dict:
    return {q["id"]: q for q in lines(ROOT / "eval" / "questions_m8_tune.jsonl") if q["answer_kind"] == "explain"}


def check_rows() -> list:
    return lines(ROOT / "eval" / "explain_check.jsonl") + lines(ROOT / "eval" / "explain_real.jsonl")


def distinct_answers(got: dict, qids) -> list:
    """The answers of all search versions to the explanations, each text once. Sorted by a hash, so the order and the ID do
    not show the version. `got` is version to {question ID: reply text}."""
    texts = {(q, str(reply["answer"]).strip()) for by in got.values() for q, text in by.items() if q in qids
             for reply in [answer.parse_reply(text)] if grader.free_marks(reply, 1) is None}
    ranked = sorted(texts, key=lambda x: (x[0], hashlib.sha256(x[1].encode()).hexdigest()))
    count: dict = {}
    out = []
    for q, text in ranked:
        count[q] = count.get(q, 0) + 1
        out.append({"id": f"R-{q[-2:]}-{count[q]}", "qid": q, "answer": text})
    return out


def sheet(rows: list, questions: dict) -> str:
    """What a reader gets to mark the real answers by hand: no version, no marks."""
    out = []
    for q in dict.fromkeys(r["qid"] for r in rows):
        out += [f"## {questions[q]['question']}", *(f"{n}. {f}" for n, f in enumerate(questions[q]["answer"], start=1)), ""]
        out += [f"**{r['id']}**: {r['answer']}\n" for r in rows if r["qid"] == q]
    return "\n".join(out)


def prompts(rows: list, questions: dict) -> dict:
    return {r["id"]: grader.grader_prompt(questions[r["qid"]]["question"], questions[r["qid"]]["answer"], r["answer"])[1] for r in rows}


def marks(rows: list, questions: dict, model: str) -> dict:
    """Answer ID to marks (None when undecided), for the replies that arrived."""
    got = paid.replies(REPLIES, model, f"grade/{grader.PROMPT}")
    return {r["id"]: grader.parse_marks(got[r["id"]], len(questions[r["qid"]]["answer"])) for r in rows if r["id"] in got}


class Marks:
    """Both models' verdicts on the explanations in the answers of the final test. Each different answer is marked once."""

    def __init__(self, questions: dict, file):
        self.questions = {q: k for q, k in questions.items() if k["answer_kind"] == "explain"}
        self.file, self.version = Path(file), f"grade/{grader.PROMPT}"

    def _read(self, got: dict) -> dict:
        """Question ID to (answer ID, answer), or to None when the answer is wrong without a call."""
        out = {}
        for q, text in got.items():
            if q in self.questions:
                reply = answer.parse_reply(text)
                says = None if grader.free_marks(reply, 1) is not None else str(reply["answer"]).strip()
                out[q] = says if says is None else (f"{q}/{hashlib.sha256(says.encode()).hexdigest()[:12]}", says)
        return out

    def _both(self, got: dict) -> dict:
        """Question ID to the two models' marks, for answers that both models have read."""
        replies = [paid.replies(self.file, m, self.version) for m in MODELS]
        return {q: [grader.parse_marks(r[x[0]], len(self.questions[q]["answer"])) for r in replies]
                for q, x in self._read(got).items() if x and all(x[0] in r for r in replies)}

    def ask(self, gots: list, runtime, cap: float) -> None:
        asked = {x[0]: grader.grader_prompt(self.questions[q]["question"], self.questions[q]["answer"], x[1])[1]
                 for got in gots for q, x in self._read(got).items() if x}
        for model in MODELS:
            paid.ask(asked, model, runtime, self.file, MODELS, cap, self.version, grader.SYSTEM, grader.MAX_TOKENS)

    def verdicts(self, got: dict) -> dict:
        """Question ID to right, wrong, or None when the models disagree or a reply cannot be read. Answers that are not
        marked yet are left out."""
        both = self._both(got)
        return {q: False if x is None else grader.agreed(*both[q], grader.RULE) for q, x in self._read(got).items() if x is None or q in both}

    def missing(self, got: dict) -> bool:
        """Is an explanation among these replies not marked by both models yet?"""
        return bool({q for q in got if q in self.questions} - set(self.verdicts(got)))

    def quality(self, gots: list, qids) -> dict:
        """How often the graders could not be read, and how often they disagree, over the different answers to `qids`.
        `usable` is False when explanations must decide nothing (grader.md)."""
        pairs = {}
        for got in gots:
            read = self._read(got)
            pairs |= {read[q][0]: marks for q, marks in self._both(got).items() if q in qids}
        undecided = sum(m is None for marks in pairs.values() for m in marks)
        apart = sum(None not in marks and grader.agreed(*marks, grader.RULE) is None for marks in pairs.values())
        return {"answers": len(pairs), "undecided": undecided, "apart": apart,
                "usable": undecided <= MAX_UNDECIDED * 2 * len(pairs) and apart <= MAX_APART * len(pairs)}


def report(rows: list, questions: dict) -> str:
    out = []
    for model in MODELS:
        got = marks(rows, questions, model)
        if len(got) < len(rows):
            out.append(f"{model}: {len(got)} of {len(rows)} answers marked, not finished")
            continue
        undecided = sum(m is None for m in got.values())
        for rule in ("every", "half"):
            by = grader.score(rows, got, rule)
            out.append(f"{model}, right means {rule} fact: " + ", ".join(f"{g} {a} of {n}" for g, (a, n) in by.items())
                       + f". Undecided {undecided}. {'Passes' if grader.passes(rows, got, rule) else 'Does not pass'}")
    return "\n".join(out)


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirm-cost", action="store_true", help="only after the owner's yes on the cost")
    ap.add_argument("--sheet", help="free: write the real answers of the rehearsal to this folder, for the readers who mark them")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    config.load_env()
    rows, questions, code = check_rows(), keys(), 0
    if args.sheet:
        model = config.model("ANSWER_MODEL")
        real = distinct_answers({v: paid.replies(REHEARSAL, model, f"{v}/1") for v in ("today", "today24", "new24")}, questions)
        folder = Path(args.sheet)
        (folder / "real_sheet.md").write_text(sheet(real, questions), encoding="utf-8")
        (folder / "real_answers.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in real), encoding="utf-8")
        print(f"{len(real)} different answers to {len(questions)} questions written")
        return 0
    asked = prompts(rows, questions)
    usd = sum(paid._usd(price, (len(p) + len(grader.SYSTEM)) / 4, OUTPUT) for price in MODELS.values() for p in asked.values())
    print(f"{len(rows)} answers, {len(MODELS)} models: {len(rows) * len(MODELS)} calls, about USD {usd:.3f}")
    if args.confirm_cost:
        import boto3
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                                region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
        try:
            for model in MODELS:
                paid.ask(asked, model, runtime, REPLIES, MODELS, CAP, f"grade/{grader.PROMPT}", grader.SYSTEM, grader.MAX_TOKENS)
        except Exception as e:                                          # noqa: BLE001
            print(f"Stopped: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
            code = 1
    print(report(rows, questions))
    print(f"Spent in all: USD {paid.spent(REPLIES):.4f} of {CAP:.2f}")
    return code


if __name__ == "__main__":
    sys.exit(main())
