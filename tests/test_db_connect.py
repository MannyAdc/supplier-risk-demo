"""db.connect gives every connection a time limit (M3 task T000).

On 26 Nov 2026 the test run hung for more than 5 minutes while Docker Desktop was off after a
restart: a connection attempt waited with no limit, so the database tests never reached their
skip. With a time limit, the attempt fails and those tests skip.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import db  # noqa: E402


def capture(monkeypatch):
    seen = {}
    monkeypatch.setattr(db.psycopg, "connect", lambda **kw: seen.update(kw) or "conn")
    return seen


def test_connect_sets_a_time_limit_of_5_seconds_by_default(monkeypatch):
    monkeypatch.delenv("DB_CONNECT_TIMEOUT", raising=False)
    seen = capture(monkeypatch)
    db.connect({"host": "localhost", "port": 5433})
    assert seen["connect_timeout"] == 5 and seen["host"] == "localhost"


def test_the_setting_changes_the_time_limit(monkeypatch):
    monkeypatch.setenv("DB_CONNECT_TIMEOUT", "12")
    seen = capture(monkeypatch)
    db.connect({"host": "localhost"})
    assert seen["connect_timeout"] == 12


def test_a_bad_setting_gives_a_clear_error(monkeypatch):
    # PR #40 review: int("abc") gave a ValueError that the database tests turned into a silent
    # skip, and 0 or a negative value quietly meant psycopg's 130-second default.
    import pytest
    capture(monkeypatch)
    for bad in ("abc", "5.5", "0", "-3", "1"):
        monkeypatch.setenv("DB_CONNECT_TIMEOUT", bad)
        with pytest.raises(ValueError, match="DB_CONNECT_TIMEOUT"):
            db.connect({"host": "localhost"})


def test_a_callers_own_time_limit_wins(monkeypatch):
    monkeypatch.setenv("DB_CONNECT_TIMEOUT", "12")
    seen = capture(monkeypatch)
    db.connect({"host": "localhost", "connect_timeout": 2})
    assert seen["connect_timeout"] == 2
