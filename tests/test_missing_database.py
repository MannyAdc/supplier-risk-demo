"""A missing database is asked once per test run. Without that, each of about 110 tests waited 5 seconds before it skipped, so a
commit took about 10 minutes while Docker was closed (5 Dec 2026)."""
import conftest
import psycopg
import pytest


def asked(error):
    """A made-up database that always fails with this error, and how often it was asked."""
    calls = []

    def real(**where):
        calls.append(where["host"])
        raise error

    return conftest.asked_once(real, {}), calls


def test_a_database_that_timed_out_is_not_asked_again_but_another_one_is():
    connect, calls = asked(psycopg.errors.ConnectionTimeout("no answer"))
    for host in ("a", "a", "b", "a"):
        with pytest.raises(psycopg.errors.ConnectionTimeout):
            connect(host=host, port=1)
    assert calls == ["a", "b"]


def test_a_database_that_answered_with_an_error_is_asked_again():
    """Such as "the database system is starting up". A real failure must not make the other tests skip."""
    connect, calls = asked(psycopg.OperationalError("the database system is starting up"))
    for _ in range(2):
        with pytest.raises(psycopg.OperationalError):
            connect(host="a", port=1)
    assert calls == ["a", "a"]
