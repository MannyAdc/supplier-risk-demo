"""What the API image may contain (security review 1, finding 2).

config/names_denylist.txt is git-ignored and holds names for the secret scan. It must never be
copied into an image (AGENTS.md rule 2). The Dockerfile copies an allow-list of config files,
and .dockerignore keeps every other file in config/ out of the build context.

Each check also runs against the old Dockerfile line, to prove it can fail (PR #51 review).
"""
import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCKERFILE = (ROOT / "Dockerfile").read_text(encoding="utf-8")
DOCKERIGNORE = [line.strip() for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()]
APP_CONFIG_FILES = {"companies.json", "prices.json"}   # the files the API reads (git grep in src/)
NAMES_LIST = "config/names_denylist.txt"
OLD_LINE = "FROM python:3.13-slim\nCOPY config/ config/\n"


def copy_sources(dockerfile: str) -> list[str]:
    """Every source of every COPY or ADD (any case, line continuations, JSON form), without "./"."""
    text = re.sub(r"\\\r?\n", " ", dockerfile)
    sources = []
    for line in text.splitlines():
        m = re.match(r"(?i)\s*(COPY|ADD)\s+(.+)$", line)
        if not m:
            continue
        rest = m.group(2).strip()
        parts = [p for p in rest.split() if not p.startswith("--")]
        if parts and parts[0].startswith("["):
            parts = json.loads(rest[rest.index("["):])
        for source in parts[:-1]:   # the last part is the destination
            sources.append(source[2:] if source.startswith("./") else source)
    return sources


def copies(path: str, sources: list[str]) -> bool:
    """True when a COPY source would bring this path into the image."""
    return any(s in (".", "", "*") or s == path or path.startswith(s.rstrip("/") + "/") for s in sources)


def test_the_parser_reads_the_awkward_forms():
    text = ('copy ./config/a.json \\\n    config/b.json /app/config/\n'
            'ADD ["config/c.json", "/app/"]\nCOPY --chown=app config/d.json /x/\n')
    assert copy_sources(text) == ["config/a.json", "config/b.json", "config/c.json", "config/d.json"]


@pytest.mark.parametrize("dockerfile,expected", [(OLD_LINE, True), (DOCKERFILE, False)])
def test_the_names_list_is_not_copied(dockerfile, expected):
    assert copies(NAMES_LIST, copy_sources(dockerfile)) is expected


def test_only_the_config_files_the_api_reads_are_copied():
    copied = {s for s in copy_sources(DOCKERFILE) if s == "config" or s.startswith("config/")}
    assert {Path(s).name for s in copied} == APP_CONFIG_FILES


@pytest.mark.parametrize("dockerfile,expected", [(OLD_LINE, True), (DOCKERFILE, False)])
def test_no_git_ignored_config_file_is_copied(dockerfile, expected):
    # The names list is always checked, so this works on CI too, where the file does not exist.
    names = {f"config/{p.name}" for p in (ROOT / "config").iterdir() if p.is_file()} | {NAMES_LIST}
    ignored = subprocess.run(["git", "check-ignore", *sorted(names)], cwd=ROOT,
                             capture_output=True, text=True).stdout.split()
    assert NAMES_LIST in ignored
    assert any(copies(path, copy_sources(dockerfile)) for path in ignored) is expected


def test_dockerignore_keeps_only_the_api_config_files():
    # An allow-list: everything in config/ is left out of the build context except the two files.
    assert "config/*" in DOCKERIGNORE
    allowed = {line[1:] for line in DOCKERIGNORE if line.startswith("!")}
    assert allowed == {f"config/{name}" for name in APP_CONFIG_FILES}
    assert DOCKERIGNORE.index("config/*") < min(DOCKERIGNORE.index(f"!{a}") for a in allowed)


def test_the_api_reads_no_other_config_file():
    # Both the "config" / "x" form and a literal "config/x" path. questions.py is evaluation code,
    # and importing the API does not load it (checked in the PR #51 description).
    found = set()
    for path in (ROOT / "src" / "procrisk").rglob("*.py"):
        if path.name == "questions.py":
            continue
        code = "\n".join(line.split("#", 1)[0] for line in path.read_text(encoding="utf-8").splitlines())
        found |= set(re.findall(r'"config"\s*/\s*"([\w.-]+)"', code))
        found |= set(re.findall(r'["\']config/([\w.-]+)["\']', code))
    assert found <= APP_CONFIG_FILES, found


def test_the_api_does_not_import_questions():
    out = subprocess.run([str(ROOT / ".venv" / "Scripts" / "python.exe") if (ROOT / ".venv").exists() else "python",
                          "-c", "import sys; sys.path.insert(0, 'src'); import procrisk.api; "
                                "print('procrisk.questions' in sys.modules)"],
                         cwd=ROOT, capture_output=True, text=True)
    assert out.stdout.strip() == "False", out.stderr[-500:]
