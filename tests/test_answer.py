import importlib.util
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk import answer  # noqa: E402
from procrisk.quotecheck import check_quote  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class FakeRuntime:
    def __init__(self, text):
        self.text, self.kwargs = text, None

    def converse(self, **kw):
        self.kwargs = kw
        return {"output": {"message": {"content": [{"reasoningContent": {}}, {"text": self.text}]}},
                "usage": {"inputTokens": 100, "outputTokens": 20}, "stopReason": "end_turn"}


def test_prompt_labels_chunks_and_level0_has_none():
    c = [{"chunk_id": "acc:00001", "ticker": "AAPL", "fiscal_year": 2026, "item": "1A", "text": "Risk text."}]
    p = answer.build_prompt("Q?", c)
    assert "[chunk_id: acc:00001 | AAPL | fiscal year 2026 | Item 1A]\nRisk text." in p
    assert answer.build_prompt("Q?", []).startswith(answer.LEVEL0_NOTE)


def test_prompt_numbers_are_not_answer_keys():
    """Example numbers in the prompts must not leak an answer (found 25 Nov 2026:
    the first prompt's example was Apple's net income)."""
    import json
    import re
    keys = set()
    for line in open(ROOT / "eval" / "questions_draft.jsonl", encoding="utf-8"):
        q = json.loads(line)
        a = q["answer"]
        for v in list(a.values() if isinstance(a, dict) else [a]) + q.get("alternatives", []):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                keys.add(abs(float(v)))
    text = answer.SYSTEM + answer.LEVEL0_NOTE
    words = {"thousand": 1e3, "million": 1e6, "billion": 1e9}
    nums = []
    # Numbers with decimals and an optional scale word; "10-K" is a form name, not a value.
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)(?!-K)\s*(thousand|million|billion)?", text):
        n = float(m.group(1).replace(",", "")) * words.get(m.group(2), 1)
        if n >= 100:                     # tiny numbers ("one to three") carry no answer
            nums.append(n)
    assert nums, "the prompt should contain its example numbers"
    for n in nums:
        for scale in (1, 1e3, 1e6, 1e9):  # the same figure written in units, thousands, millions or billions
            assert not any(k and abs(n * scale - k) / k < 0.01 for k in keys), n


# Generic choice words, not a leak on their own. "yes" and "no" were added at the M5 freeze (D63):
# a prompt that says "No excerpts" cannot tell which question has the answer "no".
CHOICE = r"^(both|neither|yes|no|only fiscal \d{4})$"
PIECE_WORDS = 8                                   # a run of this many words from an evidence phrase is a leak
SCALE = {"thousand": 1e3, "million": 1e6, "m": 1e6, "billion": 1e9, "bn": 1e9, "b": 1e9, "trillion": 1e12}
# A number starts only after a non-word character and never ends inside a longer number, so
# "level2" is not read as 2 and "10-K" is not read as 1 (PR #122 review, finding 1).
NUMBER = re.compile(r"(?<![\w.,])(\d[\d,]*(?:\.\d+)?)(?!\d)(?!-K)"
                    r"(?:\s*((?i:thousand|million|billion|trillion|bn))|(B|M))?(?![A-Za-z])")


def questions_path():
    """The question file to check. LEAK_CHECK_QUESTIONS picks another file.

    It is set only at a freeze, for a sealed test set: in M2 by the owner (D28, after the
    separate session's run was refused), and in M5 by the owner at task S7 (AGENTS.md, the M5
    sealed-set rule). The building session never sets it.
    """
    import os
    return Path(os.environ.get("LEAK_CHECK_QUESTIONS") or ROOT / "eval" / "questions_draft.jsonl")


def _flat(v):
    if isinstance(v, dict):
        for x in v.values():
            yield from _flat(x)
    elif isinstance(v, list):
        for x in v:
            yield from _flat(x)
    else:
        yield v


def _norm(text):
    return " ".join(text.casefold().split())


