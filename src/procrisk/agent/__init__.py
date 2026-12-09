"""Level 3 agentic retrieval (M2). See specs/001-level3-agentic-retrieval/.

FR-011: the system under test sees only the question text.
- `run_level3` is the only entry point. It takes a plain str.
- `level3_call` is the one place that turns a stored question record into a call.
- It reads `qid` and `qtype` for the log, and `question` for the text. It reads nothing else.
- So answer keys, evidence, options, tickers and fiscal years never reach the router, the search or a prompt.
"""
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


def run_level3(question_text: str, deps=None) -> dict:
    """Answer one question from its text alone. `deps` is a graph.Level3Deps (search, model, filings)."""
    if type(question_text) is not str:
        raise TypeError(f"run_level3 takes the question text as a plain str, not {type(question_text).__name__}")
    if not question_text.strip():
        raise ValueError("run_level3 got blank question text")
    if deps is None:
        raise ValueError("run_level3 needs its dependencies (graph.Level3Deps)")
    from procrisk.agent.graph import run_graph   # imported here, so the package loads without LangGraph work
    return run_graph(question_text, deps)


@dataclass(frozen=True)
class Level3Call:
    qid: str
    qtype: str
    result: Any


def level3_call(record: Mapping, deps) -> Level3Call:
    """Run one stored question through Level 3, passing only its text (and the deps) to `run_level3`."""
    qid, qtype, text = record["qid"], record["qtype"], record["question"]
    return Level3Call(qid=qid, qtype=qtype, result=run_level3(text, deps=deps))
