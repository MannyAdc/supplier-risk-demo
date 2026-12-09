import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk import config  # noqa: E402
from procrisk.sec_client import SecClient  # noqa: E402


def test_require_missing_names_setting_not_value(monkeypatch):
    monkeypatch.delenv("SEC_USER_AGENT", raising=False)
    with pytest.raises(RuntimeError) as err:
        config.sec_user_agent()
    assert "SEC_USER_AGENT" in str(err.value)


def test_require_rejects_placeholder_without_echoing_it(monkeypatch):
    monkeypatch.setenv("SEC_USER_AGENT", "proc x your-email@example.com")
    with pytest.raises(RuntimeError) as err:
        config.sec_user_agent()
    assert "your-email@example.com" not in str(err.value)


def test_require_returns_real_value(monkeypatch):
    monkeypatch.setenv("SEC_USER_AGENT", "demo someone contact@real.test")
    assert config.sec_user_agent() == "demo someone contact@real.test"


class FakeResponse:
    def __init__(self, status=200, payload=None):
        self.status_code = status
        self._payload = payload or {}

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, responses):
        self.headers = {}
        self.responses = list(responses)
        self.urls = []

    def get(self, url, timeout):
        self.urls.append(url)
        return self.responses.pop(0)


def test_client_sends_declared_headers():
    session = FakeSession([])
    SecClient("demo name contact@real.test", session=session)
    assert session.headers["User-Agent"] == "demo name contact@real.test"
    assert session.headers["Accept-Encoding"] == "gzip, deflate"


def test_client_spaces_requests_under_the_sec_limit():
    now = [0.0]
    slept = []

    def clock():
        return now[0]

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds

    session = FakeSession([FakeResponse() for _ in range(11)])
    client = SecClient("a b c@d.test", session=session, clock=clock, sleep=sleep)
    start = now[0]
    for _ in range(11):
        client.get("https://example.test/x")
    elapsed = now[0] - start
    # 11 requests need at least 10 gaps of 0.2 s: far below 10 requests per second.
    assert elapsed >= 2.0 - 1e-9
    assert client.request_count == 11


def test_client_error_message_has_no_headers():
    session = FakeSession([FakeResponse(status=403)])
    client = SecClient("secret-agent contact@real.test", session=session)
    with pytest.raises(RuntimeError) as err:
        client.get("https://example.test/x")
    assert "403" in str(err.value)
    assert "contact@real.test" not in str(err.value)
