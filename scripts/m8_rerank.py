"""The re-ranking test (specs/007-search-tuning/rerank.md).

Usage:
    python scripts/m8_rerank.py                                              # free: the cost, and the results so far
    python scripts/m8_rerank.py --model <id> --stage missed --confirm-cost   # only after the owner's yes (AGENTS.md rule 6)
    python scripts/m8_rerank.py --model <id> --stage all --confirm-cost
    python scripts/m8_rerank.py --model <id> --stage confirm --confirm-cost  # the questions of step 1, needs the database

Stage "missed" asks only about the questions the search misses. With fewer than 3 of them won, stop there.
Stage "unusable" asks again about the tuning questions whose reply to the prompt before could not be used.
Every reply is kept in data/processed/m8_tune/rerank/replies.jsonl, so nothing is paid for twice. The cost
limit covers every run and every model in that file. One call per question, and the first error stops the run.
"""
import argparse
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

from botocore.exceptions import ConnectTimeoutError, EndpointConnectionError

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import m8_confirm  # noqa: E402
from procrisk import answer, config, embed, rerank  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402

M8 = ROOT / "data" / "processed" / "m8_tune"
REPLIES = M8 / "rerank" / "replies.jsonl"
MODELS = json.loads((ROOT / "config" / "rerank_models.json").read_text(encoding="utf-8"))["models"]
CAP = 0.50                                                       # the owner's yes, 4 Dec 2026
MAX_UNUSABLE = 0.05


class CapReached(Exception):
    """The next call could pass the cost limit."""


def _lines(file) -> list[dict]:
    file = Path(file)
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line] if file.exists() else []


def replies(file, model: str, prompt: int | str = rerank.PROMPT) -> dict:
    """Question ID to reply text, for the calls of one model and one version of the prompt that arrived."""
    return {r["qid"]: r["text"] for r in _lines(file) if r["model"] == model and r.get("prompt", 1) == prompt and "text" in r}


def unusable(got: dict, pools: dict) -> set:
    return {q for q, text in got.items() if q in pools and rerank.picks(text, len(pools[q])) is None}


def spent(file) -> float:
    return sum(r["usd"] for r in _lines(file))


def _usd(price: dict, tokens_in: float, tokens_out: float) -> float:
    return (tokens_in * price["input_per_million"] + tokens_out * price["output_per_million"]) / 1e6


def connected(call, waits=(), sleep=time.sleep):
    """call(), again after each wait, but only when no connection to AWS was made. Such a call cannot be billed."""
    for seconds in waits:
        try:
            return call()
        except (EndpointConnectionError, ConnectTimeoutError) as e:
            print(f"No connection ({type(e).__name__}), again in {seconds} seconds", file=sys.stderr)
            sleep(seconds)
    return call()


