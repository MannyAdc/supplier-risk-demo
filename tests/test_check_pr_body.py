"""The pull request text check (AGENTS.md, "What a pull request must be"; the owner's decision of
3 Dec 2026). A pull request's text must hold the template's sections, each with real content, and
its Tests section must say how the new test failed first, or that there is no new behaviour."""
import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "pr-text.yml"
TEMPLATE = ROOT / ".github" / "pull_request_template.md"


def _mod():
    spec = importlib.util.spec_from_file_location("check_pr_body", ROOT / "scripts" / "check_pr_body.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


GOOD = """Fix the judge's question on the new path.

## Problem
The judge reads one filing but gets the whole two-year question.

## Evidence
The tiny test on 3 Dec 2026: 6 of 6 lost filings turned yes, 3 of 3 controls stayed no.

## Change
The judge gets a one-filing note.

## Tests
Red commit abc1234: test_judge_note failed, because the prompt had no note. Green commit def5678.

## Limits
Small sample. One model.
"""


def test_a_full_text_passes():
    assert _mod().problems(GOOD) == []


@pytest.mark.parametrize("section", ["Problem", "Evidence", "Change", "Tests", "Limits"])
def test_each_missing_section_is_named(section):
    text = re.sub(rf"## {section}\n[^\n]*\n", "", GOOD)
    assert any(section in p for p in _mod().problems(text))


def test_a_section_with_only_the_template_comment_is_empty():
    text = GOOD.replace("Small sample. One model.", "<!-- What this does not show. -->")
    assert any("Limits" in p and "empty" in p for p in _mod().problems(text))


def test_tests_must_say_how_the_test_failed_or_that_there_is_no_new_behaviour():
    m = _mod()
    no_red = GOOD.replace("test_judge_note failed, because the prompt had no note. ", "")
    assert any("Tests" in p for p in m.problems(no_red))
    records = no_red.replace("Red commit abc1234: Green commit def5678.", "No new behaviour: a record only.")
    assert not any("Tests" in p for p in m.problems(records))


def test_section_headings_are_exactly_two_hashes_in_any_case():
    """PR #159 review: only "##" bounds a section, so a "###" subheading stays inside its parent."""
    m = _mod()
    assert m.problems(GOOD.replace("## Evidence", "## evidence")) == []
    assert any("Evidence" in p for p in m.problems(GOOD.replace("## Evidence", "### Evidence")))
    sub = GOOD.replace("## Tests\n", "## Tests\n### Red commit\n")
    assert m.problems(sub) == []
    assert m.problems(GOOD.replace("## Limits", "## Limits ##")) == []


def test_a_near_miss_heading_is_named_with_the_exact_form():
    out = _mod().problems(GOOD.replace("## Tests", "## Tests and results"))
    assert any("Missing section: ## Tests" in p and "exactly" in p for p in out)


def test_headings_inside_code_blocks_or_comments_do_not_count():
    m = _mod()
    fenced = "```\n## Problem\nfake\n```\n" + GOOD.replace("The judge reads one filing but gets the whole two-year question.", "")
    assert any("Problem" in p and "empty" in p for p in m.problems(fenced))
    commented = GOOD.replace("## Limits\nSmall sample. One model.", "<!--\n## Limits\nfake\n-->")
    assert any("Missing section: ## Limits" in p for p in m.problems(commented))


def test_a_section_named_twice_fails():
    out = _mod().problems(GOOD + "\n## Tests\nRed commit abc1234 failed again.\n")
    assert any("twice" in p and "Tests" in p for p in out)


def test_an_unclosed_comment_is_not_content():
    text = GOOD.replace("Small sample. One model.", "<!-- What this does not show.")
    assert any("Limits" in p and "empty" in p for p in _mod().problems(text))


@pytest.mark.parametrize("tests_text", ["Added a failsafe. No red commit.", "Nothing here can fail.",
                                        "Fixes a failure in docs.", "test_x failed before the change."])
def test_the_tests_rule_needs_a_commit_and_the_word_failed(tests_text):
    """PR #159 review: "fail" anywhere was paperwork. Now a commit SHA and "failed" are both needed."""
    text = re.sub(r"## Tests\n[^\n]*\n", f"## Tests\n{tests_text}\n", GOOD)
    assert any("Tests" in p for p in _mod().problems(text))


def test_stripping_many_unclosed_comments_takes_linear_time():
    import time
    t0 = time.perf_counter()
    _mod().problems("<!--" * 20000 + GOOD)
    assert time.perf_counter() - t0 < 1.0


# The git check (PR #159 review findings 1 and 2): the named red commit must be in the pull request
# and touch only tests/, and "No new behaviour" must not change code.

def _git(repo, *args):
    import subprocess
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=repo,
                          check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    _git(tmp_path, "init", "-q")
    (tmp_path / "README.md").write_text("base\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    base = _git(tmp_path, "rev-parse", "HEAD")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("def test_x(): assert False\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "red")
    red = _git(tmp_path, "rev-parse", "HEAD")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "x.py").write_text("X = 1\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "green")
    head = _git(tmp_path, "rev-parse", "HEAD")
    return tmp_path, base, red, head


def _with_tests(line):
    return re.sub(r"## Tests\n[^\n]*\n", f"## Tests\n{line}\n", GOOD)


def test_the_named_red_commit_must_be_a_tests_only_commit_of_the_pull_request(repo):
    path, base, red, head = repo
    m = _mod()
    ok = _with_tests(f"Red commit {red[:7]}: test_x failed. Green commit {head[:7]}.")
    assert m.git_problems(ok, base, head, cwd=path) == []
    green_only = _with_tests(f"Commit {head[:7]}: test_x failed before.")
    assert m.git_problems(green_only, base, head, cwd=path)
    outside = _with_tests(f"Red commit {base[:7]}: test_x failed.")
    assert m.git_problems(outside, base, head, cwd=path)


def test_no_new_behaviour_must_not_change_code(repo):
    path, base, red, head = repo
    m = _mod()
    text = _with_tests("No new behaviour: a record only.")
    assert any("src/x.py" in p for p in m.git_problems(text, base, head, cwd=path))
    (path / "docs.md").write_text("a fix\n")
    _git(path, "add", ".")
    _git(path, "commit", "-q", "-m", "docs")
    docs = _git(path, "rev-parse", "HEAD")
    assert m.git_problems(text, head, docs, cwd=path) == []


def test_main_runs_the_git_check_with_the_shas_from_the_environment(repo, monkeypatch):
    path, base, red, head = repo
    m = _mod()
    monkeypatch.chdir(path)
    monkeypatch.setenv("BASE_SHA", base)
    monkeypatch.setenv("HEAD_SHA", head)
    monkeypatch.setenv("PR_BODY", _with_tests(f"Red commit {red[:7]}: test_x failed."))
    assert m.main(["--git"]) == 0
    monkeypatch.setenv("PR_BODY", _with_tests(f"Red commit {head[:7]}: test_x failed."))
    assert m.main(["--git"]) == 1


# The audit loop (the owner, 4 Dec 2026: "I don't want this behavior to slip out of this development process"). A pull request
# that is ready names its audits, and the last two found no mistake in the final version.

def _audits(*lines):
    return GOOD + "\n## Audits\n" + "\n".join(f"- {x}" for x in lines) + "\n"


def test_a_ready_pull_request_needs_two_clean_audits_in_a_row_of_its_final_version(repo):
    path, base, red, head = repo
    m = _mod()
    r, h = red[:7], head[:7]

    def ok(*lines):
        return m.audit_problems(_audits(*lines), base, head, cwd=path) == []

    assert ok(f"Audit 1 ({r}): 4 mistakes, fixed", f"Audit 2 ({h}): 0 mistakes", f"Audit 3 ({h}): no mistakes")
    assert not ok(f"Audit 1 ({h}): 0 mistakes")                                         # only one
    assert not ok(f"Audit 1 ({h}): 0 mistakes", f"Audit 2 ({h}): 1 mistake, fixed")      # the last one found something
    assert not ok(f"Audit 1 ({h}): 0 mistakes", f"Audit 2 ({h}): 2 mistakes", f"Audit 3 ({h}): 0 mistakes")
    assert not ok(f"Audit 1 ({r}): 0 mistakes", f"Audit 2 ({r}): 0 mistakes")            # the code changed after them
    assert not ok(f"Audit 1 ({h}): 10 mistakes", f"Audit 2 ({h}): 10 mistakes")
    assert not ok("Audit 1 (1234567): 0 mistakes", "Audit 2 (1234567): 0 mistakes")      # not a commit of this repository
    assert m.audit_problems(GOOD, base, head, cwd=path)


def test_a_merge_of_main_after_the_audits_needs_no_new_ones(repo):
    path, base, red, head = repo
    _git(path, "switch", "-q", "-c", "other", base)
    (path / "docs.md").write_text("main moved\n")
    _git(path, "add", ".")
    _git(path, "commit", "-q", "-m", "main")
    main = _git(path, "rev-parse", "HEAD")
    _git(path, "switch", "-q", "--detach", head)
    _git(path, "merge", "-q", "--no-edit", main)
    merged, h = _git(path, "rev-parse", "HEAD"), head[:7]
    assert _mod().audit_problems(_audits(f"Audit 1 ({h}): 0 mistakes", f"Audit 2 ({h}): 0 mistakes"), main, merged, cwd=path) == []


def test_the_loop_has_no_round_limit(repo):
    """The owner, 8 Dec 2026: "continue the loops even after 5 times. do your job thoroughly." (specs/013)"""
    path, base, red, head = repo
    h, m = head[:7], _mod()
    left = "Left for the owner: the last fix was not audited again"
    # The old limit and well past it (PR #233, second review). An even count ends in one clean audit after a
    # mistake, an odd one in a mistake: never two clean ones in a row (PR #233, fourth review). 26 tries a clean last
    # audit well past the old limit too (seventh review).
    for count in (5, 6, 7, 25, 26):
        rounds = [f"Audit {n} ({h}): " + ("1 mistake, fixed" if n % 2 else "0 mistakes") for n in range(1, count + 1)]
        assert m.audit_problems(_audits(*rounds), base, head, cwd=path)
        problems = m.audit_problems(_audits(*rounds, left), base, head, cwd=path)   # a note for the owner no longer ends the loop
        assert problems and "however many rounds" in problems[0] and "Left for the owner" not in problems[0], count
        # The same rounds with two more clean audits of the final version pass (PR #233, third review: 5 too).
        clean = [f"Audit {n} ({h}): 0 mistakes" for n in (count + 1, count + 2)]
        assert m.audit_problems(_audits(*rounds, *clean), base, head, cwd=path) == [], count
        assert m.audit_problems(_audits(*rounds, *clean, left), base, head, cwd=path) == [], count   # the line stays allowed


@pytest.mark.parametrize("line", ["Audit 3 (SHA): one mistake, open", "Audit 3 (SHA): 1 small mistake, fixed", "**Audit 3** (SHA): 0 mistakes",
                                  "Audit 3 (`SHA`): found 1 mistake, fixed", "Audit 3: 2 mistakes", "Audits 3 and 4 (SHA): 1 mistake, fixed",
                                  "The third, Audit 3 (SHA): 1 mistake", "Audit 3 (SHA): 0 mistakes in the code, 2 in the text, open"])
def test_an_audit_line_in_another_form_fails_instead_of_being_skipped(repo, line):
    """Audit of PR #181: such a line was ignored, so a pull request with an open mistake passed."""
    path, base, red, head = repo
    h = head[:7]
    clean = [f"Audit {n} ({h}): 0 mistakes" for n in (1, 2)]
    text = _audits(*clean, line.replace("SHA", h))
    assert any("Audit" in p and "3" in p for p in _mod().audit_problems(text, base, head, cwd=path))


def test_a_text_saved_by_powershell_is_read(tmp_path):
    """Audit of PR #181: its first heading was not recognised, because of the byte order mark."""
    body = tmp_path / "body.md"
    body.write_text(GOOD[GOOD.index("## Problem"):], encoding="utf-8-sig")
    assert _mod().main([str(body)]) == 0


def test_a_wrong_line_with_an_emoji_is_shown_on_a_console_without_unicode(repo):
    """Audit of PR #181: the console could not print it, so the check stopped with a traceback."""
    import os
    import subprocess
    import sys
    path, base, red, head = repo
    text = _with_tests(f"Red commit {red[:7]}: test_x failed.") + f"\n## Audits\n- Audit 1 ({head[:7]}): 0 mistakes ✅\n"
    (path / "body.md").write_text(text, encoding="utf-8")
    run = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_pr_body.py"), "body.md", "--ready", "--base", base, "--head", head],
                         cwd=path, capture_output=True, env={**os.environ, "PYTHONIOENCODING": "ascii"})
    assert run.returncode == 1 and b"Traceback" not in run.stderr and b"another form" in run.stdout, run.stderr