def answer_keys(path):
    """Numbers, text answers and evidence phrases from a question file (nested values included)."""
    import json
    numbers, texts, phrases = set(), set(), set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            q = json.loads(line)
            for v in _flat([q.get("answer"), q.get("alternatives") or []]):
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    numbers.add(abs(float(v)))
                elif isinstance(v, str) and len(v.strip()) >= 2 and not re.match(CHOICE, v.strip(), re.I):
                    texts.add(v.strip())
            for e in q.get("evidence") or []:
                p = e.get("phrase", "") if isinstance(e, dict) else str(e)
                if len(p) >= 25:             # the quote check's minimum: shorter text is too common
                    phrases.add(p)
    return numbers, texts, phrases


def _number_leaks(prompt, numbers):
    found = []
    for m in NUMBER.finditer(prompt):
        scale_word = (m.group(2) or m.group(3) or "").lower()
        n = float(m.group(1).replace(",", "")) * SCALE.get(scale_word, 1)
        if n >= 100:   # a large figure may be written in units, thousands, millions or billions
            hit = any(k and abs(n * s - k) / k < 0.01 for k in numbers for s in (1, 1e3, 1e6, 1e9))
        else:          # small numbers are common, so only an exact match (to 2 decimals) counts
            hit = any(k < 100 and round(k, 2) == round(n, 2) for k in numbers)
        if hit:
            found.append(m.group(0).strip())
    return found


def _phrase_leaks(prompt, phrases):
    text = _norm(prompt)
    found = []
    for p in phrases:
        words = _norm(p).split()
        pieces = [" ".join(words[i:i + PIECE_WORDS]) for i in range(max(1, len(words) - PIECE_WORDS + 1))]
        if any(piece in text for piece in pieces):
            found.append(p)
    return found


def leak_report(found_by_prompt):
    """Counts per prompt, never the keys themselves (a sealed answer must not be printed)."""
    return "leaks per prompt (count only): " + ", ".join(f"{k}: {len(v)}" for k, v in found_by_prompt.items())


def leaks(prompt, keys, aliases):
    """Every answer key or company name found in a prompt."""
    numbers, texts, phrases = keys
    found = _number_leaks(prompt, numbers)
    for t in texts:
        flags = 0 if t.isupper() else re.I   # "ALL" in capitals is a key, "all" is a common word
        if re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", prompt, flags):
            found.append(t)
    found += _phrase_leaks(prompt, phrases)
    for ticker, names in aliases.items():
        for name in [ticker] + names:
            # Tickers are matched in capitals only, so "F" (Ford) does not match the word "f".
            flags = 0 if name == ticker else re.I
            if re.search(r"(?<![A-Za-z])" + re.escape(name) + r"(?![A-Za-z])", prompt, flags):
                found.append(name)
    return found


def checked_prompts() -> dict:
    """Every fixed prompt the leak check reads.

    Router mode (M5, specs/004-ai-router research R9): for the AI router only the fixed part,
    `ai_router.SYSTEM`, is read. It holds the task and the examples, which use a made-up company.
    The changing part (`ai_router.build_prompt`) lists every company and the fiscal years held,
    from config/companies.json and the filings table, so a company name there is not a leak. Its
    fixed labels are checked, with no question, companies or filings in them (PR #122 review).

    The example years in the router prompt (2030, 2031) can match an answer key near 2,030 or
    2,031 at any scale. That can only cause a false flag, never a missed leak. If the owner's
    count at the freeze shows a flag on ai_router.SYSTEM, the building session changes the
    example years and the owner runs the check again (specs/004-ai-router research R9).
    """
    from procrisk import choice_grader
    from procrisk.agent import ai_router, graph4, nodes, router4
    return {"answer.SYSTEM": answer.SYSTEM, "answer.LEVEL0_NOTE": answer.LEVEL0_NOTE,
            "nodes.JUDGE_SYSTEM": nodes.JUDGE_SYSTEM, "ai_router.SYSTEM": ai_router.SYSTEM,
            "ai_router.build_prompt labels": ai_router.build_prompt("", {}, []),
            "choice_grader.SYSTEM": choice_grader.SYSTEM,   # M5, D66
            "router4.SYSTEM": router4.SYSTEM,               # M6, D75
            "graph4.JUDGE_NOTE": graph4.JUDGE_NOTE}         # M7, D93: the one new prompt text


