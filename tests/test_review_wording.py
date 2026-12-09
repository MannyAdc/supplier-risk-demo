"""The documents say what was checked and how, in one way (owner, 4 Dec 2026). One sentence covers outside review."""
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
OLD = ("practitioner", "financial professional", "no accountant", "no person has reviewed", "no person wrote",
       "not a person", "not by a person", "needs human review")
# The decision log and the build log are dated records. The question files are data.
FILES = [f for f in subprocess.run(["git", "ls-files", "README.md", "AGENTS.md", "docs", "specs", "src/procrisk/static"],
                                   cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
         if f.endswith((".md", ".html")) and f != "docs/DECISIONS.md"]


@pytest.mark.parametrize("name", FILES)
def test_no_document_uses_the_old_wording(name):
    words = " ".join((ROOT / name).read_text(encoding="utf-8").lower().split())
    assert [w for w in OLD if w in words] == []


def test_the_readme_disclaimer_has_the_sentence():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    start = readme.index("> [!WARNING]")
    box = readme[start:readme.index("\n\n", start)]
    assert "It has had no outside professional review." in box