def test_the_audits_section_may_end_with_the_footer_and_nothing_else(repo):
    path, base, red, head = repo
    h, m = head[:7], _mod()
    good = _audits(f"Audit 1 ({h}): 0 mistakes", f"Audit 2 ({h}): 0 mistakes.") + "\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n"
    assert m.audit_problems(good, base, head, cwd=path) == []
    assert m.audit_problems(good.replace("- Audit 1", "1. Audit 1"), base, head, cwd=path)               # a numbered list
    assert m.audit_problems(good.replace("\n🤖", "\nAudits were quick.\n🤖"), base, head, cwd=path)        # free text


def test_ready_also_checks_the_commits(repo, monkeypatch):
    """Audit of PR #181: --ready alone did nothing and passed."""
    path, base, red, head = repo
    monkeypatch.chdir(path)
    for name, value in (("BASE_SHA", base), ("HEAD_SHA", head), ("PR_BODY", _with_tests(f"Red commit {red[:7]}: test_x failed."))):
        monkeypatch.setenv(name, value)
    assert _mod().main(["--ready"]) == 1


def test_a_draft_needs_no_audits_yet_and_a_ready_one_does(repo, monkeypatch, capsys):
    path, base, red, head = repo
    m = _mod()
    monkeypatch.chdir(path)
    for name, value in (("BASE_SHA", base), ("HEAD_SHA", head), ("PR_BODY", _with_tests(f"Red commit {red[:7]}: test_x failed."))):
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("PR_DRAFT", "true")
    assert m.main(["--git"]) == 0
    assert m.main(["--git", "--ready"]) == 1                                             # before "gh pr ready"
    monkeypatch.setenv("PR_DRAFT", "false")
    assert m.main(["--git"]) == 1 and "## Audits" in capsys.readouterr().out
    assert "PR_DRAFT: ${{ github.event.pull_request.draft }}" in WORKFLOW.read_text(encoding="utf-8")
    assert "## Audits" in TEMPLATE.read_text(encoding="utf-8")