def test_no_prompt_holds_an_answer_key_or_a_company_name():
    """T011: the answer prompts, the Level 3 judge prompt and the AI router's fixed prompt (M5)
    hold no answer key, evidence phrase or company name from the question file."""
    import json
    keys = answer_keys(questions_path())
    # Every assert compares plain numbers: pytest prints the values inside a failed assert, and here
    # those would be sealed keys (PR #155 review, finding 1). A set may hold no number or text key, but
    # it always has evidence phrases, so those must have been read.
    n_keys, n_phrases = sum(len(k) for k in keys), len(keys[2])
    assert n_keys > 0 and n_phrases > 0, "the file gave no keys or no evidence phrases"
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    found = {name: leaks(prompt, keys, aliases) for name, prompt in checked_prompts().items()}
    report = leak_report(found)
    n_leaks = sum(len(v) for v in found.values())
    del found, keys
    assert n_leaks == 0, report


def test_a_failing_leak_check_prints_counts_and_no_key(tmp_path):
    # PR #155 review, finding 1: pytest prints the values inside a failed assert, so the check must
    # assert on plain numbers. This plants a key that leaks into a prompt and runs the real check.
    import json
    import os
    import subprocess
    import sys
    from procrisk.agent import router4
    piece = " ".join(router4.SYSTEM.split()[:9])           # 9 words of the prompt: a leak
    rows = [{"answer": "SECRETKEY Corp", "alternatives": [], "evidence": [{"phrase": piece + " SECRETTAIL"}]},
            {"answer": 7.5, "alternatives": [], "evidence": [{"phrase": "a phrase that is long enough to count"}]}]
    path = tmp_path / "planted.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(Path(__file__)) +
                          "::test_no_prompt_holds_an_answer_key_or_a_company_name"],
                         capture_output=True, text=True, cwd=ROOT,
                         env={**os.environ, "LEAK_CHECK_QUESTIONS": str(path)})
    out = run.stdout + run.stderr
    assert run.returncode != 0 and "leaks per prompt (count only)" in out and "router4.SYSTEM: 1" in out
    assert "SECRETTAIL" not in out and piece not in out and "SECRETKEY" not in out


def test_answer_keys_reads_nested_values_and_short_names(tmp_path):
    import json
    path = tmp_path / "q.jsonl"
    rows = [{"answer": {"old": 1.5, "new": [2.25, {"x": 3000}]}, "alternatives": [["EY", 77.7]],
             "evidence": [{"phrase": "a phrase that is long enough to count here"}, "short"]},
            {"answer": "both", "alternatives": [], "evidence": []}]
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    numbers, texts, phrases = answer_keys(path)
    assert numbers == {1.5, 2.25, 3000.0, 77.7}
    assert texts == {"EY"}                      # "both" is a generic choice word
    assert phrases == {"a phrase that is long enough to count here"}


def test_small_numbers_must_match_a_key_exactly():
    keys = ({1.23, 45.6, 25.5}, set(), set())
    found = leaks("A ratio of 1.23 and a margin of 45.6 percent. Copy 25 characters.", keys, {})
    assert sorted(found) == ["1.23", "45.6"]


def test_short_scale_words_are_read():
    keys = ({45.6e9, 2e12, 7e6}, set(), set())
    found = leaks("About $45.6B, or 2 trillion, or 7M, or 45.6 bn.", keys, {})
    assert sorted(found) == sorted(["45.6B", "2 trillion", "7M", "45.6 bn"])


def test_a_piece_of_eight_words_from_an_evidence_phrase_is_a_leak():
    phrase = "We utilize foundries such as Taiwan Semiconductor Manufacturing Company Limited for our wafers"
    keys = (set(), set(), {phrase})
    assert leaks("Example: such as taiwan  semiconductor manufacturing company limited for our.", keys, {})
    assert leaks("Example: such as Taiwan Semiconductor Manufacturing Company Limited.", keys, {}) == []   # 7 words


