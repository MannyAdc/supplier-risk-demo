"""The paid test of the answers on the tuning questions (specs/007-search-tuning/answers.md). No database.

Usage:
    python scripts/m8_answers.py                              # free: the cost of the next step, and the results so far
    python scripts/m8_answers.py --step 1 --confirm-cost      # only after the owner's yes (AGENTS.md rule 6)

Steps: 1 today's search and the new one, 2 more text where it can win, 3 the smallest amount left on the other
questions, 4 the questions where two versions differ, once more. Every reply is kept in
data/processed/m8_tune/answers/replies.jsonl, so nothing is paid for twice. The first error stops the run, except
that a call that never reached AWS is tried up to 3 more times (the owner's yes, 4 Dec 2026).
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import m8_confirm  # noqa: E402
import m8_rerank as paid  # noqa: E402
import score_answers  # noqa: E402
from procrisk import answer, config, embed, evaluate, route_scoring, testset  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402

REPLIES = ROOT / "data" / "processed" / "m8_tune" / "answers" / "replies.jsonl"
VERSIONS = {"today": None, "new": 1.0, "new116": 1.16, "new166": 1.66}     # share of today's amount of text
CAP = 1.60
WAITS = (5, 20, 60)                                                       # seconds, only when no connection was made
MIN_NET = 3                                                               # the tuning rule of plan.md
MAX_TOKENS = 800                                                          # as in the product
ALIASES = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]


def key_of(key: dict, source: str) -> dict:
    return {**key, "qid": key.get("qid") or key["id"], "source": source}


def markable(key: dict) -> bool:
    """Explanations, and free-text choices of the M5 and M6 sets, need an AI grader."""
    return key["answer_kind"] != "explain" and not (key["answer_kind"] == "choice" and key["source"] in ("m5", "m6"))


def right(key: dict, text: str) -> bool:
    return bool(score_answers.correct(key, answer.parse_reply(text), ALIASES))


SCALE = {"thousand": 1e3, "million": 1e6, "billion": 1e9}
NUMBER = re.compile(r"(?<![\w.,-])(\d[\d,]*(?:\.\d+)?)(?![\w-]|[.,]\d)\s*(thousand|million|billion)?", re.I)   # not "10-K" or "Q3"
YEAR = re.compile(r"(19|20)\d\d")


def right_or_stated(key: dict, text: str) -> bool:
    """right(), or a right number that stands only in the answer's text, with the value field left empty. For the final
    test (confirm.md). The scorer stays as it is, because its file is frozen."""
    if right(key, text):
        return True
    reply = answer.parse_reply(text)
    if key["answer_kind"] != "number" or reply.get("format_error") or reply.get("refused"):
        return False
    plain = [key["answer"], *(key.get("alternatives") or [])]
    value = evaluate.parse_number(reply.get("value"))
    if value is not None:                                                  # 4.5 for "in billions" is right, as 4,500,000,000 is
        return score_answers.unit_scale(key["question"]) != 1.0 and any(evaluate.number_correct(value, k) for k in plain)
    numbers = [float(n.replace(",", "")) * SCALE.get(unit.lower(), 1.0) for n, unit in NUMBER.findall(str(reply.get("answer") or ""))
               if not YEAR.fullmatch(n)]
    return any(evaluate.number_correct(n, k) for n in numbers for k in score_answers._scaled(key, plain))


def differing(old: dict, new: dict) -> list:
    return [q for q in old if q in new and old[q] != new[q]]


def settled(old: dict, new: dict, old2: dict, new2: dict) -> dict:
    """Wins and losses that both runs show. A difference without a repeat is "open"."""
    out = {"n": len(old), "wins": 0, "losses": 0, "open": 0}
    for q in differing(old, new):
        if q not in old2 or q not in new2:
            out["open"] += 1
        elif old[q] == old2[q] and new[q] == new2[q]:
            out["wins" if new[q] else "losses"] += 1
    return out | {"p": route_scoring.mcnemar(out["wins"], out["losses"])}


def can_win(found: dict, version: str) -> list:
    """Questions whose text only the version with more text sends."""
    return [q for q, ok in found[version].items() if ok and not found["new"][q]]


def gain(questions: list, new: dict, got: dict) -> int | None:
    """How many more of these questions are right than with `new`. None while replies are missing."""
    return None if any(q not in got for q in questions) else sum(got[q] - new.get(q, False) for q in questions)


def gain_line(version: str, questions: list, new: dict, got: dict) -> str:
    n = gain(questions, new, got)
    return (f"{version}: {len(questions)} questions where only it sends the needed text, "
            + (f"{n} more right than `new`" if n is not None else "not finished"))


def check_texts(file, prompts: dict) -> None:
    """Stop when a version now sends another text than the one its saved replies were paid for."""
    file = Path(file)
    now = {v: hashlib.sha256(json.dumps([answer.SYSTEM, p], sort_keys=True).encode()).hexdigest() for v, p in prompts.items()}
    saved = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    changed = [v for v in now if saved.get(v, now[v]) != now[v]]
    if changed:
        raise SystemExit(f"Stopped: the text of {', '.join(changed)} changed, so the saved replies do not belong to it.")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(saved | now, indent=1), encoding="utf-8")


def more_text_passes(r: dict) -> bool:
    return r["wins"] - r["losses"] >= MIN_NET


class Test:
    def __init__(self):
        search = paid.Search.tuning()
        old = json.loads((paid.M8 / "today" / "old_search.json").read_text(encoding="utf-8"))
        keys = {}
        for name, source in ((False, "draft"), ("m5", "m5"), ("m6", "m6")):
            keys |= {q["qid"]: key_of(q, source) for q in testset.questions(name, ROOT)}
        with open(ROOT / "eval" / "questions_m8_tune.jsonl", encoding="utf-8") as f:
            keys |= {q["id"]: key_of(q, "m8") for q in map(json.loads, f)}
        kept = {q["qid"] for q in m8_confirm.one_per_key([q for q in search.questions.values() if q.get("evidence")])}
        self.keys = {q: keys[q] for q, x in search.questions.items() if markable(keys[q]) and ("needs" in x or q in kept)}
        self.sent = {v: {} for v in VERSIONS}
        for q in self.keys:
            self.sent["today"][q] = [search.rows[i] for i in old[q]]
            for v, share in list(VERSIONS.items())[1:]:
                ids = lab.fill_distinct(search.ranked[q], search.rows, int(search.limit[q] * share))
                self.sent[v][q] = [search.rows[i] for i in ids]
        self.found = {v: {q: bool(lab.found(search.questions[q], rows)) for q, rows in by.items()} for v, by in self.sent.items()}
        self.model = config.model("ANSWER_MODEL")

    def prompts(self, version: str, questions) -> dict:
        return {q: answer.build_prompt(self.keys[q]["question"], self.sent[version][q]) for q in questions}

    def answers(self, version: str, run: int = 1) -> dict:
        """Question ID to right or wrong, for the replies that arrived."""
        return {q: right(self.keys[q], text) for q, text in paid.replies(REPLIES, self.model, f"{version}/{run}").items()}

    def amount(self) -> str | None:
        """The smallest amount with at least 3 more right answers than `new`, on the questions only it can win."""
        new = self.answers("new")
        for v in ("new116", "new166"):
            if (gain(can_win(self.found, v), new, self.answers(v)) or 0) >= MIN_NET:
                return v
        return None

    def plan(self, step: int) -> list[tuple[str, int, list]]:
        """(version, run, questions) for one step."""
        everything = list(self.keys)
        if step == 1:
            return [("today", 1, everything), ("new", 1, everything)]
        if step == 2:
            return [(v, 1, can_win(self.found, v)) for v in ("new116", "new166")]
        amount = self.amount()
        if step == 3:
            return [(amount, 1, everything)] if amount else []
        pairs = [("today", "new")] + ([("new", amount)] if amount else [])
        again: dict = {}
        for a, b in pairs:
            for q in differing(self.answers(a), self.answers(b)):
                again.setdefault(a, []).append(q)
                again.setdefault(b, []).append(q)
        return [(v, 2, list(dict.fromkeys(qs))) for v, qs in again.items()]

    def report(self) -> str:
        """Counts only: no question text."""
        out = []
        for v in VERSIONS:
            got = self.answers(v)
            if len(got) == len(self.keys):
                with_text = [q for q in got if self.found[v][q]]
                out.append(f"{v}: {sum(got.values())} of {len(got)} right. Needed text sent: {sum(got[q] for q in with_text)} of "
                           f"{len(with_text)}. Not sent: {sum(got[q] for q in got if q not in with_text)} of {len(got) - len(with_text)}")
        out += [gain_line(v, can_win(self.found, v), self.answers("new"), self.answers(v)) for v in ("new116", "new166") if self.answers(v)]
        amount = self.amount()
        for a, b in [("today", "new")] + ([("new", amount)] if amount else []):
            x, y = self.answers(a), self.answers(b)
            if len(x) == len(y) == len(self.keys):
                r = settled(x, y, self.answers(a, 2), self.answers(b, 2))
                out.append(f"{a} against {b}: {b} won {r['wins']} and lost {r['losses']} (both runs), p = {r['p']:.2g}"
                           + (f", {r['open']} differences not repeated yet" if r["open"] else ""))
                if a == "new" and not r["open"]:
                    out.append(f"{b} " + ("passes" if more_text_passes(r) else "does not pass") + " the rule for more text")
        return "\n".join(out) or "no complete results yet"


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", type=int, choices=(1, 2, 3, 4), default=1)
    ap.add_argument("--confirm-cost", action="store_true", help="only after the owner's yes on the cost")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    config.load_env()
    t, code = Test(), 0
    check_texts(REPLIES.with_name("texts.json"), {v: t.prompts(v, t.keys) for v in VERSIONS})
    prices = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"]
    plan, usd, calls = t.plan(args.step), 0.0, 0
    for version, run, questions in plan:
        done = paid.replies(REPLIES, t.model, f"{version}/{run}")
        new = t.prompts(version, [q for q in questions if q not in done])
        calls += len(new)
        usd += sum(paid._usd(prices[t.model], (len(p) + len(answer.SYSTEM)) / 3.77, 160) for p in new.values())
    print(f"Step {args.step}: {calls} calls, about USD {usd:.2f} (3.77 characters a token and 160 output tokens, from saved logs)")
    if args.confirm_cost:
        import boto3
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                                region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
        try:
            for version, run, questions in plan:
                paid.ask(t.prompts(version, questions), t.model, runtime, REPLIES, prices, CAP, f"{version}/{run}", answer.SYSTEM,
                         MAX_TOKENS, WAITS)
        except Exception as e:                                          # noqa: BLE001
            print(f"Stopped: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
            code = 1
    print(t.report())
    print(f"Spent in all: USD {paid.spent(REPLIES):.4f} of {CAP:.2f}")
    return code


if __name__ == "__main__":
    sys.exit(main())