def test_an_empty_or_missing_text_fails():
    m = _mod()
    assert m.problems("")
    assert m.problems(None)


def test_the_script_reads_the_text_from_the_environment_and_exits_1_on_problems(monkeypatch, capsys):
    m = _mod()
    monkeypatch.setenv("PR_BODY", GOOD)
    assert m.main([]) == 0
    monkeypatch.setenv("PR_BODY", "no sections")
    assert m.main([]) == 1
    assert "Problem" in capsys.readouterr().out
    monkeypatch.delenv("PR_BODY")
    assert m.main([]) == 1


def test_the_template_holds_every_section_and_passes_only_once_filled():
    m = _mod()
    text = TEMPLATE.read_text(encoding="utf-8")
    for s in m.SECTIONS:
        assert re.search(rf"^## {s}$", text, re.M), s
    assert m.problems(text), "an unfilled template must fail"


def test_the_workflow_runs_on_edits_and_never_with_the_base_repository_s_rights():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert re.search(r"types:\s*\[[^\]]*\bedited\b", text)
    for t in ("opened", "synchronize", "reopened"):
        assert re.search(rf"types:\s*\[[^\]]*\b{t}\b", text), t
    assert "pull_request_target" not in text
    assert re.search(r"^permissions:\s*\n\s+contents: read\s*$", text, re.M)
    assert "timeout-minutes:" in text