def test_yes_and_no_are_generic_choice_words(tmp_path):
    # M5 freeze (D63): a prompt that says "No excerpts" or "names no company" cannot tell which
    # question has the answer "no", as with "both" and "neither".
    import json
    from procrisk.agent import ai_router
    rows = [{"answer": "No", "alternatives": [], "evidence": []}, {"answer": "yes", "alternatives": [], "evidence": []},
            {"answer": "No change", "alternatives": [], "evidence": []}]
    path = tmp_path / "q.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    keys = answer_keys(path)
    assert keys[1] == {"No change"}                   # only the exact words are skipped
    for prompt in (answer.LEVEL0_NOTE, ai_router.SYSTEM):
        assert leaks(prompt, keys, {}) == []


def test_capital_text_answers_match_in_capitals_only():
    keys = (set(), {"ALL"}, set())
    assert leaks("List all of them.", keys, {}) == []
    assert leaks("The answer is ALL.", keys, {}) == ["ALL"]


def test_the_level4_router_prompt_is_checked():
    """M6 task T2 (PR #145 review, finding 1): the leak check also reads the Level 4 router's fixed
    prompt. Its changing part is Level 3's build_prompt, which is exempt for the reason below."""
    from procrisk.agent import router4
    prompts = checked_prompts()
    assert prompts["router4.SYSTEM"] == router4.SYSTEM
    for q, _ in router4.EXAMPLES:
        assert q in prompts["router4.SYSTEM"]


def test_the_router_prompt_is_checked_in_router_mode():
    """M5 task S6 (specs/004-ai-router research R9): the leak check reads the AI router's fixed
    prompt (the task and the examples), but not its changing part, which lists every company and
    the fiscal years held from config/companies.json and the filings table."""
    import json
    from procrisk.agent import ai_router
    prompts = checked_prompts()
    assert prompts["ai_router.SYSTEM"] == ai_router.SYSTEM
    for q, _ in ai_router.EXAMPLES:
        assert q in prompts["ai_router.SYSTEM"]
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    changing = ai_router.build_prompt("q", aliases, [])
    assert leaks(changing, (set(), set(), set()), aliases)      # it names every company, so it is exempt
    assert not any(p == changing for p in prompts.values())


def test_a_number_inside_a_word_or_a_form_name_is_not_read():
    # PR #122 review, finding 1: "level2" was read as 2, and "10-K" as 1.
    keys = ({1.0, 2.0, 10.0}, set(), set())
    assert leaks("Choose level2 for a figure in a 10-K or a 10-K405.", keys, {}) == []
    assert leaks("The answer is 2.", keys, {}) == ["2"]


def test_the_router_prompt_labels_are_checked_too():
    # PR #122 review, finding 3: the fixed labels of the changing part also reach the model.
    from procrisk.agent import ai_router
    labels = checked_prompts()["ai_router.build_prompt labels"]
    assert labels == ai_router.build_prompt("", {}, [])
    assert "Companies (ticker: names):" in labels


def test_router_mode_flags_a_real_company_in_the_fixed_prompt(monkeypatch):
    # PR #122 review, finding 4: prove that router mode can fail.
    import json
    from procrisk.agent import ai_router
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    monkeypatch.setattr(ai_router, "SYSTEM", ai_router.SYSTEM + "\nQuestion: Did Boeing mention drought?")
    found = leaks(checked_prompts()["ai_router.SYSTEM"], (set(), set(), set()), aliases)
    assert found == ["Boeing"]


def test_the_question_file_can_be_chosen(monkeypatch, tmp_path):
    monkeypatch.delenv("LEAK_CHECK_QUESTIONS", raising=False)
    assert questions_path() == ROOT / "eval" / "questions_draft.jsonl"
    monkeypatch.setenv("LEAK_CHECK_QUESTIONS", str(tmp_path / "other.jsonl"))
    assert questions_path() == tmp_path / "other.jsonl"


