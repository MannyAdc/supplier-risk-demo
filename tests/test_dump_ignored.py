"""The database dump stays out of git and out of the image build (M3 task T015, FR-015).

The dump is made on the laptop at data/dump/filings.dump. The owner keeps a copy on their own
storage and uploads it to the private bucket (deploy/OWNER_STEPS.md). It must never be committed,
and never sent to Docker as build context, wherever it is saved.
"""
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCKERIGNORE = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()


@pytest.mark.parametrize("path", ["data/dump/filings.dump", "filings.dump", "deploy/filings.dump",
                                  "data/dump/filings.dump.gz", "filings.dump.bak"])
def test_git_ignores_the_dump_wherever_it_is_saved(path):
    # A renamed or compressed copy is still the dump (PR #66 review).
    assert subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0, path


def test_the_build_context_leaves_out_the_dump_anywhere():
    # In .dockerignore, "*" stays inside one folder level, and "**" "matches any number of
    # directories (including zero)" [read: Docker docs, "Build context", 27 Nov 2026]. So only
    # the "**/" form covers every folder (PR #66 review).
    assert "**/*.dump" in DOCKERIGNORE
    assert "**/*.dump.*" in DOCKERIGNORE
