"""The exact search for the owner's real secrets (scripts/find_my_secrets.py). Every value here is invented."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import find_my_secrets as f  # noqa: E402

SECRET, OTHER = "green-apple-417", "never-written-anywhere-55"


def git(repo, *a):
    subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@example.com", "-c", "core.hooksPath=none", *a], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / "notes.md").write_text(f"the code is {SECRET}\n", encoding="utf-8")
    (tmp_path / "old-blue-plum-33.txt").write_text("x\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "first")
    (tmp_path / "notes.md").write_text("nothing here\n", encoding="utf-8")          # deleted again, but still in the history
    (tmp_path / "old-blue-plum-33.txt").rename(tmp_path / "new.txt")
    (tmp_path / "wide.txt").write_bytes("sweet-fig-808".encode("utf-16"))
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "a message with red-pear-902")
    git(tmp_path, "tag", "-a", "v1", "-m", "a tag with sour-kiwi-71")
    return tmp_path


def test_a_secret_is_found_in_every_place(repo):
    found, missed = f.search(repo, {"code": SECRET, "message": "red-pear-902", "name": "blue-plum-33", "wide": "sweet-fig-808", "tag": "sour-kiwi-71", "other": OTHER})
    assert found == {"code": ["notes.md"], "message": ["commit messages"], "name": ["a file name"], "wide": ["wide.txt"], "tag": ["a tag"], "other": []}
    assert missed == []                                                              # no remote, so there are no pull requests


def test_the_report_never_shows_a_secret_also_not_in_a_file_name(repo, capsys):
    (repo / f"log-{SECRET}.txt").write_text(SECRET, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "x")
    assert f.report(*f.search(repo, {"code": SECRET})) == 1
    out = capsys.readouterr().out
    assert "FOUND" in out and SECRET not in out


def test_an_account_number_is_found_with_and_without_hyphens(repo):
    (repo / "a.txt").write_text("9876" + "54321098", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "x")
    assert f.search(repo, {"n": "9876-5432-1098"})[0] == {"n": ["a.txt"]}


def test_an_incomplete_search_stops_or_says_so(repo, tmp_path_factory, monkeypatch, capsys):
    (repo / "later.txt").write_text("x", encoding="utf-8")                            # not committed
    with pytest.raises(f.CannotSearch, match="not committed"):
        f.search(repo, {"code": SECRET})
    with pytest.raises(f.CannotSearch, match="not a git repository"):
        f.search(tmp_path_factory.mktemp("plain"), {"code": SECRET})
    with pytest.raises(f.CannotSearch, match="missing"):
        f.from_settings(repo / "settings-that-do-not-exist")
    assert f.report({"a": []}, ["pull requests"], ["a short one"]) == 1               # something was not searched, so it is no clean result
    assert capsys.readouterr().out.count("NOT SEARCHED") == 2


def test_pull_requests_that_cannot_be_read_are_reported(repo, monkeypatch):
    git(repo, "remote", "add", "origin", "https://example.com/x.git")
    real = subprocess.run
    monkeypatch.setattr(f.subprocess, "run", lambda a, **k: (_ for _ in ()).throw(FileNotFoundError()) if a[0] == "gh" else real(a, **k))
    assert f.search(repo, {"code": SECRET})[1] == ["pull requests"]


def test_the_secrets_of_the_settings_file_and_the_email_inside_one_are_used(tmp_path):
    env = tmp_path / "settings"
    env.write_text(f"POSTGRES_PASSWORD={SECRET}\nAWS_REGION=ap-southeast-2\nSEC_USER_AGENT=demo someone@example.com\nACCESS_CODE=\n", encoding="utf-8")
    got = f.from_settings(env)
    assert SECRET in got.values() and "someone@example.com" in got.values() and "ap-southeast-2" not in got.values()


def test_a_switch_is_no_secret_and_a_line_that_cannot_be_read_stops_the_search(tmp_path):
    env = tmp_path / "settings"
    env.write_text(f"# a note\n\nACCESS_CODE_REQUIRED=true\nACCESS_CODE={SECRET}\n", encoding="utf-8")
    assert f.from_settings(env) == {"ACCESS_CODE": SECRET}
    env.write_text(f'POSTGRES_PASSWORD="{SECRET}\n', encoding="utf-8")                # the closing quote is missing
    with pytest.raises(f.CannotSearch, match="line"):
        f.from_settings(env)


@pytest.mark.parametrize("value", ["demo name <someone@example.com>", "contact:someone@example.com", "demo, someone@example.com,"])
def test_an_email_address_is_searched_without_the_marks_around_it(tmp_path, value):
    env = tmp_path / "settings"
    env.write_text(f'SEC_USER_AGENT="{value}"\n', encoding="utf-8")
    assert "someone@example.com" in f.from_settings(env).values()


def test_a_folder_inside_another_repository_and_a_short_copy_stop_the_search(repo, tmp_path_factory):
    (repo / ".gitignore").write_text("copy/\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "x")
    (repo / "copy").mkdir()
    with pytest.raises(f.CannotSearch, match="top folder"):                             # git would search the outer repository
        f.search(repo / "copy", {"code": SECRET})
    short = tmp_path_factory.mktemp("short") / "clone"
    subprocess.run(["git", "clone", "-q", "--depth", "1", repo.as_uri(), str(short)], check=True, capture_output=True)
    with pytest.raises(f.CannotSearch, match="whole history"):
        f.search(short, {"code": SECRET})


def test_a_secret_that_was_not_pasted_is_reported(monkeypatch, capsys):
    """Made-up secrets in place of the real ones, and no answer to the second question."""
    answers = iter(["", "pasted-code-55", "pasted-password-66"])
    monkeypatch.setattr(f.getpass, "getpass", lambda text: next(answers))
    monkeypatch.setattr(f, "from_settings", lambda p: {"POSTGRES_PASSWORD": SECRET})
    monkeypatch.setattr(f, "from_aws", lambda: {})
    monkeypatch.setattr(f, "search", lambda repo, secrets: ({k: [] for k in secrets}, []))
    monkeypatch.setattr(sys, "argv", ["x", "--ask"])
    assert f.main() == 1 and "NOT SEARCHED: the AWS account number" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["x"])
    assert f.main() == 1 and capsys.readouterr().out.count("NOT SEARCHED") == 3          # not asked at all


def test_a_missing_aws_key_stops_the_search(monkeypatch):
    import boto3
    monkeypatch.setattr(boto3, "Session", lambda **k: type("S", (), {"get_credentials": lambda self: None})())
    with pytest.raises(f.CannotSearch, match="AWS"):
        f.from_aws()