def test_the_workflow_passes_the_text_only_through_an_environment_variable():
    """GitHub's security hardening guide: untrusted input goes into an environment variable, never
    into the script itself [read 3 Dec 2026]."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "PR_BODY: ${{ github.event.pull_request.body }}" in text
    runs = re.findall(r"^\s*run: (.+)$", text, re.M)
    assert runs and all("${{" not in r for r in runs)


def test_the_workflow_gives_the_git_check_full_history_and_the_pull_request_shas():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "fetch-depth: 0" in text
    assert "BASE_SHA: ${{ github.event.pull_request.base.sha }}" in text
    assert "HEAD_SHA: ${{ github.event.pull_request.head.sha }}" in text
    assert re.search(r"run: python scripts/check_pr_body\.py --git\s*$", text, re.M)


def test_no_run_is_cancelled_so_no_check_turns_red_falsely():
    """D94: a cancelled run stays on the pull request and its summary counts it as not passing, so a
    push followed by a text edit showed "Checks failed" on PR #163 with every check green. No
    concurrency group, so every run finishes as a plain pass or fail."""
    import yaml
    flow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert "concurrency" not in flow                         # PR #165 review: read the YAML, not its text
    assert all("concurrency" not in job for job in flow["jobs"].values())


def test_the_template_lets_an_approval_record_cite_the_owner_s_words():
    assert "the owner's words in chat" in TEMPLATE.read_text(encoding="utf-8")


def test_the_workflow_pins_its_actions_and_keeps_no_token():
    text = WORKFLOW.read_text(encoding="utf-8")
    uses = re.findall(r"uses: (\S+)", text)
    assert uses and all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u) for u in uses)
    assert "persist-credentials: false" in text


def test_agents_md_states_what_a_pull_request_must_be():
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "## What a pull request must be" in text
    section = text.split("## What a pull request must be")[1].split("\n## ")[0]
    for needle in ("one engineered change", "evidence", "pr-text", "check_pr_body.py",
                   "pull_request_template.md",
                   # PR #159 review findings 3, 7, 9 and 12, and the owner's note on documentation fixes
                   "unseal", "freeze", "before it is marked ready", "rule 6", "names that change",
                   "documentation fix", "every file that states",
                   # PR #165 review finding 1: gh pr checks hides older runs
                   "statusCheckRollup", "gh pr checks",
                   # the audit loop, 4 Dec 2026
                   "Audits", "last two", "--ready",
                   # the owner, 8 Dec 2026: no round limit (specs/013)
                   "however many rounds"):
        assert needle in section, needle
    assert "After 5 audits" not in section                              # the old exit is gone (PR #233, third review)
    template = TEMPLATE.read_text(encoding="utf-8")
    assert "however many rounds" in template and "After 5 audits" not in template
    money = next(x for x in text.splitlines() if x.startswith("6. **Money.**"))
    assert "only after" in money and "is merged" in money              # the owner, 4 Dec 2026: a paid test waits for its audited design
