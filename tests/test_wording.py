"""Words the owner keeps out of the repository.

Owner's instruction, 29 Nov 2026: no part of the documentation says why the owner switches
the demo on. The one word is built from two parts here, so this file does not trip its own
check.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORD = "inter" + "view"


def tracked_files():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True)
    return [name for name in out.stdout.decode("utf-8").split("\0") if name]


def is_binary(path):
    # PR #86 review, finding 3: every tracked file is read except binaries, found by a NUL
    # byte in the first 8 KB, not by a list of suffixes.
    with path.open("rb") as f:
        return b"\0" in f.read(8192)


def test_no_tracked_file_or_file_name_mentions_the_word():
    scanned, found = [], []
    for name in tracked_files():
        if WORD in name.lower():
            found.append(name)
        path = ROOT / name
        if not path.is_file() or is_binary(path):
            continue
        scanned.append(name)
        if WORD in path.read_text(encoding="utf-8", errors="replace").lower():
            found.append(name)
    assert not found, found
    # A broken filter must not pass by scanning nothing.
    for must in ("README.md", "AGENTS.md", ".githooks/pre-commit", ".gitignore"):
        assert must in scanned, must
    assert any(n.endswith(".jsonl") for n in scanned) and any(n.endswith(".ps1") for n in scanned)


def test_the_rule_is_in_agents_md():
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "Never write why the owner switches the demo on" in agents
    # PR #86 review, finding 5: the append-only rule names its exceptions (the second is for publishing, 9 Dec 2026).
    assert "Never edit an old entry (two owner-approved exceptions, 29 Nov and 9 Dec 2026" in agents


def test_the_reworded_old_rows_are_noted():
    # Owner's yes, 29 Nov 2026 ("Yes, reword them"): BUILD_LOG.md rows are append-only, so the
    # change to an old row is noted in a new line.
    build_log = (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8")
    assert "At the owner's request on 29 Nov 2026 (\"Yes, reword them\")" in build_log
    assert "to explain it when asked | Not needed |" in build_log   # finding 5


def test_reworded_quotes_and_roles_are_marked():
    # Findings 4 and 7: a quoted owner description that was reworded says so, and the M4 spec
    # names only "a visitor".
    for spec in ("specs/002-aws-deploy/spec.md", "specs/003-company-risk-profiles/spec.md"):
        text = (ROOT / spec).read_text(encoding="utf-8")
        line = next(l for l in text.splitlines() if l.startswith("**Input**: User description:"))
        assert "(reworded 29 Nov 2026, owner's instruction)" in line, spec
    m4 = (ROOT / "specs/003-company-risk-profiles/spec.md").read_text(encoding="utf-8")
    assert "visitor or reviewer" not in m4


def test_the_template_description_reads_once():
    # Finding 1: it is the stack's Description field, so it should read well on its own.
    template = (ROOT / "deploy" / "template.yaml").read_text(encoding="utf-8")
    assert "One t4g.small instance, switched on by the owner when needed and stopped after 4 hours." in " ".join(template.split())
