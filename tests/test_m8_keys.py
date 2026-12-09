"""The check of the hidden answer keys before the final test (specs/007-search-tuning/key-check.md). Made-up questions only."""
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import hidden_m8  # noqa: E402


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def place(i):
    return {"accession": "a", "phrase": f"The passage number {i}."}


ROWS = [{"id": f"M8-C-0{i}", "question": f"Question {i}?", "ticker": "AMD", "fiscal_year": 2025, "answer_kind": "terms", "answer": [f"secret{i}"],
         "alternatives": [], "needs": [[place(i)]]} for i in range(1, 4)]
TEXTS = {"a": {"ticker": "AMD", "fiscal_year": 2025, "text": "The whole report."}, "b": {"ticker": "XXX", "fiscal_year": 2025, "text": "Not needed."}}


def make(root, rows):
    f = root / "eval" / "somewhere" / "q.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (root / "eval" / "test_set_m8_seal.json").write_text(json.dumps(
        {"file": "eval/somewhere/q.jsonl", "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "total": len(rows), "unsealed": True}), encoding="utf-8")
    return root


@pytest.fixture
def root(tmp_path):
    return make(tmp_path, ROWS)


@pytest.fixture
def keys(monkeypatch):
    """The tool with made-up reports and a format check that accepts every key without the word BAD."""
    k = _load("m8_keys")
    monkeypatch.setattr(k.check_m8_set, "load_texts", lambda: TEXTS)
    monkeypatch.setattr(k.check_m8_set, "check", lambda lines, mode, texts: (["check"], not any("BAD" in x for x in lines)))
    return k


def agents(k, root, n, left=0):
    """The answering and attacking agents write one line for each question, except the last `left` ones."""
    for part, given, made in (("answer", "questions", "answers"), ("keys", "keys", "attacks")):
        for f in (root / k.FOLDER / f"round_{n}" / part).glob(f"{given}_*.jsonl"):
            ids = [json.loads(x)["id"] for x in f.read_text(encoding="utf-8").splitlines()]
            f.with_name(f.name.replace(given, made)).write_text("".join(json.dumps({"id": i}) + "\n" for i in ids[:len(ids) - left]), encoding="utf-8")


def judge(k, root, n, fixes):
    """The judge writes a draft, and the check ends the round when it passes."""
    agents(k, root, n)
    (root / k.FOLDER / f"round_{n}" / "draft.json").write_text(json.dumps(fixes), encoding="utf-8")
    return k.check(root)


def rounds(k, root, *all_fixes):
    """Plays rounds: export, then the judge's corrections. Returns the exit code of the first step that fails."""
    for n, fixes in enumerate(all_fixes, start=1):
        code = k.export(root, n) or judge(k, root, n, fixes)
        if code:
            return code
    return 0


def test_the_final_test_does_not_run_before_the_keys_are_checked(root):
    with pytest.raises(hidden_m8.HiddenError, match="not checked"):
        hidden_m8.final(root)
    assert "hidden_m8.final(" in (ROOT / "scripts" / "m8_hidden.py").read_text(encoding="utf-8")


def test_corrections_of_every_round_reach_the_final_test(root, keys):
    """Audit of PR #180: a later judge could lose a correction, or half of it."""
    needs = [[place(1), place(9)]]
    first = {"M8-C-01": {"answer": ["better"], "drops": True}, "M8-C-02": None}
    assert rounds(keys, root, first, {"M8-C-01": {"needs": needs}}, {}, {}) == 0
    assert keys.finish(root) == 0
    got = {q["qid"]: (q["answer"], q["needs"]) for q in hidden_m8.final(root)}
    assert got == {"M8-C-01": (["better"], needs), "M8-C-03": (ROWS[2]["answer"], ROWS[2]["needs"])}


def test_the_next_round_reads_the_corrected_keys_without_the_questions_left_out(root, keys):
    rounds(keys, root, {"M8-C-01": {"answer": ["better"], "drops": True}, "M8-C-02": None}, {})
    text = "".join(p.read_text(encoding="utf-8") for p in (root / keys.FOLDER / "round_2").rglob("keys_*.jsonl"))
    assert "better" in text and "secret1" not in text and "M8-C-02" not in text


@pytest.mark.parametrize("all_fixes, done", [(({}, {}), True), (({},), False), (({"M8-C-01": None}, {}), False), (({}, {"M8-C-01": None}, {}), False)])
def test_the_check_ends_after_two_clean_rounds_in_a_row(root, keys, all_fixes, done):
    rounds(keys, root, *all_fixes)
    assert (keys.finish(root) == 0) is done


def test_after_5_rounds_only_added_places_and_wordings_stay(root, keys):
    """A question whose answer was still wrong in the last round is left out. One that only got more places keeps them."""
    last = {"M8-C-01": {"answer": ["another"], "drops": True}, "M8-C-02": {"answer": ["secret2", "also right"], "needs": [[place(2), place(8)]]}}
    one = {"M8-C-03": {"answer": ["secret3", "x"]}}
    assert rounds(keys, root, one, {}, one, {}, last) == 0
    assert keys.export(root, 6) != 0 and keys.finish(root) == 0
    assert {q["qid"]: q["answer"] for q in hidden_m8.final(root)} == {"M8-C-02": ["secret2", "also right"], "M8-C-03": ["secret3", "x"]}


def test_a_correction_cannot_drop_a_place_silently(root, keys):
    """Audit of PR #180: a judge who writes only the new passage deleted the others."""
    assert rounds(keys, root, {"M8-C-01": {"needs": [[place(9)]]}}) != 0
    assert judge(keys, root, 1, {"M8-C-01": {"needs": [[place(9)]], "drops": True}}) == 0
    assert (keys.export(root, 2) or judge(keys, root, 2, {}) or keys.export(root, 3) or judge(keys, root, 3, {}) or keys.finish(root)) == 0
    assert hidden_m8.final(root)[0]["needs"] == [[place(9)]] and "drops" not in hidden_m8.final(root)[0]


@pytest.mark.parametrize("row, fix", [({"answer": ["right", "also right"]}, {"answer": ["third"]}),
                                      ({"answer_kind": "number", "answer": 5.0, "alternatives": [5.1]}, {"alternatives": [4.9]}),
                                      ({"answer_kind": "number", "answer": 5.0}, {"answer": 7.0}),
                                      ({"answer_kind": "explain", "answer": ["One.", "Two."], "needs": [[place(1), place(2)], [place(1)]]},
                                       {"needs": [[place(1), place(2)], [place(3)]]})])          # place 1 still serves the other fact
def test_a_correction_cannot_drop_an_accepted_answer_silently(tmp_path, keys, row, fix):
    """Audit of PR #180: a judge who writes only the new wording deleted the others."""
    root = make(tmp_path, [{**ROWS[0], **row}])
    assert rounds(keys, root, {"M8-C-01": fix}) != 0 and judge(keys, root, 1, {"M8-C-01": {**fix, "drops": True}}) == 0


def test_a_round_with_unfinished_agents_does_not_count(root, keys):
    """Audit of PR #180: an agent that stopped half way through gave a clean round."""
    assert keys.export(root, 1) == 0
    draft = root / keys.FOLDER / "round_1" / "draft.json"
    draft.write_text("{}", encoding="utf-8")
    assert keys.check(root) != 0                                                    # no agent delivered anything
    agents(keys, root, 1, left=1)
    assert keys.check(root) != 0 and draft.exists()
    agents(keys, root, 1)
    assert keys.check(root) == 0


def test_a_judge_that_stops_before_the_check_passes_has_not_finished_the_round(root, keys):
    """Audit of PR #180: a half-written file counted as a finished round."""
    assert keys.export(root, 1) == 0
    (root / keys.FOLDER / "round_1" / "draft.json").write_text("{", encoding="utf-8")
    assert keys.check(root) != 0 and keys.export(root, 2) != 0
    assert keys.export(root, 1) == 0 and judge(keys, root, 1, {}) == 0 and keys.export(root, 2) == 0


def test_an_unreadable_file_of_an_agent_is_named(root, keys, capsys):
    """Audit of PR #180: the judge saw only an error name, the same as for its own broken draft."""
    assert keys.export(root, 1) == 0
    agents(keys, root, 1)
    folder = root / keys.FOLDER / "round_1"
    (folder / "draft.json").write_text("{}", encoding="utf-8")
    answers = folder / "answer" / "answers_1.jsonl"
    good = answers.read_text(encoding="utf-8")
    for bad in (b'{"id": "M8-C-01", "passage": "an "unescaped" quote"}', "{\"id\": \"M8-C-01\", \"passage\": \"it’s\"}".encode("cp1252")):
        answers.write_bytes(bad)
        assert keys.check(root) != 0 and "answers_1" in capsys.readouterr().err
    answers.write_text(good, encoding="utf-8-sig")                                  # PowerShell's UTF-8 is fine
    assert keys.check(root) == 0


def test_too_many_questions_left_out_end_the_test(root, keys, monkeypatch):
    """No choice is left for later: the final test does not run, and today's search stays (key-check.md)."""
    monkeypatch.setattr(keys, "MAX_LEFT_OUT", 1)
    rounds(keys, root, {"M8-C-01": None, "M8-C-02": None}, {}, {})
    assert keys.finish(root) != 0 and not (root / hidden_m8.KEYS).exists()


def test_no_round_follows_a_finished_check(root, keys):
    assert rounds(keys, root, {}, {}) == 0
    assert keys.export(root, 3) != 0                                                # two clean rounds end it


def test_an_unfinished_round_starts_again_with_an_empty_folder(root, keys):
    assert keys.export(root, 1) == 0
    old = root / keys.FOLDER / "round_1" / "answer" / "answers_1.jsonl"
    old.write_text("x", encoding="utf-8")
    assert keys.export(root, 1) == 0 and not old.exists()


def test_a_bad_correction_stops_before_the_next_round(root, keys):
    """Audit of PR #180: the format was checked only at the very end."""
    assert rounds(keys, root, {"M8-C-01": {"answer": ["BAD"], "drops": True}}, {}) != 0
    assert not (root / keys.FOLDER / "round_2").exists()
    assert judge(keys, root, 1, {"M8-C-01": {"question": "New?"}}) != 0              # a correction cannot change a question


def test_a_correction_changed_after_the_next_round_read_the_keys_is_refused(root, keys):
    assert rounds(keys, root, {"M8-C-01": {"answer": ["better"], "drops": True}}, {}, {}) == 0
    (root / keys.FOLDER / "round_1" / "fixes.json").write_text('{"M8-C-01": {"answer": ["other"], "drops": true}}', encoding="utf-8")
    assert keys.finish(root) != 0


def test_finished_keys_cannot_be_changed(root, keys):
    """Audit of PR #180: a second finish replaced the keys, also after a result was known."""
    rounds(keys, root, {}, {})
    assert keys.finish(root) == 0 and keys.finish(root) != 0
    record = json.loads((root / hidden_m8.KEYS).read_text(encoding="utf-8"))
    (root / record["file"]).write_text('{"M8-C-03": null}', encoding="utf-8")
    with pytest.raises(hidden_m8.HiddenError, match="changed"):
        hidden_m8.final(root)


def test_the_keys_must_be_committed_before_the_first_run(tmp_path):
    h = _load("m8_hidden")

    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.hooksPath=none", *args], cwd=tmp_path, check=True,
                       capture_output=True)

    git("init", "-q")
    f = tmp_path / "eval" / "m8_key_check.json"
    f.parent.mkdir()
    f.write_text("{}", encoding="utf-8")
    assert not h.committed(tmp_path, "eval/m8_key_check.json")
    git("add", "-A")
    assert not h.committed(tmp_path, "eval/m8_key_check.json")
    git("commit", "-q", "-m", "keys")
    assert h.committed(tmp_path, "eval/m8_key_check.json")
    f.write_text('{"a": 1}', encoding="utf-8")
    assert not h.committed(tmp_path, "eval/m8_key_check.json")


