"""The free pages stop after a set amount of data, so nobody can run up the bill by downloading them again and again
(security review 3, finding 1, never acted on until 5 Dec 2026). The server counts from each start."""
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from procrisk import api  # noqa: E402
from test_api import BUDGET, fake_connect, open_access  # noqa: E402


def client():
    deps = api.Deps(connect=fake_connect, embed=None, call_model=None, aliases={}, **BUDGET)
    return TestClient(api.create_app(deps, access=open_access()))


def test_the_free_pages_stop_after_the_limit_and_say_why(monkeypatch):
    c = client()
    size = len(c.get("/profiles.json").content)
    monkeypatch.setattr(api, "OPEN_BYTES_PER_START", size + 1)
    assert c.get("/profiles.json").status_code == 200                             # it was not yet over the limit
    for path in ("/profiles.json", "/", "/companies", "/question"):
        r = c.get(path)
        assert r.status_code == 429 and "next start" in r.json()["detail"], path
    assert c.get("/health").status_code != 429 and c.get("/version").status_code == 200      # the server's own checks go on


def test_a_question_is_not_counted_and_the_limit_is_far_above_normal_use(monkeypatch):
    size = (ROOT / "src" / "procrisk" / "static" / "profiles.json").stat().st_size
    assert 5_000 < api.OPEN_BYTES_PER_START / size < 20_000                       # thousands of visits, and about 5 GB
    monkeypatch.setattr(api, "OPEN_BYTES_PER_START", 0)
    assert client().post("/ask", json={"question": ""}).status_code != 429
