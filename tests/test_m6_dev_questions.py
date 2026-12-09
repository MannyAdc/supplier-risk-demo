"""M6 task T9: two development questions for the new path, and the flags that run them.

The development set has no question for the many-companies two-year path, so the owner chose to
add two (option B, 2 Dec 2026). They have no key: the development run decides nothing (measurement
rules, section 1). No test here makes a paid call or opens a sealed folder.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import wording_overlap  # noqa: E402

DEV = ROOT / "eval" / "questions_m6_dev.jsonl"


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rows():
    return [json.loads(line) for line in DEV.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_the_two_development_questions_are_marked_as_such():
    qs = rows()
    assert [q["qid"] for q in qs] == ["DEV6-B-01", "DEV6-B-02"]
    assert all(q["qtype"] == "many_two_years" and "development only" in q["note"] for q in qs)
    assert all("answer" not in q for q in qs)          # no key: the run decides nothing


def test_their_wording_is_long_and_unusual():
    # The freeze runs the wording check of the sealed set against every tracked question, these two
    # included. A sealed question is flagged when it holds every content word of one of them, so
    # each has many content words, and a chance match is unlikely [inference].
    for q in rows():
        assert len(wording_overlap._content(q["question"])) >= 12, q["qid"]


def test_run_level4_loads_a_question_file_and_names_its_log():
    r4 = script("run_level4")
    args = r4.build_parser().parse_args(["--questions-file", str(DEV), "--dry-run"])
    assert args.questions_file == str(DEV)
    with pytest.raises(SystemExit):
        r4.build_parser().parse_args(["--questions-file", str(DEV), "--m6-set", "--dry-run"])
    qs = r4.load_file_questions(DEV)
    assert [q["qid"] for q in qs] == ["DEV6-B-01", "DEV6-B-02"]
    assert r4.log_name("20261202_1800", "deepseek.v3.2", False, questions_file=DEV) == \
        "20261202_1800_level4_deepseek.v3.2_questions_m6_dev.jsonl"
    assert r4.log_name("20261202_1800", "deepseek.v3.2", "m6") == "20261202_1800_level4_deepseek.v3.2_m6.jsonl"


@pytest.mark.parametrize("bad,why", [('{"qtype": "x", "question": "q?"}', "qid"),
                                     ('{"qid": "A", "qtype": "x", "question": "  "}', "question"),
                                     ('{"qid": "A", "qtype": "x", "question": "q?"}\n'
                                      '{"qid": "A", "qtype": "x", "question": "r?"}', "repeated")])
def test_a_bad_question_file_is_refused(tmp_path, bad, why):
    r4 = script("run_level4")
    path = tmp_path / "q.jsonl"
    path.write_text(bad + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=why):
        r4.load_file_questions(path)


def test_eval_retrieval_makes_vectors_only_for_a_file_and_prices_them_first():
    er = script("eval_retrieval")
    args = er.parse_args(["--questions-file", str(DEV), "--vectors-only", "--dry-run"])
    assert args.vectors_only and args.dry_run
    qs = rows()
    cache = {er.vec_key(qs[0]["question"], 256): "[0]"}
    missing = er.missing_vectors(qs, cache, (256, 1024))
    assert missing == [("DEV6-B-01", 1024), ("DEV6-B-02", 256), ("DEV6-B-02", 1024)]
    tokens, usd = er.vectors_estimate(qs, missing, price_per_million=0.026004)
    assert tokens == sum(len(q["question"]) // 4 + 1 for q in (qs[0], qs[1], qs[1]))
    assert usd == pytest.approx(tokens * 0.026004 / 1e6)


def test_vectors_only_needs_a_file_and_a_cost_flag():
    er = script("eval_retrieval")
    assert er.main(["--vectors-only", "--dry-run"]) == 2                          # no file
    assert er.main(["--questions-file", str(DEV), "--vectors-only"]) == 2         # no cost flag
    assert er.main(["--questions-file", str(DEV)]) == 2                           # a file only with --vectors-only


def test_the_usage_texts_name_the_new_flags():
    assert "--questions-file" in script("run_level4").__doc__
    assert "--vectors-only" in script("eval_retrieval").__doc__


# --- PR #153 review fixes -----------------------------------------------------------------------

class NoAws:
    """Stands in for boto3.Session and fails the test if anything builds one."""
    def __init__(self, *a, **k):
        raise AssertionError("an AWS session was built")


def test_dry_run_and_confirm_cost_go_only_with_vectors_only(monkeypatch):
    # Finding 1: before, argparse refused --dry-run here. Now it must stop, never take the paid route.
    er = script("eval_retrieval")
    monkeypatch.setattr(er.boto3, "Session", NoAws)
    for argv in (["--m6-set", "--dry-run"], ["--dry-run"], ["--confirm-cost"], ["--m5-set", "--confirm-cost"]):
        assert er.main(argv) == 2, argv
    assert er.main(["mytag", "--questions-file", str(DEV), "--vectors-only", "--dry-run"]) == 2    # finding 6


def test_a_path_in_a_sealed_folder_is_refused_before_it_is_read():
    # Finding 4: the made-up file names below do not exist, and the refusal comes before any read.
    from procrisk import testset
    for folder in ("sealed", "sealed_m5", "sealed_m6"):
        with pytest.raises(ValueError, match="sealed folder"):
            testset.load_question_file(ROOT / "eval" / folder / "not_a_file.jsonl", ROOT)
    with pytest.raises(ValueError, match="sealed folder"):
        testset.load_question_file(ROOT / "eval" / "sub" / ".." / "sealed_m6" / "x.jsonl", ROOT)
    assert [q["qid"] for q in testset.load_question_file(DEV, ROOT)] == ["DEV6-B-01", "DEV6-B-02"]


def test_a_log_stem_that_looks_like_a_set_is_refused():
    # Finding 5
    r4 = script("run_level4")
    for name in ("eval/extra_m6.jsonl", "eval/x_m5.jsonl", "eval/x_test.jsonl", "eval/a b.jsonl"):
        with pytest.raises(ValueError, match="log name"):
            r4.log_name("20261202_1800", "deepseek.v3.2", False, questions_file=name)


def test_missing_vectors_count_each_text_once():
    # Finding 6
    er = script("eval_retrieval")
    qs = [{"qid": "A", "question": "Same text?"}, {"qid": "B", "question": "Same text?"}]
    assert er.missing_vectors(qs, {}, (256,)) == [("A", 256)]


class FakeEmbedder:
    def __init__(self, fail_after=None):
        self.calls, self.fail_after = 0, fail_after

    def embed(self, text, dims):
        if self.fail_after is not None and self.calls >= self.fail_after:
            raise RuntimeError("Bedrock error")
        self.calls += 1
        return [0.5] * 2, 10


def vectors_setup(monkeypatch, tmp_path, embedder):
    er = script("eval_retrieval")
    cache = tmp_path / "question_vectors.json"
    cache.write_text(json.dumps({"256:old": "[1]"}), encoding="utf-8")
    monkeypatch.setattr(er, "CACHE", cache)
    monkeypatch.setattr(er.config, "load_env", lambda: None)
    monkeypatch.setattr(er.config, "model", lambda name: "amazon.titan-embed-text-v2:0")
    monkeypatch.setattr(er.boto3, "Session", lambda **k: type("S", (), {"client": lambda *a, **kw: None})())
    monkeypatch.setattr(er.embed, "TitanEmbedder", lambda client, model: embedder)
    return er, cache


def test_the_vectors_dry_run_builds_no_aws_session(monkeypatch, tmp_path):
    er, cache = vectors_setup(monkeypatch, tmp_path, FakeEmbedder())
    monkeypatch.setattr(er.boto3, "Session", NoAws)
    assert er.main(["--questions-file", str(DEV), "--vectors-only", "--dry-run"]) == 0
    assert json.loads(cache.read_text(encoding="utf-8")) == {"256:old": "[1]"}


def test_confirm_cost_writes_only_the_missing_vectors_and_keeps_the_old(monkeypatch, tmp_path):
    emb = FakeEmbedder()
    er, cache = vectors_setup(monkeypatch, tmp_path, emb)
    assert er.main(["--questions-file", str(DEV), "--vectors-only", "--confirm-cost"]) == 0
    saved = json.loads(cache.read_text(encoding="utf-8"))
    assert emb.calls == 4 and len(saved) == 5 and saved["256:old"] == "[1]"


def test_an_embedder_error_still_saves_what_was_paid_for(monkeypatch, tmp_path):
    er, cache = vectors_setup(monkeypatch, tmp_path, FakeEmbedder(fail_after=1))
    with pytest.raises(RuntimeError, match="Bedrock error"):
        er.main(["--questions-file", str(DEV), "--vectors-only", "--confirm-cost"])
    saved = json.loads(cache.read_text(encoding="utf-8"))
    assert len(saved) == 2 and saved["256:old"] == "[1]"


def test_run_level4_stops_at_missing_vectors_and_honours_only(monkeypatch, tmp_path, capsys):
    # Finding 7: the vector check runs before any database connection.
    r4 = script("run_level4")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "companies.json").write_text(
        (ROOT / "config" / "companies.json").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "data" / "processed").mkdir(parents=True)
    (tmp_path / "data" / "processed" / "question_vectors.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(r4, "ROOT", tmp_path)
    monkeypatch.setattr(r4.config, "load_env", lambda: None)
    with pytest.raises(SystemExit) as stop:
        r4.main(["--questions-file", str(DEV), "--only", "^DEV6-B-02$", "--dry-run"])
    assert stop.value.code == 2
    err = capsys.readouterr().err
    assert "DEV6-B-02" in err and "DEV6-B-01" not in err


def test_d83_and_the_rules_close_the_fairness_gaps():
    # Findings 2, 3 and 8
    d83 = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8").split("## D83.")[1]
    for needle in ("not a leak", "12 filings", "40 filings", "only to fix an error", "re-reading"):
        assert needle in d83, needle
    rules = (ROOT / "specs" / "005-level3-search" / "measurement-rules.md").read_text(encoding="utf-8")
    section1 = rules.split("## 1.")[1].split("## 2.")[0]
    assert "never to improve an answer" in section1 and "written after the seal" in section1