def test_a_failure_report_shows_counts_never_keys():
    report = leak_report({"nodes.JUDGE_SYSTEM": ["164 thousand", "Ernst & Young LLP"], "answer.SYSTEM": []})
    assert "nodes.JUDGE_SYSTEM: 2" in report and "answer.SYSTEM: 0" in report
    assert "164" not in report and "Ernst" not in report


def test_the_leak_check_finds_planted_leaks():
    keys = ({164000.0}, {"Ernst & Young LLP"}, {"we utilize foundries, such as a large manufacturer"})
    aliases = {"F": ["Ford"], "AAPL": ["Apple"]}
    planted = ("Example: about 164 thousand staff. Auditor: Ernst & Young LLP. "
               "Text: we utilize foundries, such as a large manufacturer. Companies: Ford, AAPL.")
    assert sorted(leaks(planted, keys, aliases)) == sorted(
        ["164 thousand", "Ernst & Young LLP", "we utilize foundries, such as a large manufacturer", "Ford", "AAPL"])
    assert leaks("for each f in the list", keys, aliases) == []


def test_call_model_joins_text_and_uses_given_model():
    rt = FakeRuntime('{"answer": "x"}')
    res = answer.call_model(rt, "model-from-settings", "prompt")
    assert res["text"] == '{"answer": "x"}' and res["input_tokens"] == 100
    assert rt.kwargs["modelId"] == "model-from-settings"
    assert rt.kwargs["inferenceConfig"]["temperature"] == 0
    assert "never give investment advice" in rt.kwargs["system"][0]["text"]


def test_parse_reply_handles_fences_and_garbage():
    r = answer.parse_reply('```json\n{"answer": "a", "value": 5, "refused": false}\n```')
    assert r["value"] == 5 and r["quotes"] == [] and r["format_error"] is False
    assert answer.parse_reply("no json here")["format_error"] is True
    assert answer.parse_reply("{broken json")["format_error"] is True


def test_check_quotes_against_cited_chunk_and_filing():
    filing = "Intro.\nWe depend on a small number of suppliers for key components.\nOther text here."
    chunk = {"chunk_id": "a:1", "accession": "a", "text": "We depend on a small number of suppliers for key components."}
    reply = {"quotes": [{"chunk_id": "a:1", "quote": "We depend on a small number of suppliers for key components."},
                        {"chunk_id": "a:1", "quote": "We depend on a large number of suppliers for key components."},
                        {"chunk_id": "zzz", "quote": "Other text here is not long enough"}, "bad item"]}
    res = answer.check_quotes(reply, {"a:1": chunk}, {"a": filing}, check_quote)
    assert [r["status"] for r in res] == ["exact", "not_found", "not_found"]
    assert [r["in_cited_chunk"] for r in res] == [True, False, False]


def test_unknown_chunk_id_checked_only_against_retrieved_filings():
    other = "A sentence from another company's filing that is long enough."
    chunk = {"chunk_id": "a:1", "accession": "a", "text": "Our own text."}
    reply = {"quotes": [{"chunk_id": "made-up", "quote": other}]}
    res = answer.check_quotes(reply, {"a:1": chunk}, {"a": "Our own text.", "b": other}, check_quote)
    assert res[0]["status"] == "not_found"


def test_score_answers_names_sets_and_signs():
    spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    aliases = {"GOOGL": ["Alphabet", "Google"], "AMD": ["AMD"], "INTC": ["Intel"]}
    assert mod.correct({"answer_kind": "text", "answer": "PricewaterhouseCoopers LLP"}, {"answer": "PwC audited it."})
    assert mod.correct({"answer_kind": "text", "answer": "Ernst & Young LLP"}, {"answer": "Ernst and Young"})
    assert not mod.correct({"answer_kind": "text", "answer": "Ernst & Young LLP"}, {"answer": "KPMG"})
    assert mod.correct({"answer_kind": "set", "answer": ["AMD", "GOOGL", "INTC"]},
                       {"companies": ["Intel Corporation", "goog", "amd", {"bad": 1}]}, aliases)
    assert mod.correct({"answer_kind": "change", "answer": {"change": -3.3e9}}, {"value": -3.3e9})
    assert not mod.correct({"answer_kind": "change", "answer": {"change": -3.3e9}}, {"value": 3.3e9})