def test_questions_with_the_same_passages_count_once(tmp_path, keys):
    """confirm.md: a shared key must not count twice. Two wins are the margin of rule 1."""
    root = make(tmp_path, [ROWS[0], {**ROWS[1], "needs": ROWS[0]["needs"]}, ROWS[2]])
    rounds(keys, root, {}, {})
    assert keys.finish(root) == 0
    assert [q["qid"] for q in hidden_m8.final(root)] == ["M8-C-01", "M8-C-03"]


def test_the_run_stops_when_the_database_changed(monkeypatch):
    """Audit of PR #180: today's search reads Postgres, which no file hash covers."""
    h = _load("m8_hidden")
    monkeypatch.setattr(h, "database_hash", lambda conn: "another")
    with pytest.raises(SystemExit, match="database"):
        h.same_database(None)


def test_the_agents_who_answer_first_cannot_see_the_keys_in_their_folder(root, keys):
    """Audit of PR #180: the keys were in the same folder."""
    assert keys.export(root, 1) == 0
    folder = root / keys.FOLDER / "round_1"
    blind = "".join(p.read_text(encoding="utf-8") for p in (folder / "answer").rglob("*") if p.is_file())
    with_keys = "".join(p.read_text(encoding="utf-8") for p in (folder / "keys").glob("keys_*.jsonl"))
    assert all(r["question"] in blind and r["question"] in with_keys for r in ROWS)
    assert "secret" not in blind and "passage number" not in blind and "secret1" in with_keys
    assert [p.name for p in (root / keys.FOLDER / "filings").iterdir()] == ["AMD_2025.txt"]
