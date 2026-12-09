"""Level 3 node functions (M2, task T008; specs/001 research R4 to R6, data model).

All tests use a fake model and fake retrieval. No database, no paid call.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import answer, retrieve  # noqa: E402
from procrisk.agent import nodes  # noqa: E402
from procrisk.agent.budget import CallCounter, CapReached, RunBudget  # noqa: E402

Q = "Which of Intel's 10-Ks for fiscal year 2024 and fiscal year 2025 mention Intel 14A in their Risk Factors (Item 1A)?"
ACC = "0000050863-26-000011"
FILING_TEXT = "Item 1A. Risk Factors. We may pause or stop development of Intel 14A if we lack a customer."


def chunk(seq, text=FILING_TEXT, acc=ACC):
    return {"chunk_id": f"{acc}:{seq}", "accession": acc, "ticker": "INTC", "fiscal_year": 2025,
            "item": "1A", "text": text}


def fresh():
    return nodes.Finding(accession=ACC, ticker="INTC", fiscal_year=2025)


def reply(text, tin=100, tout=20, cost=0.0001):
    return {"text": text, "input_tokens": tin, "output_tokens": tout, "cost_usd": cost}


class FakeCall:
    def __init__(self, text):
        self.text, self.prompts = text, []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return reply(self.text)


# --- search ---------------------------------------------------------------------------

def test_search_passes_only_text_and_accession_and_records_the_chunks():
    seen = []

    def search(*args, **kwargs):
        seen.append((args, kwargs))
        return [chunk(1), chunk(2)]

    f, chunks, step = nodes.search_filing(Q, fresh(), search)
    assert seen == [((Q, ACC), {})]
    assert [c["chunk_id"] for c in chunks] == [f"{ACC}:1", f"{ACC}:2"]
    assert f.searches == 1 and f.seen == (f"{ACC}:1", f"{ACC}:2") and f.verdict == "not_searched"
    assert step["kind"] == "search" and step["ok"] and step["outputs"]["chunk_ids"] == list(f.seen)
    assert step["inputs"] == {"accession": ACC}


def test_failed_search_leaves_the_filing_not_searched():
    def search(question, accession):
        raise RuntimeError("database down")

    f, chunks, step = nodes.search_filing(Q, fresh(), search)
    assert chunks is None and f.verdict == "not_searched" and f.searches == 0
    assert not step["ok"] and "database down" in step["error"]


# --- judge ----------------------------------------------------------------------------

def test_judge_yes_with_a_passing_quote():
    call = FakeCall('{"mentions": true, "chunk_id": "%s:1", "quote": "pause or stop development of Intel 14A"}' % ACC)
    f = nodes.Finding(accession=ACC, ticker="INTC", fiscal_year=2025, searches=1, seen=(f"{ACC}:1",))
    f, step = nodes.judge_filing(Q, f, [chunk(1)], FILING_TEXT, call)
    assert f.verdict == "yes" and f.chunk_id == f"{ACC}:1" and f.quote.startswith("pause")
    assert len(call.prompts) == 1
    prompt = call.prompts[0]
    assert Q in prompt and f"{ACC}:1" in prompt and "INTC" in prompt and "2025" in prompt
    assert step["kind"] == "judge" and step["ok"]
    assert (step["input_tokens"], step["output_tokens"], step["cost_usd"]) == (100, 20, 0.0001)
    assert step["outputs"]["verdict"] == "yes"


def test_judge_yes_with_a_quote_not_in_the_filing_is_unclear():
    call = FakeCall('{"mentions": true, "chunk_id": "%s:1", "quote": "Intel 14A is cancelled"}' % ACC)
    f, _ = nodes.judge_filing(Q, nodes.Finding(ACC, "INTC", 2025, searches=1), [chunk(1)], FILING_TEXT, call)
    assert f.verdict == "unclear" and "quote" in f.note and f.quote == ""


def test_judge_yes_citing_a_chunk_it_was_not_given_is_unclear():
    call = FakeCall('{"mentions": true, "chunk_id": "%s:99", "quote": "pause or stop development of Intel 14A"}' % ACC)
    f, _ = nodes.judge_filing(Q, nodes.Finding(ACC, "INTC", 2025, searches=1), [chunk(1)], FILING_TEXT, call)
    assert f.verdict == "unclear"


def test_judge_yes_with_a_quote_from_outside_the_cited_chunk_is_unclear():
    whole = FILING_TEXT + " Elsewhere: our foundry customers may choose other suppliers in the future."
    call = FakeCall('{"mentions": true, "chunk_id": "%s:1", "quote": "our foundry customers may choose other suppliers"}'
                    % ACC)
    f, _ = nodes.judge_filing(Q, nodes.Finding(ACC, "INTC", 2025, searches=1), [chunk(1)], whole, call)
    assert f.verdict == "unclear"


def test_a_model_error_is_raised_with_a_failed_judge_step():
    def call(prompt):
        raise RuntimeError("ThrottlingException")

    with pytest.raises(RuntimeError) as e:
        nodes.judge_filing(Q, nodes.Finding(ACC, "INTC", 2025, searches=1), [chunk(1)], FILING_TEXT, call)
    step = e.value.step
    assert step["kind"] == "judge" and not step["ok"] and "ThrottlingException" in step["error"]


def test_second_judgement_unclear_after_a_first_no_is_unclear():
    f = nodes.Finding(ACC, "INTC", 2025, verdict="no", searches=2)
    f, step = nodes.judge_filing(Q, f, [chunk(3)], FILING_TEXT, FakeCall("not json"))
    assert f.verdict == "unclear"
    assert step["outputs"]["verdict"] == "unclear" and step["outputs"]["final_verdict"] == "unclear"


def test_judge_step_stores_the_final_verdict_after_the_merge():
    f = nodes.Finding(ACC, "INTC", 2025, verdict="unclear", searches=2, note="quote failed the check")
    _, step = nodes.judge_filing(Q, f, [chunk(3)], FILING_TEXT, FakeCall('{"mentions": false, "chunk_id": null, "quote": ""}'))
    assert step["outputs"]["verdict"] == "no" and step["outputs"]["final_verdict"] == "unclear"


def judge_step(text, filing_text=FILING_TEXT, chunks=None):
    _, step = nodes.judge_filing(Q, nodes.Finding(ACC, "INTC", 2025, searches=1), chunks or [chunk(1)], filing_text,
                                 FakeCall(text))
    return step["outputs"]


def test_a_rejected_quote_is_logged_with_its_reason_not_in_filing():
    out = judge_step('{"mentions": true, "chunk_id": "%s:1", "quote": "Intel 14A is cancelled for good now"}' % ACC)
    assert out["verdict"] == "unclear"
    assert out["model_quote"] == "Intel 14A is cancelled for good now" and out["model_chunk_id"] == f"{ACC}:1"
    assert out["filing_check"] == "not_found" and out["reason"] == "quote not found in the filing"


def test_a_rejected_quote_is_logged_with_its_reason_too_short():
    out = judge_step('{"mentions": true, "chunk_id": "%s:1", "quote": "Intel 14A"}' % ACC)
    assert out["filing_check"] == "too_short" and out["reason"] == "quote too short (under 25 characters)"


def test_a_quote_of_underscores_is_logged_with_its_own_reason():
    out = judge_step('{"mentions": true, "chunk_id": "%s:1", "quote": "%s"}' % (ACC, "_" * 30))
    assert out["filing_check"] == "too_short" and out["reason"] == "quote has under 12 letters and digits"


def test_a_short_quote_in_quote_marks_is_logged_as_too_short_in_characters():
    out = judge_step('{"mentions": true, "chunk_id": "%s:1", "quote": "“We face intense competit”"}' % ACC)
    assert out["filing_check"] == "too_short" and out["reason"] == "quote too short (under 25 characters)"


def test_a_rejected_quote_is_logged_with_its_reason_chunk_not_given():
    out = judge_step('{"mentions": true, "chunk_id": "%s:99", "quote": "pause or stop development of Intel 14A"}' % ACC)
    assert out["reason"] == "cited chunk was not among the excerpts" and out["model_chunk_id"] == f"{ACC}:99"
    assert out["filing_check"] == "exact" and out["chunk_check"] is None


def test_a_long_rejected_quote_is_cut_in_the_log():
    out = judge_step('{"mentions": true, "chunk_id": "%s:1", "quote": "%s"}' % (ACC, "word " * 300))
    assert len(out["model_quote"]) == nodes.RAW_LOG_CHARS


def test_the_too_short_reason_takes_the_limit_from_the_quote_check(monkeypatch):
    from procrisk import quotecheck
    monkeypatch.setattr(quotecheck, "MIN_CHARS", 40)
    out = judge_step('{"mentions": true, "chunk_id": "%s:1", "quote": "pause or stop development of Intel"}' % ACC)
    assert out["reason"] == "quote too short (under 40 characters)"


def test_valid_json_with_a_non_boolean_mentions_logs_the_raw_reply():
    out = judge_step('{"mentions": "yes", "chunk_id": null, "quote": ""}')
    assert out["verdict"] == "unclear" and out["raw"] == '{"mentions": "yes", "chunk_id": null, "quote": ""}'


def test_a_fragments_quote_is_still_a_yes():
    text = '{"mentions": true, "chunk_id": "%s:1", "quote": "We may pause or stop development ... Intel 14A if we lack a customer"}'
    out = judge_step(text % ACC)
    assert out["verdict"] == "yes" and "reason" not in out


def test_a_rejected_quote_is_logged_with_its_reason_outside_the_cited_chunk():
    whole = FILING_TEXT + " Elsewhere: our foundry customers may choose other suppliers in the future."
    out = judge_step('{"mentions": true, "chunk_id": "%s:1", "quote": "our foundry customers may choose other suppliers"}'
                     % ACC, filing_text=whole)
    assert out["filing_check"] == "exact" and out["chunk_check"] == "not_found"
    assert out["reason"] == "quote is in the filing but not in the cited chunk"


def test_a_reply_in_the_wrong_form_logs_the_start_of_the_raw_reply():
    out = judge_step("I think it does mention it. " + "x" * 1000)
    assert out["verdict"] == "unclear" and out["raw"].startswith("I think it does")
    assert len(out["raw"]) == nodes.RAW_LOG_CHARS == 500


def test_a_clear_yes_or_no_logs_no_rejection_fields():
    for text in ['{"mentions": true, "chunk_id": "%s:1", "quote": "pause or stop development of Intel 14A"}' % ACC,
                 '{"mentions": false, "chunk_id": null, "quote": ""}']:
        out = judge_step(text)
        assert not {"model_quote", "model_chunk_id", "filing_check", "chunk_check", "reason", "raw"} & set(out)


@pytest.mark.parametrize("cited", [
    f"{ACC}:1 | INTC | fiscal year 2025 | Item 1A",     # the whole excerpt label (seen in T013 and T015, D25)
    f"[chunk_id: {ACC}:1 | INTC | fiscal year 2025 | Item 1A]",
    f"chunk_id: {ACC}:1",
    f"CHUNK_ID: {ACC}:1",
    f"chunk_id: [{ACC}:1]",
    f"  {ACC}:1  ",
])
def test_a_chunk_id_copied_with_its_label_is_read_as_the_id(cited):
    text = json.dumps({"mentions": True, "chunk_id": cited, "quote": "pause or stop development of Intel 14A"})
    f, step = nodes.judge_filing(Q, nodes.Finding(ACC, "INTC", 2025, searches=1), [chunk(1)], FILING_TEXT,
                                 FakeCall(text))
    assert f.verdict == "yes" and f.chunk_id == f"{ACC}:1" and step["outputs"]["chunk_id"] == f"{ACC}:1"


def test_a_label_with_a_wrong_id_is_still_rejected():
    cited = f"{ACC}:99 | INTC | fiscal year 2025 | Item 1A"
    text = json.dumps({"mentions": True, "chunk_id": cited, "quote": "pause or stop development of Intel 14A"})
    out = judge_step(text)
    assert out["verdict"] == "unclear" and out["reason"] == "cited chunk was not among the excerpts"
    assert out["model_chunk_id"] == cited   # the log keeps what the model wrote


def test_a_yes_with_a_cleaned_id_logs_what_the_model_wrote():
    cited = f"{ACC}:1 | INTC | fiscal year 2025 | Item 1A"
    out = judge_step(json.dumps({"mentions": True, "chunk_id": cited, "quote": "pause or stop development of Intel 14A"}))
    assert out["verdict"] == "yes" and out["chunk_id"] == f"{ACC}:1" and out["model_chunk_id"] == cited


def test_a_long_written_chunk_id_is_cut_in_the_log():
    out = judge_step(json.dumps({"mentions": True, "chunk_id": "x" * 1000, "quote": "pause or stop development of Intel 14A"}))
    assert out["verdict"] == "unclear" and len(out["model_chunk_id"]) == nodes.RAW_LOG_CHARS


@pytest.mark.parametrize("cited", [None, ""])
def test_a_yes_without_a_chunk_id_is_rejected(cited):
    out = judge_step(json.dumps({"mentions": True, "chunk_id": cited, "quote": "pause or stop development of Intel 14A"}))
    assert out["verdict"] == "unclear" and out["reason"] == "cited chunk was not among the excerpts"


def test_judge_no():
    call = FakeCall('{"mentions": false, "chunk_id": null, "quote": ""}')
    f, step = nodes.judge_filing(Q, nodes.Finding(ACC, "INTC", 2025, searches=1), [chunk(1)], FILING_TEXT, call)
    assert f.verdict == "no" and step["outputs"]["verdict"] == "no"


@pytest.mark.parametrize("text", ["not json", '{"mentions": "yes", "chunk_id": null, "quote": ""}', "[1, 2]"])
def test_judge_reply_in_the_wrong_form_is_unclear(text):
    f, _ = nodes.judge_filing(Q, nodes.Finding(ACC, "INTC", 2025, searches=1), [chunk(1)], FILING_TEXT, FakeCall(text))
    assert f.verdict == "unclear" and f.note


def test_judge_with_no_passages_makes_no_call():
    call = FakeCall("unused")
    f, step = nodes.judge_filing(Q, nodes.Finding(ACC, "INTC", 2025, searches=1), [], FILING_TEXT, call)
    assert call.prompts == [] and f.verdict == "no" and "no passages" in f.note
    assert step["input_tokens"] == 0 and step["cost_usd"] == 0


def test_second_judgement_never_turns_unclear_into_no():
    f = nodes.Finding(ACC, "INTC", 2025, verdict="unclear", searches=2, note="quote failed the check")
    f, _ = nodes.judge_filing(Q, f, [chunk(3)], FILING_TEXT, FakeCall('{"mentions": false, "chunk_id": null, "quote": ""}'))
    assert f.verdict == "unclear"


def test_second_judgement_can_turn_no_into_yes():
    f = nodes.Finding(ACC, "INTC", 2025, verdict="no", searches=2)
    call = FakeCall('{"mentions": true, "chunk_id": "%s:3", "quote": "pause or stop development of Intel 14A"}' % ACC)
    f, _ = nodes.judge_filing(Q, f, [chunk(3)], FILING_TEXT, call)
    assert f.verdict == "yes"


def test_needs_research_only_once_and_only_without_a_yes():
    assert nodes.needs_research(nodes.Finding(ACC, "INTC", 2025, verdict="no", searches=1))
    assert nodes.needs_research(nodes.Finding(ACC, "INTC", 2025, verdict="unclear", searches=1))
    assert not nodes.needs_research(nodes.Finding(ACC, "INTC", 2025, verdict="yes", searches=1))
    assert not nodes.needs_research(nodes.Finding(ACC, "INTC", 2025, verdict="no", searches=2))
    assert not nodes.needs_research(nodes.Finding(ACC, "INTC", 2025, verdict="not_searched", searches=0))


# --- re-search ------------------------------------------------------------------------

@pytest.mark.parametrize("question, query", [
    ("Which of the companies in this corpus mention TSMC (Taiwan Semiconductor Manufacturing Company) in their "
     "most recent 10-K?", '"TSMC" or "Taiwan Semiconductor Manufacturing Company"'),
    ('Which of the companies in this corpus mention the term "Pillar Two" in their most recent 10-K?', '"Pillar Two"'),
    ("Which of AMD's 10-Ks for fiscal year 2024 and fiscal year 2025 mention a guarantee or guarantees in their "
     "Risk Factors (Item 1A)?", '"guarantee" or "guarantees"'),
    ("Which of the companies in this corpus mention rare earths (rare earth minerals, elements or magnets) in "
     "their most recent 10-K?", '"rare earths"'),
    ("Which of the companies in this corpus mention nuclear power or nuclear energy in their most recent 10-K?",
     '"nuclear power" or "nuclear energy"'),
])
def test_mention_query_comes_from_the_term_in_the_text(question, query):
    assert nodes.mention_query(question) == query


def test_no_mention_query_for_other_questions():
    assert nodes.mention_query("How many employees did Apple report in its 10-K for fiscal year 2026?") is None


def test_research_queries_try_the_term_first_then_the_level2_words():
    aliases = {"INTC": ["Intel"]}
    queries = nodes.research_queries(Q, aliases)
    assert queries == ['"Intel 14A"', retrieve._keyword_query(Q, aliases)]


def test_research_skips_seen_chunks_and_falls_back_to_the_next_query():
    calls = []

    def keyword_search(query, accession):
        calls.append((query, accession))
        return [chunk(1)] if query == "first" else [chunk(1), chunk(7)]

    f = nodes.Finding(ACC, "INTC", 2025, verdict="no", searches=1, seen=(f"{ACC}:1",))
    f, chunks, step = nodes.research_filing(f, ["first", "second"], keyword_search)
    assert calls == [("first", ACC), ("second", ACC)]
    assert [c["chunk_id"] for c in chunks] == [f"{ACC}:7"]
    assert f.searches == 2 and f.seen == (f"{ACC}:1", f"{ACC}:7") and f.verdict == "no"
    assert step["kind"] == "research" and step["inputs"]["queries"] == ["first", "second"]


def test_research_that_finds_nothing_new_returns_no_chunks():
    f = nodes.Finding(ACC, "INTC", 2025, verdict="no", searches=1, seen=(f"{ACC}:1",))
    f, chunks, step = nodes.research_filing(f, ["only"], lambda q, a: [chunk(1)])
    assert chunks == [] and f.searches == 2 and step["ok"]


def test_failed_research_keeps_the_first_verdict():
    def keyword_search(query, accession):
        raise RuntimeError("timeout")

    f = nodes.Finding(ACC, "INTC", 2025, verdict="no", searches=1)
    f, chunks, step = nodes.research_filing(f, ["q"], keyword_search)
    assert chunks is None and f.verdict == "no" and f.note == "re-search failed"
    assert f.searches == 2 and not nodes.needs_research(f)   # the one re-search is used up
    assert not step["ok"] and "timeout" in step["error"]


# --- summary and refusal --------------------------------------------------------------

def test_summarize_counts_steps_and_cost():
    findings = [nodes.Finding(ACC, "INTC", 2025, verdict="yes", searches=1, chunk_id=f"{ACC}:1", quote="Intel 14A"),
                nodes.Finding("ACC0", "INTC", 2024, verdict="not_searched")]
    steps = [{"cost_usd": 0.0001}, {"cost_usd": 0.0002}, {"cost_usd": 0.0}]
    s = nodes.summarize(findings, steps)
    assert s["step_count"] == 3 and s["cost_usd"] == pytest.approx(0.0003)
    assert [x["verdict"] for x in s["filings_searched"]] == ["yes", "not_searched"]
    assert s["filings_searched"][0]["quote"] == "Intel 14A"


def test_refusal_names_the_filings_searched_and_not_searched():
    findings = [nodes.Finding(ACC, "INTC", 2025, verdict="no", searches=2),
                nodes.Finding("ACC0", "INTC", 2024, verdict="not_searched")]
    r = nodes.refuse(findings)
    assert r["refused"] is True and r["companies"] == [] and r["quotes"] == [] and r["value"] is None
    assert "INTC fiscal 2025" in r["answer"] and "Not searched: INTC fiscal 2024" in r["answer"]


def test_refusal_names_unclear_filings_in_their_own_group():
    findings = [nodes.Finding(ACC, "INTC", 2025, verdict="no", searches=2),
                nodes.Finding("ACC0", "INTC", 2024, verdict="unclear", searches=2)]
    r = nodes.refuse(findings)
    assert "No mention found in: INTC fiscal 2025." in r["answer"]
    assert "Unclear: INTC fiscal 2024." in r["answer"]


# --- model call and search wiring -----------------------------------------------------

class FakeRuntime:
    def __init__(self):
        self.kwargs = []

    def converse(self, **kwargs):
        self.kwargs.append(kwargs)
        return {"output": {"message": {"content": [{"text": '{"mentions": false}'}]}},
                "usage": {"inputTokens": 1000, "outputTokens": 50}, "stopReason": "end_turn"}


def test_make_call_counts_the_call_spends_the_budget_and_uses_the_judge_prompt():
    runtime = FakeRuntime()
    budget = RunBudget(3.0, {"m": {"input_per_million": 1.0, "output_per_million": 2.0}})
    counter = CallCounter("two_years")
    call = nodes.make_call(runtime, "m", budget, counter)
    res = call("a prompt")
    assert counter.used == 1
    assert runtime.kwargs[0]["system"] == [{"text": nodes.JUDGE_SYSTEM}]
    assert runtime.kwargs[0]["modelId"] == "m"
    assert res["cost_usd"] == pytest.approx(0.0011) and budget.spent_usd == pytest.approx(0.0011)


def test_make_call_stops_at_the_question_cap_without_calling_the_model():
    runtime = FakeRuntime()
    budget = RunBudget(3.0, {"m": {"input_per_million": 1.0, "output_per_million": 2.0}})
    counter = CallCounter("level2")
    call = nodes.make_call(runtime, "m", budget, counter)
    call("first")
    with pytest.raises(CapReached):
        call("second")
    assert len(runtime.kwargs) == 1 and budget.spent_usd == pytest.approx(0.0011)


def test_a_budget_refusal_does_not_use_up_a_call():
    runtime = FakeRuntime()
    budget = RunBudget(0.000001, {"m": {"input_per_million": 1.0, "output_per_million": 2.0}})
    counter = CallCounter("two_years")
    with pytest.raises(CapReached):
        nodes.make_call(runtime, "m", budget, counter)("a prompt")
    assert counter.used == 0 and runtime.kwargs == []


def test_worst_case_counts_one_character_per_input_token():
    class SpyBudget:
        def __init__(self):
            self.args = None

        def reserve(self, model, worst_input, worst_output):
            self.args = (model, worst_input, worst_output)
            budget = RunBudget(3.0, {"m": {"input_per_million": 1.0, "output_per_million": 2.0}})
            return budget.reserve(model, worst_input, worst_output)

        def cost_micro(self, model, tin, tout):
            return 0

    spy = SpyBudget()
    nodes.make_call(FakeRuntime(), "m", spy, CallCounter("two_years"))("a prompt")
    assert spy.args == ("m", len(nodes.JUDGE_SYSTEM) + len("a prompt"), nodes.JUDGE_MAX_TOKENS)


def test_call_model_keeps_the_answer_prompt_by_default():
    runtime = FakeRuntime()
    answer.call_model(runtime, "m", "p")
    assert runtime.kwargs[0]["system"] == [{"text": answer.SYSTEM}]


def test_judge_prompt_forbids_advice_and_asks_for_json():
    assert "never give investment advice" in nodes.JUDGE_SYSTEM
    assert '"mentions"' in nodes.JUDGE_SYSTEM and '"quote"' in nodes.JUDGE_SYSTEM


def test_make_search_limits_level2_to_one_filing(monkeypatch):
    seen = {}

    def fake_level2(conn, question, qvec, dims, k, aliases, exact=False, corpus=None):
        seen.update(question=question, qvec=qvec, dims=dims, k=k, exact=exact, corpus=corpus)
        return [chunk(1)], None

    monkeypatch.setattr(retrieve, "level2", fake_level2)
    search = nodes.make_search("conn", "[0.1]", 1024, 8, {"INTC": ["Intel"]})
    assert search(Q, ACC) == [chunk(1)]
    assert seen == {"question": Q, "qvec": "[0.1]", "dims": 1024, "k": 8, "exact": True, "corpus": [ACC]}


def test_make_keyword_search_limits_the_search_to_one_filing(monkeypatch):
    seen = {}

    def fake_keyword_search(conn, query, k, filters=None):
        seen.update(query=query, k=k, accessions=filters.accessions, tickers=filters.tickers)
        return [chunk(2)]

    monkeypatch.setattr(retrieve, "keyword_search", fake_keyword_search)
    ks = nodes.make_keyword_search("conn", 8)
    assert ks('"Intel 14A"', ACC) == [chunk(2)]
    assert seen == {"query": '"Intel 14A"', "k": 8, "accessions": [ACC], "tickers": []}
