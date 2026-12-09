"""Settings shared by every test."""
import os

import psycopg
import pytest

MISSING = {}      # (host, port) of a database that did not answer, and its error


@pytest.fixture(autouse=True)
def _no_git_variables(monkeypatch):
    # A test that runs git must reach only its own folder or this checkout, never a repository
    # named by a variable that git set for a hook (BUILD_LOG.md, 28 Nov 2026; PR #82 review).
    for name in [n for n in os.environ if n.startswith("GIT_")]:
        monkeypatch.delenv(name)


def asked_once(real, missing):
    """`real`, but a database that did not answer in time is not asked again. `missing` holds its address and error."""
    def connect(*args, **kwargs):
        where = (kwargs.get("host"), kwargs.get("port"))
        if where in missing:
            raise missing[where]
        try:
            return real(*args, **kwargs)
        except psycopg.errors.ConnectionTimeout as error:
            missing[where] = error
            raise
    return connect


@pytest.fixture(autouse=True)
def _a_missing_database_is_asked_once(monkeypatch):
    monkeypatch.setattr(psycopg, "connect", asked_once(psycopg.connect, MISSING))