def test_score_answers_correct_rules():
    spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.correct({"answer_kind": "number", "answer": 132175000000.0}, {"value": "132,175 million"})
    assert not mod.correct({"answer_kind": "number", "answer": 1.0}, {"value": 1, "refused": True})
    assert mod.correct({"answer_kind": "text", "answer": "Ernst & Young LLP"},
                       {"answer": "The auditor was ernst & young llp."})
    assert mod.correct({"answer_kind": "change", "answer": {"change": 200}}, {"value": 200})
    # alternatives from config/question_review.json
    assert mod.correct({"answer_kind": "number", "answer": 138200, "alternatives": [140800]}, {"value": 140800})
    assert mod.correct({"answer_kind": "change", "answer": {"change": 100}, "alternatives": [1000]}, {"value": 1000})
    assert not mod.correct({"answer_kind": "number", "answer": 138200, "alternatives": [140800]}, {"value": 139000})
    # rounded ratios with an absolute tolerance (type P)
    acid = {"answer_kind": "number", "answer": 0.9376, "tolerance_abs": 0.006}
    assert mod.correct(acid, {"value": 0.94}) and mod.correct(acid, {"value": "0.94"})
    assert not mod.correct(acid, {"value": 0.93})                     # one digit off
    margin = {"answer_kind": "number", "answer": -4.189, "tolerance_abs": 0.06}
    assert mod.correct(margin, {"value": -4.2}) and not mod.correct(margin, {"value": 4.2})
    assert mod.correct(margin, {"value": "−4.2%"})                # Unicode minus
    assert not mod.correct(margin, {"value": -0.042})                 # a fraction, not a percentage
    assert not mod.correct(margin, {"value": -4.3})
    # hand-made kinds
    ch = {"answer_kind": "choice", "answer": "only fiscal 2025",
          "options": ["both", "only fiscal 2025", "only fiscal 2024", "neither"]}
    for good in ("Only fiscal 2025.", "Only the fiscal 2025 10-K", "only in FY2025", "Only fiscal year 2025"):
        assert mod.correct(ch, {"answer": good}), good
    for bad in ("only fiscal 2025, not both", "both", "only fiscal 20251", "fiscal 2025", "Both, and neither"):
        assert not mod.correct(ch, {"answer": bad}), bad
    assert mod.correct(dict(ch, answer="neither"), {"answer": "Neither 10-K mentions it."})
    tm = {"answer_kind": "terms", "answer": ["60%", "60 percent"]}
    for good in ("Approximately 60% each.", "about 60 % of revenue", "60 percent"):
        assert mod.correct(tm, {"answer": good}), good
    for bad in ("160% of revenue", "not 60%", "6%"):
        assert not mod.correct(tm, {"answer": bad}), bad
    assert not mod.correct(tm, {"answer": "60%", "refused": True})        # refusal path
    stem = {"answer_kind": "terms", "answer": ["paus", "discontinu"]}
    assert mod.correct(stem, {"answer": "Intel may be pausing or discontinuing 14A."})
    assert not mod.correct(stem, {"answer": "Intel would not pause it."})
    al = {"AAPL": ["Apple"], "BA": ["Boeing"]}
    assert mod.correct({"answer_kind": "set", "answer": ["AAPL", "BA"]}, {"companies": ["BA", "AAPL"]}, al)
    assert not mod.correct({"answer_kind": "set", "answer": ["AAPL", "BA"]}, {"companies": ["AAPL"]}, al)


def test_level_0_is_not_told_to_refuse_for_missing_excerpts():
    """The system prompt says to refuse when the excerpts do not hold the answer, and Level 0 never gets any. Its note must say that
    this does not apply, so that it can answer from memory (whole-project check, 5 Dec 2026)."""
    note = answer.LEVEL0_NOTE
    assert "does not apply" in note and "your own knowledge" in note and "only if you do not know" in note
    assert answer.build_prompt("Q?", []).startswith(note)
