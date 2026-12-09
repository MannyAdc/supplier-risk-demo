"""The pre-push hook refuses pushes to main and branch deletions, scans the commits a push would send,
and allows clean feature branches (specs/015-pre-push-message-scan).

The hook runs in a throwaway repository with the input git would give it, so nothing is pushed.
Skipped when no `sh` or `git` is available.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / ".githooks" / "pre-push"
SH = shutil.which("sh")
Z = "0" * 40
GMAIL = "@" + "gmail.com"


def _env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env=_env()).stdout.decode().strip()


@pytest.fixture
def repo(tmp_path):
    """A repository with the real script, a names list and a stand-in Python that runs this Python."""
    work = tmp_path / "work"
    work.mkdir()
    _git(work, "init", "-q", "-b", "trunk")
    _git(work, "config", "user.name", "t")
    _git(work, "config", "user.email", "1+t@users.noreply.github.com")
    (work / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "check_secrets.py", work / "scripts" / "check_secrets.py")
    (work / "config").mkdir()
    (work / "config" / "names_denylist.txt").write_text("Alice Example\n", encoding="utf-8")
    stub = work / ".venv" / "bin" / "python"
    stub.parent.mkdir(parents=True)
    stub.write_bytes(f"#!/bin/sh\nexec \"{Path(sys.executable).as_posix()}\" \"$@\"\n".encode("utf-8"))
    stub.chmod(0o755)
    # A configured bare remote whose trunk already holds a bad commit. A hook that does not pass the URL of
    # this push to the check makes the clean push below fail (the second fresh check of specs/015).
    remote = tmp_path / "remote.git"
    _git(tmp_path, "init", "-q", "--bare", str(remote))
    _git(work, "remote", "add", "origin", str(remote))
    _commit(work, "Thanks to Alice Example")
    _git(work, "push", "-q", "origin", "trunk")
    return work


def _commit(work, message):
    _git(work, "-c", "core.hooksPath=/nonexistent", "commit", "-q", "--allow-empty", "-m", message)
    return _git(work, "rev-parse", "HEAD")


def run(work, line):
    """The hook as git runs it: the remote's name, then the URL of this push."""
    return subprocess.run([SH, str(HOOK), "origin", _git(work, "remote", "get-url", "origin")], cwd=work,
                          input=line + "\n", text=True, capture_output=True, env=_env())


@pytest.mark.skipif(SH is None or shutil.which("git") is None, reason="needs sh and git")
def test_hook_refuses_main_deletes_and_bad_commits(repo):
    clean = _commit(repo, "Fix the page")
    assert run(repo, f"refs/heads/feat/x {clean} refs/heads/feat/x {Z}").returncode == 0      # new feature branch
    assert run(repo, f"refs/heads/feat/x {clean} refs/heads/main {Z}").returncode == 1        # feature to main
    assert run(repo, f"HEAD {clean} refs/heads/main {Z}").returncode == 1                     # HEAD to main
    assert run(repo, f"(delete) {Z} refs/heads/feat/x {clean}").returncode == 1               # branch deletion
    assert run(repo, f"feat@{{0 seconds ago}} {clean} refs/heads/main {Z}").returncode == 1  # a source with spaces
    assert run(repo, f"refs/heads/a {clean} refs/heads/a {Z}\nrefs/heads/b {clean} refs/heads/main {Z}").returncode == 1
    # specs/015: a commit whose stored message holds a deny-listed name or a personal address is refused.
    for message in ("Thanks to Alice\nExample here", "Fix\n\nmail someone" + GMAIL):
        bad = _commit(repo, message)
        done = run(repo, f"refs/heads/feat/x {bad} refs/heads/feat/x {Z}")
        assert done.returncode == 1 and bad[:7] in done.stderr and "pre-push: refused" in done.stderr, done.stderr
    spaced = run(repo, f"feat@{{0 seconds ago}} {bad} refs/heads/spaced {Z}")          # a source with spaces
    assert spaced.returncode == 1 and bad[:7] in spaced.stderr, spaced.stderr
    # The check asks the URL of this push ($2), not the remote's name ($1), which a push to a URL does not have.
    url = _git(repo, "remote", "get-url", "origin")
    by_url = subprocess.run([SH, str(HOOK), "not-a-remote", url], cwd=repo,
                            input=f"refs/heads/c {clean} refs/heads/c {Z}\n", text=True, capture_output=True, env=_env())
    assert by_url.returncode == 0, by_url.stderr


def _stub(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("#!/bin/sh\n" + body + "\n").encode("utf-8"))
    path.chmod(0o755)


@pytest.mark.skipif(SH is None or shutil.which("git") is None, reason="needs sh and git")
def test_hook_uses_the_windows_venv_python(repo):
    # PR #244's eleventh review: the hook test built only .venv/bin/python, not the path used on Windows.
    shutil.rmtree(repo / ".venv")
    marker = repo.parent / "used.txt"
    _stub(repo / ".venv" / "Scripts" / "python.exe",
          f"echo used > \"{marker.as_posix()}\"\nexec \"{Path(sys.executable).as_posix()}\" \"$@\"")
    bad = _commit(repo, "Thanks to Alice Example")
    done = run(repo, f"refs/heads/feat/x {bad} refs/heads/feat/x {Z}")
    assert done.returncode == 1 and bad[:7] in done.stderr and marker.exists(), done.stderr


@pytest.mark.skipif(SH is None or shutil.which("git") is None, reason="needs sh and git")
def test_hook_refuses_when_python_does_not_work(repo):
    _stub(repo / ".venv" / "bin" / "python", "exit 1")
    clean = _commit(repo, "Fix the page")
    done = run(repo, f"refs/heads/feat/x {clean} refs/heads/feat/x {Z}")
    assert done.returncode == 1 and "no working Python found" in done.stderr, done.stderr