def ask(prompts: dict, model: str, runtime, file, prices: dict, cap: float, version: int | str = rerank.PROMPT,
        system: str = rerank.SYSTEM, max_tokens: int = rerank.MAX_TOKENS, waits=(), sleep=time.sleep) -> None:
    """One call for each question that has no reply yet for this version. A call that fails is counted at its
    highest cost. scripts/m8_answers.py uses it too, with its own instructions and versions, and with waits."""
    file = Path(file)
    file.parent.mkdir(parents=True, exist_ok=True)
    done, used = replies(file, model, version), spent(file)
    for qid, text in prompts.items():
        if qid in done:
            continue
        worst = _usd(prices[model], (len(text) + len(system)) / 2, max_tokens)     # 2 characters a token at worst
        if used + worst > cap:
            raise CapReached(f"the next call could pass USD {cap} (spent {used:.4f})")
        row = {"model": model, "prompt": version, "qid": qid, "usd": worst}
        try:
            got = connected(lambda: answer.call_model(runtime, model, text, max_tokens, system), waits, sleep)   # noqa: B023
            row |= {"text": got["text"], "stop": got["stop_reason"], "input_tokens": got["input_tokens"],
                    "output_tokens": got["output_tokens"], "usd": _usd(prices[model], got["input_tokens"], got["output_tokens"])}
        finally:
            used += row["usd"]
            with open(file, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


def result(base: dict, new: dict, chosen: dict) -> dict:
    """lab.compare(), with the replies that could not be used."""
    unusable = sum(c is None for c in chosen.values())
    return lab.compare({q: base[q] for q in new}, new) | {"unusable": unusable, "valid": unusable <= MAX_UNUSABLE * len(chosen)}


def verdict(base: dict, new: dict, chosen: dict, groups: dict) -> dict:
    """The confirmation: each group and both together, against the same search without re-ranking (rerank.md).
    Missing replies, or more than 5% unusable ones, decide nothing."""
    by = {name: result(base, {q: new[q] for q in qids if q in new}, {}) for name, qids in groups.items()}
    both = result(base, new, chosen)
    complete = all(q in new for qids in groups.values() for q in qids)
    return by | {"all": both, "valid": both["valid"], "complete": complete,
                 "passes": complete and both["valid"] and m8_confirm.gate(by["A"], by["D"])}


def winnable(question: dict, pieces: list[dict], limit: int) -> bool:
    """Could any order of these pieces win the question? Every fact must be in them, and fit the text limit.
    Pieces that are not needed are dropped, the longest first."""
    if not lab.found(question, pieces):
        return False
    for c in sorted(pieces, key=lambda c: -len(c["text"])):
        rest = [p for p in pieces if p is not c]
        if lab.found(question, rest):
            pieces = rest
    return sum(len(p["text"]) for p in pieces) <= limit


class Search:
    """Questions with the ranked list of the fixed setting for each, and what that finds without re-ranking."""

    def __init__(self, questions, vectors, old, corpora, aliases):
        self.rows = {i: c for corpus in corpora for i, c in corpus.by_id.items()}
        self.questions = {q["qid"]: q for q in questions}
        self.ranked, self.limit, self.base = {}, {}, {}
        for qid, q in self.questions.items():
            self.ranked[qid] = lab.merge([c.search(q["question"], vectors[qid], aliases, m8_confirm.SETTING) for c in corpora])
            self.limit[qid] = sum(len(corpora[0].texts[i]) for i in old[qid])
            self.base[qid] = self.found(qid, self.ranked[qid])
        self.pools = {qid: rerank.pool(r, self.rows) for qid, r in self.ranked.items()}

    @classmethod
    def tuning(cls) -> "Search":
        data = [json.loads((M8 / "today" / f"{n}.json").read_text(encoding="utf-8"))
                for n in ("questions", "question_vectors", "old_search")]
        aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
        return cls(*data, [lab.Corpus.read(M8 / v) for v in ("today", *m8_confirm.VERSIONS)], aliases)

    def found(self, qid, ranked):
        return lab.found(self.questions[qid], [self.rows[i] for i in lab.fill_distinct(ranked, self.rows, self.limit[qid])])

    def prompts(self, stage: str) -> dict:
        """The missed questions first. Stage "missed" has no others."""
        order = sorted(self.questions, key=lambda q: bool(self.base[q]))
        return {q: rerank.prompt(self.questions[q]["question"], [self.rows[i] for i in self.pools[q]])
                for q in order if self.base[q] is not None and (stage != "missed" or not self.base[q])}

    def chances(self) -> str:
        """How much re-ranking could win: free, so it is read before any paid run."""
        missed = [q for q, ok in self.base.items() if ok is False]
        can = sum(winnable(self.questions[q], [self.rows[i] for i in self.pools[q]], self.limit[q]) for q in missed)
        return f"Missed without re-ranking: {len(missed)}. Re-ranking could win {can} of them."

    def score(self, got: dict) -> tuple[dict, dict]:
        chosen = {q: rerank.picks(text, len(self.pools[q])) for q, text in got.items()}
        return chosen, {q: self.found(q, rerank.reorder(self.ranked[q], self.pools[q], c)) for q, c in chosen.items()}


def line(name: str, r: dict) -> str:
    return f"{name}: {r['n']} questions, found {r['old']} -> {r['new']}, wins {r['wins']}, losses {r['losses']}, p = {r['p']:.2g}"


def confirm_report(t: Search, model: str, prompt: int, groups: dict) -> str:
    chosen, new = t.score({q: x for q, x in replies(REPLIES, model, prompt).items() if q in t.questions})
    v = verdict(t.base, new, chosen, groups)
    end = "passes" if v["passes"] else "does not pass" if v["valid"] and v["complete"] else "decides nothing (missing or unusable replies)"
    return "\n".join([f"{model}, prompt {prompt}, step 1 questions, against the fixed setting without re-ranking, same text per question:",
                      *[line(n, v[n]) for n in (*groups, "all")], f"replies that could not be used: {v['all']['unusable']}",
                      f"The re-ranker {end}."])


def report(t: Search, model: str, prompt: int) -> str:
    """Counts only: no question text."""
    got = {q: x for q, x in replies(REPLIES, model, prompt).items() if q in t.questions}
    chosen, new = t.score(got)
    r = result(t.base, new, chosen)
    by = defaultdict(lambda: [0, 0])
    for q in new:
        by[t.questions[q]["source"]][0] += bool(new[q] and not t.base[q])
        by[t.questions[q]["source"]][1] += bool(t.base[q] and not new[q])
    out = line(f"{model}, prompt {prompt}", r)
    out += f"\n  replies that could not be used: {r['unusable']}" + ("" if r["valid"] else " (more than 5%: this run is invalid)")
    out += "\n  wins and losses by source: " + "; ".join(f"{s} +{w} -{n}" for s, (w, n) in sorted(by.items()) if w or n)
    return out


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=list(MODELS))
    ap.add_argument("--stage", choices=("missed", "all", "unusable", "confirm"), default="missed")
    ap.add_argument("--confirm-cost", action="store_true", help="only after the owner's yes on the cost")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.confirm_cost and not args.model:
        print("Give --model with --confirm-cost.", file=sys.stderr)
        return 2
    if args.stage == "confirm":
        a, d, *rest = m8_confirm.load()
        t, groups = Search(a + d, *rest), {"A": [q["qid"] for q in a], "D": [q["qid"] for q in d]}
    else:
        t, groups = Search.tuning(), None
    code = 0
    if args.confirm_cost:
        import boto3
        config.load_env()
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                                region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        prompts = t.prompts(args.stage)
        if args.stage == "unusable":
            again = unusable(replies(REPLIES, args.model, rerank.PROMPT - 1), t.pools)
            prompts = {q: p for q, p in prompts.items() if q in again}
        try:
            ask(prompts, args.model, session.client("bedrock-runtime", config=embed.no_retry_config()), REPLIES, MODELS, CAP)
        except Exception as e:                                          # noqa: BLE001
            print(f"Stopped: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
            code = 1
    else:
        for model, price in MODELS.items():
            for stage in ("missed", "all") if not groups else ("all",):
                p = t.prompts(stage)
                usd = sum(_usd(price, (len(x) + len(rerank.SYSTEM)) / 4.1, 500) for x in p.values())     # 500 tokens a reply is a guess
                print(f"{model}, stage {stage}: {len(p)} questions, about USD {usd:.3f}")
    print(t.chances())
    for model in MODELS:
        for prompt in range(1, rerank.PROMPT + 1):
            if any(q in t.questions for q in replies(REPLIES, model, prompt)):
                print(confirm_report(t, model, prompt, groups) if groups else report(t, model, prompt))
    print(f"Spent in all: USD {spent(REPLIES):.4f} of {CAP:.2f}")
    return code


if __name__ == "__main__":
    sys.exit(main())
