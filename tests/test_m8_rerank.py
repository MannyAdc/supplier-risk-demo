"""The re-ranking test (specs/007-search-tuning/rerank.md). Made-up data, no database and no AWS call."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import rerank  # noqa: E402


def _tool():
    spec = importlib.util.spec_from_file_location("m8_rerank", ROOT / "scripts" / "m8_rerank.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def piece(i, text="Some text of a report.", start=None):
    start = i * 1000 if start is None else start
    return {"chunk_id": f"p{i}", "accession": "a", "ticker": "AAA", "fiscal_year": 2025, "item": "7",
            "char_start": start, "char_end": start + len(text), "text": text}


ROWS = {f"p{i}": piece(i) for i in range(40)}


def test_the_pool_is_the_first_25_pieces_without_repeated_text():
    rows = ROWS | {"copy": piece(0) | {"chunk_id": "copy"}}
    pool = rerank.pool(["p0", "copy"] + [f"p{i}" for i in range(1, 40)], rows)
    assert len(pool) == 25 and "copy" not in pool and pool[0] == "p0"


def test_the_prompt_numbers_every_piece_and_shows_its_company_year_and_item():
    text = rerank.prompt("What did it earn?", [piece(0), piece(1, "Other text.")])
    assert "[1] AAA, fiscal year 2025, Item 7" in text and "[2]" in text
    assert "Other text." in text and "Question: What did it earn?" in text


def test_the_last_words_ask_for_numbers_and_not_for_an_answer():
    """A question may say how to answer it ("say both or neither"). 12 of 219 replies then held the answer."""
    end = rerank.prompt("Say both or neither.", [piece(0)]).split("Say both or neither.")[1]
    assert "Do not answer the question" in end and "numbers" in end


def test_the_instructions_name_no_company_and_no_topic():
    companies = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    for ticker, names in companies.items():
        for name in [n for n in names if len(n) > 3]:
            assert name.lower() not in rerank.SYSTEM.lower(), ticker


@pytest.mark.parametrize("reply,expected", [
    ('{"passages": [3, 1]}', [2, 0]),
    ('Here it is:\n```json\n{"passages": [2, 2, 1]}\n```', [1, 0]),          # a repeat counts once
    ('{"passages": [99, 0, 2]}', [1]),                                          # numbers outside the list are left out
    ('{"passages": []}', None), ('{"passages": "3"}', None), ('{"passages": [true, "1"]}', None),
    ('{"passages": [99]}', None), ("[3, 1]", None), ("", None), (None, None)])
def test_a_reply_is_read_or_unusable(reply, expected):
    assert rerank.picks(reply, 5) == expected


def test_at_most_10_pieces_are_taken():
    assert rerank.picks(json.dumps({"passages": list(range(1, 21))}), 25) == list(range(10))


def test_the_chosen_pieces_come_first_and_the_rest_keep_their_order():
    assert rerank.reorder(["a", "b", "c", "d"], ["a", "b", "c"], [2, 0]) == ["c", "a", "b", "d"]
    assert rerank.reorder(["a", "b", "c"], ["a", "b"], None) == ["a", "b", "c"]


class Runtime:
    """A made-up Bedrock client: it counts its calls and answers with the same reply, or fails."""
    def __init__(self, reply='{"passages": [1]}', fail_at=None, tokens=(1000, 100)):
        self.reply, self.fail_at, self.tokens, self.calls = reply, fail_at, tokens, 0

    def converse(self, **kw):
        self.calls += 1
        if self.calls == self.fail_at:
            raise RuntimeError("busy")
        self.kw = kw
        return {"output": {"message": {"content": [{"text": self.reply}]}}, "stopReason": "end_turn",
                "usage": {"inputTokens": self.tokens[0], "outputTokens": self.tokens[1]}}


PRICES = {"m": {"input_per_million": 1.0, "output_per_million": 1.0}}
PROMPTS = {f"q{i}": "word " * 400 for i in range(6)}


def test_each_question_is_asked_once_and_the_replies_are_kept(tmp_path):
    t, file, rt = _tool(), tmp_path / "replies.jsonl", Runtime()
    t.ask(PROMPTS, "m", rt, file, PRICES, cap=1.0)
    assert rt.calls == 6 and set(t.replies(file, "m")) == set(PROMPTS)
    assert rt.kw["inferenceConfig"] == {"maxTokens": rerank.MAX_TOKENS, "temperature": 0}
    t.ask(PROMPTS, "m", rt, file, PRICES, cap=1.0)                 # nothing is paid for twice
    assert rt.calls == 6 and t.replies(file, "other") == {}


def test_replies_to_an_earlier_prompt_are_not_used_but_their_cost_counts(tmp_path):
    t, file = _tool(), tmp_path / "replies.jsonl"
    file.write_text(json.dumps({"model": "m", "qid": "q0", "usd": 0.25, "text": '{"passages": ["both"]}'}) + "\n", encoding="utf-8")
    assert t.replies(file, "m") == {} and t.spent(file) == 0.25
    assert t.replies(file, "m", prompt=1) == {"q0": '{"passages": ["both"]}'}
    rt = Runtime()
    t.ask({"q0": PROMPTS["q0"]}, "m", rt, file, PRICES, cap=1.0)
    assert rt.calls == 1 and t.replies(file, "m") == {"q0": rt.reply}


def test_the_unusable_stage_asks_only_the_questions_whose_first_reply_was_unusable():
    t = _tool()
    first = {"q0": '{"passages": ["both"]}', "q1": '{"passages": [1]}'}
    assert t.unusable(first, {"q0": ["a"], "q1": ["a"]}) == {"q0"}
    assert t.parse_args(["--stage", "unusable"]).stage == "unusable"


def test_the_first_error_stops_the_run_and_counts_its_worst_cost(tmp_path):
    t, file, rt = _tool(), tmp_path / "replies.jsonl", Runtime(fail_at=3)
    with pytest.raises(RuntimeError):
        t.ask(PROMPTS, "m", rt, file, PRICES, cap=1.0)
    assert rt.calls == 3 and len(t.replies(file, "m")) == 2
    assert t.spent(file) > 2 * 1100 / 1e6                          # more than the two replies that arrived


def test_the_limit_covers_every_run_and_every_model(tmp_path):
    t, file = _tool(), tmp_path / "replies.jsonl"
    prices = PRICES | {"n": PRICES["m"]}
    t.ask(PROMPTS, "m", Runtime(), file, prices, cap=1.0)
    rt = Runtime()
    with pytest.raises(t.CapReached):
        t.ask(PROMPTS, "n", rt, file, prices, cap=t.spent(file) + 0.0001)
    assert rt.calls == 0


def test_the_result_counts_wins_losses_and_unusable_replies():
    t = _tool()
    base = {"a": True, "b": False, "c": True, "d": False}
    r = t.result(base, {"a": True, "b": True, "c": False, "d": False}, {"a": [0], "b": [0], "c": [0], "d": None})
    assert (r["n"], r["old"], r["new"], r["wins"], r["losses"], r["unusable"]) == (4, 2, 2, 1, 1, 1)
    assert r["valid"] is False                                     # 1 of 4 is more than 5%


GROUPS = {"A": [f"a{i}" for i in range(6)], "D": [f"d{i}" for i in range(6)]}
BASE = {q: n >= 4 for g in GROUPS.values() for n, q in enumerate(g)}         # 4 questions of each group are missed now


def verdict(wins=(), losses=(), unusable=(), missing=()):
    new = {q: (b or q in wins) and q not in losses for q, b in BASE.items() if q not in missing}
    return _tool().verdict(BASE, new, {q: None if q in unusable else [0] for q in new}, GROUPS)


@pytest.mark.parametrize("wins,losses,passes", [
    (("a0", "d0", "d1"), (), True),
    (("a0", "d0"), (), False),                                # 2 net wins
    (("d0", "d1", "d2", "d3"), ("a5",), False),               # 3 net wins, but a loss on the unused companies
    (("a0", "a1", "d0", "d1"), ("a5",), True)])
def test_the_confirmation_compares_with_the_search_without_re_ranking(wins, losses, passes):
    assert verdict(wins, losses)["passes"] is passes


def test_a_confirmation_with_unusable_or_missing_replies_decides_nothing():
    wins = ("a0", "d0", "d1")
    assert verdict(wins, unusable=("a5",))["valid"] is False and verdict(wins, unusable=("a5",))["passes"] is False
    assert verdict(wins, missing=("a5",))["complete"] is False and verdict(wins, missing=("a5",))["passes"] is False
    assert verdict(wins)["complete"] and verdict(wins)["valid"]


FACT = {"qid": "q", "needs": [[{"accession": "a", "phrase": "Alpha earned 5 dollars."}]]}


@pytest.mark.parametrize("text,limit,expected", [
    ("Alpha earned 5 dollars.", 50, True),
    ("Alpha earned 5 dollars.", 10, False),                   # shown, but too long to send
    ("Other words only.", 50, False)])                        # not among the pieces shown
def test_a_missed_question_can_be_won_only_when_its_text_is_shown_and_fits(text, limit, expected):
    assert _tool().winnable(FACT, [piece(0, "Long text. " * 20), piece(1, text)], limit) is expected


def test_the_free_report_shows_the_results_of_every_prompt(tmp_path, monkeypatch):
    t, file = _tool(), tmp_path / "replies.jsonl"
    rows = [{"model": "m", "qid": "q", "usd": 0.1, "text": '{"passages": [1]}'},
            {"model": "m", "prompt": 2, "qid": "q", "usd": 0.1, "text": '{"passages": ["both"]}'}]
    file.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    monkeypatch.setattr(t, "REPLIES", file)

    class Made:
        questions, base, pools = {"q": {"source": "made-up"}}, {"q": False}, {"q": ["p0"]}

        def score(self, got):
            chosen = {q: rerank.picks(x, 1) for q, x in got.items()}
            return chosen, {q: c is not None for q, c in chosen.items()}

    first, second = t.report(Made(), "m", 1), t.report(Made(), "m", 2)
    assert "prompt 1" in first and "found 0 -> 1" in first
    assert "prompt 2" in second and "found 0 -> 0" in second


def test_the_confirmation_is_a_stage_of_its_own():
    assert _tool().parse_args(["--model", "openai.gpt-oss-120b-1:0", "--stage", "confirm"]).stage == "confirm"


def test_only_models_with_a_price_that_was_read_can_run():
    models = json.loads((ROOT / "config" / "rerank_models.json").read_text(encoding="utf-8"))["models"]
    assert list(models) == ["openai.gpt-oss-120b-1:0", "qwen.qwen3-235b-a22b-2507-v1:0"]
    assert all(m["input_per_million"] > 0 and m["output_per_million"] > 0 and m["read"] and m["source"] for m in models.values())
    with pytest.raises(SystemExit):
        _tool().parse_args(["--model", "deepseek.v3.2", "--confirm-cost"])


def test_a_paid_run_needs_the_flag():
    assert _tool().parse_args(["--model", "openai.gpt-oss-120b-1:0"]).confirm_cost is False
