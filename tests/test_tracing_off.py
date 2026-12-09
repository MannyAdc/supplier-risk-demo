"""LangSmith tracing is off unless the owner turns it on on purpose (M2, T003).

LangSmith sends traces only when tracing is enabled with environment variables
(LangSmith docs, "Trace LangGraph agents", read 25 Nov 2026). These tests check
langsmith's real decision, tracing_is_enabled(), not just the variables
(review of PR #7: langsmith reads TRACING_V2 before TRACING, so forcing one
variable can silently override another).
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

ls_utils = pytest.importorskip("langsmith.utils")

from procrisk import config  # noqa: E402

VARS = ("LANGSMITH_TRACING", "LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING", "LANGCHAIN_TRACING_V2")


@pytest.fixture
def clean_env(monkeypatch):
    for name in VARS:
        monkeypatch.setenv(name, "")      # recorded by monkeypatch, so restored after the test
        monkeypatch.delenv(name)
    ls_utils.get_env_var.cache_clear()
    yield monkeypatch
    ls_utils.get_env_var.cache_clear()


def test_tracing_is_off_after_load_env_with_nothing_set(clean_env):
    config.load_env()
    assert not ls_utils.tracing_is_enabled()


def test_an_owner_who_turns_tracing_on_gets_it(clean_env):
    clean_env.setenv("LANGSMITH_TRACING", "true")
    config.load_env()
    assert ls_utils.tracing_is_enabled()


def test_env_example_turns_no_tracing_on():
    text = (ROOT / ".env.example").read_text(encoding="utf-8").upper()
    assert not any(f"{name}=TRUE" in text.replace(" ", "") for name in VARS)
