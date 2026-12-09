"""The secret and personal-data check run before every commit and in CI."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_secrets.py"
spec = importlib.util.spec_from_file_location("check_secrets", SCRIPT)
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)

FAKE_KEY = "AKIA" + "QWERTYUIOPASDFGH"          # built at run time, so this file holds no key-like string
GMAIL = "@" + "gmail.com"                       # the same for personal-looking addresses


def test_flags_aws_key_ids_and_private_keys():
    assert cs.scan_text("f.py", f"key = '{FAKE_KEY}'")[0][2] == "AWS access key id"
    pem = "-----BEGIN RSA " + "PRIVATE KEY-----"
    assert cs.scan_text("f.pem", pem)[0][2] == "private key"


def test_allow_marker_on_the_same_line():
    assert cs.scan_text("t.py", f"x = '{FAKE_KEY}'  # pragma: allowlist secret") == []


def test_flags_personal_email_but_not_reserved_or_noreply_domains():
    assert cs.scan_text("a.md", "contact someone" + GMAIL)[0][2] == "email address"
    for ok in ("dev@example.com", "a@real.test", "1+x@users.noreply.github.com", "noreply@anthropic.com"):
        assert cs.scan_text("a.md", ok) == [], ok


def test_flags_names_from_the_local_deny_list():
    hits = cs.scan_text("doc.md", "Written by Alice Example", names=["alice example"])
    assert hits and hits[0][2] == "name on the local deny list"
    assert cs.scan_text("doc.md", "nothing here", names=["alice example"]) == []


def test_line_numbers_are_reported():
    assert cs.scan_text("a.md", "ok\nmail me: x" + GMAIL + "\n")[0][1] == 2


# Review of PR 3 (25 Nov 2026)

def test_allow_marker_must_end_the_line():
    assert cs.scan_text("t.py", f"# pragma: allowlist secret {FAKE_KEY}") != []
    assert cs.scan_text("t.py", f"x = '{FAKE_KEY}'  # pragma: allowlist secret   ") == []


def test_git_ssh_remote_is_not_an_email():
    remote = "git" + "@github.com:owner/repo.git"        # built at run time: the old scanner flagged it
    assert cs.scan_text("README.md", "git clone " + remote) == []


def test_decode_reads_utf16_and_skips_binary():
    text = cs.decode(("mail: x" + GMAIL).encode("utf-16"))
    assert cs.scan_text("u.txt", text)[0][2] == "email address"
    assert cs.decode(b"\x89PNG\r\n\x1a\n\x00\x00binary") is None
    assert cs.decode("plain é".encode("utf-8")) == "plain é"


def test_names_file_with_byte_order_mark_keeps_its_first_entry(tmp_path):
    f = tmp_path / "names.txt"
    f.write_bytes("﻿alice example\n# comment\nbob\n".encode("utf-8"))
    assert cs.read_names(f) == ["alice example", "bob"]


def _repo(tmp_path):
    import os
    import subprocess
    # Without git's path variables, git works only in tmp_path (BUILD_LOG.md, 28 Nov 2026).
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    run = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True,
                                    env=env)
    run("init", "-q")
    run("config", "user.email", "t@example.com")
    run("config", "user.name", "t")
    (tmp_path / "src").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "src" / "x.py").write_text("x = 1\n")
    (tmp_path / "tests" / "test_x.py").write_text("def test(): pass\n")
    (tmp_path / "a.md").write_text("notes\n")
    run("add", ".")
    run("commit", "-q", "-m", "init")
    return run


def test_renamed_and_edited_file_is_scanned(tmp_path):
    run = _repo(tmp_path)
    run("mv", "a.md", "b.md")
    (tmp_path / "b.md").write_text("notes\nmail x" + GMAIL + "\n")
    run("add", "b.md")
    files = dict(cs.staged_files(tmp_path))
    assert "b.md" in files and cs.scan_text("b.md", files["b.md"])


def test_only_test_files_staged_counts_deletions_and_moves(tmp_path):
    run = _repo(tmp_path)
    assert cs.only_test_files_staged(tmp_path) is False             # nothing staged: run the tests
    (tmp_path / "tests" / "test_x.py").write_text("def test(): assert False\n")
    run("add", "tests/test_x.py")
    assert cs.only_test_files_staged(tmp_path) is True              # a red commit
    run("rm", "-q", "src/x.py")
    assert cs.only_test_files_staged(tmp_path) is False             # a deletion outside tests/
    run("reset", "-q")
    run("checkout", "--", "src/x.py")                               # git rm also deleted it from disk
    run("mv", "src/x.py", "tests/x.py")
    assert cs.only_test_files_staged(tmp_path) is False             # a move into tests/ still deletes src/x.py


def test_the_temporary_repository_ignores_git_variables_from_a_hook(tmp_path, monkeypatch):
    # 28 Nov 2026 (BUILD_LOG.md): run from a linked worktree's hook, GIT_DIR and GIT_INDEX_FILE
    # pointed at the real repository, and _repo changed its .git/config. The helper must work only
    # in its own folder.
    import os
    import subprocess
    other = tmp_path / "other"
    other.mkdir()
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}   # PR #82 finding 1
    subprocess.run(["git", "init", "-q"], cwd=other, check=True, capture_output=True, env=clean)
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(other / ".git" / "index"))
    work = tmp_path / "work"
    work.mkdir()
    _repo(work)
    assert (work / ".git").is_dir()
    config = (other / ".git" / "config").read_text(encoding="utf-8")
    assert "t@example.com" not in config and "bare = true" not in config


# The bug hunt before publishing (specs/012-commit-identity-guard): a commit's identity and message.

def _identity_repo(tmp_path, author, committer):
    import os
    import subprocess
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True, env=env)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path, check=True, capture_output=True, env=env)
    subprocess.run(["git", "config", "user.email", author], cwd=tmp_path, check=True, capture_output=True, env=env)
    return {**env, "GIT_COMMITTER_EMAIL": committer}


def test_a_personal_author_or_committer_address_is_found(tmp_path, monkeypatch):
    personal = "someone" + GMAIL
    for author, committer, want in ((personal, "t@example.com", ["author email address"]),
                                    ("t@example.com", personal, ["committer email address"]),
                                    ("1+t@users.noreply.github.com", "t@example.com", [])):
        repo = tmp_path / str(len(list(tmp_path.iterdir())))
        repo.mkdir()
        env = _identity_repo(repo, author, committer)
        for k in [k for k in list(__import__("os").environ) if k.startswith("GIT_")]:
            monkeypatch.delenv(k, raising=False)
        monkeypatch.setenv("GIT_COMMITTER_EMAIL", env["GIT_COMMITTER_EMAIL"])
        assert cs.identity_problems(repo) == want, (author, committer)


def test_an_address_in_the_name_field_is_found(tmp_path, monkeypatch):
    # PR #229, fifth review: user.name set to an address passed every check. Names are still not checked
    # against the deny list, but an address in them is.
    import os
    import subprocess
    env = _identity_repo(tmp_path, "1+t@users.noreply.github.com", "1+t@users.noreply.github.com")
    subprocess.run(["git", "config", "user.name", "someone" + GMAIL], cwd=tmp_path, check=True, capture_output=True,
                   env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    for k in [k for k in list(os.environ) if k.startswith("GIT_")]:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", env["GIT_COMMITTER_EMAIL"])
    assert cs.identity_problems(tmp_path) == ["author email address", "committer email address"]
    repo = _commit_repo(tmp_path / "named", "1+t@users.noreply.github.com", "Add a file", monkeypatch)
    subprocess.run(["git", "-c", "user.name=someone" + GMAIL, "-c", "core.hooksPath=/nonexistent", "commit",
                    "--amend", "-q", "--no-edit", "--reset-author"], cwd=repo, check=True, capture_output=True,
                   env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    assert cs.last_commit_problems(repo, []) == ["author email address", "committer email address"]


def test_a_commit_message_is_checked_like_a_file():
    names = ["alice example"]
    assert cs.message_problems("Fix the page\n\nmail x" + GMAIL + "\n", names)
    assert cs.message_problems("Thanks to Alice Example for the idea\n", names)
    ok = "Fix the page\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n"
    assert cs.message_problems(ok, names) == []
    # Every line counts: git keeps "#" lines in a message given with -m or -F (PR #229 review).
    assert cs.message_problems("Fix\n# mail x" + GMAIL + "\n", names)


def test_every_line_is_scanned_also_git_s_own_lines_so_the_check_fails_closed():
    # PR #229, fifth review: the editor-mode exceptions of the third review let text through that git keeps
    # (with -m, -F, a cleanup of whitespace or verbatim, an editor without -v, or a CRLF file). Every line is
    # scanned again. An editor commit refused for git's own lines needs -m or -F (spec, Edge Cases).
    names = ["alice example"]
    assert cs.message_problems("Fix\n# Author: Alice Example <1+a@users.noreply.github.com>\n", names)
    assert cs.message_problems("Fix\n# ------------------------ >8 ------------------------\nmail x" + GMAIL, names)
    assert cs.message_problems("Fix\r\n# Author: Alice Example <1+a@users.noreply.github.com>\r\n", names)


def test_only_git_s_exact_author_line_is_treated_apart():
    # PR #229, fourth review: a bare address after "# Author:" slipped through.
    assert cs.message_problems("Fix\n# Author: me" + GMAIL + "\n", [])
    assert cs.message_problems("Fix\n# Committer: me" + GMAIL + " and <x@example.com>\n", [])


def test_the_last_commit_check_scans_every_line_of_the_stored_message(tmp_path, monkeypatch):
    # PR #229, fourth review: a stored message never holds git's template, because git strips it before the
    # commit, so --last-commit treats no line apart.
    message = ("Fix\n\n# Author: Alice Example <1+a@users.noreply.github.com>\n"
               "# ------------------------ >8 ------------------------\nother" + GMAIL)
    repo = _commit_repo(tmp_path / "r", "1+t@users.noreply.github.com", message, monkeypatch)
    found = cs.last_commit_problems(repo, ["alice example"])
    assert "commit message email address" in found and "commit message name on the local deny list" in found


def test_the_message_and_last_commit_modes_read_the_names_list(tmp_path, capsys, monkeypatch):
    # PR #229, third review: nothing failed when main stopped passing the names list.
    names_file = tmp_path / "names.txt"
    names_file.write_text("Alice Example\n", encoding="utf-8")
    monkeypatch.setattr(cs, "NAMES_FILE", names_file)
    msg = tmp_path / "COMMIT_EDITMSG"
    msg.write_text("Thanks to Alice Example\n", encoding="utf-8")
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--message", str(msg)])
    assert cs.main() == 1
    repo = _commit_repo(tmp_path / "r", "1+t@users.noreply.github.com", "Thanks to Alice Example", monkeypatch)
    monkeypatch.setattr(cs, "ROOT", repo)
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--last-commit"])
    assert cs.main() == 1
    assert "Alice" not in capsys.readouterr().err


def test_the_identity_mode_prints_only_the_kind(tmp_path, capsys, monkeypatch):
    # A real repository with a personal address, so the address reaches main (PR #229, second review).
    address = "someone" + GMAIL
    env = _identity_repo(tmp_path, address, address)
    for k in [k for k in list(__import__("os").environ) if k.startswith("GIT_")]:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", env["GIT_COMMITTER_EMAIL"])
    monkeypatch.setattr(cs, "ROOT", tmp_path)
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--identity"])
    assert cs.main() == 1
    err = capsys.readouterr().err
    assert "author email address" in err and "committer email address" in err and address not in err


def _commit_repo(repo, email, message, monkeypatch):
    import os
    import subprocess
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for k in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(k, raising=False)
    repo.mkdir()
    run = lambda *a: subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True, env=env)
    run("init", "-q")
    run("config", "user.name", "t")
    run("config", "user.email", email)
    if message is not None:
        (repo / "a.txt").write_text("x\n")
        run("add", "a.txt")
        run("-c", "core.hooksPath=/nonexistent", "commit", "-q", "-m", message)
    return repo


def test_the_last_commit_mode_prints_only_the_kind_in_plain_words(tmp_path, capsys, monkeypatch):
    address = "someone" + GMAIL
    repo = _commit_repo(tmp_path / "r", address, "Add a file\n\nmail " + address, monkeypatch)
    assert cs.last_commit_problems(repo, []) == ["author email address", "committer email address",
                                                 "commit message email address"]
    monkeypatch.setattr(cs, "ROOT", repo)
    monkeypatch.setattr(cs, "NAMES_FILE", tmp_path / "no_names.txt")
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--last-commit"])
    assert cs.main() == 1
    err = capsys.readouterr().err
    assert address not in err and "author email address" in err
    assert "a author" not in err   # PR #229, second review: "has a author"


def test_the_last_commit_mode_says_so_when_there_is_no_commit(tmp_path, capsys, monkeypatch):
    repo = _commit_repo(tmp_path / "empty", "1+t@users.noreply.github.com", None, monkeypatch)
    monkeypatch.setattr(cs, "ROOT", repo)
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--last-commit"])
    assert cs.main() == 1
    assert "no commit" in capsys.readouterr().err


def test_the_last_commit_is_checked_for_addresses_and_message(tmp_path, monkeypatch):
    """--last-commit checks a commit already made, for the public copy's folder (docs/BEFORE_PUBLISHING.md)."""
    import os
    import subprocess
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for k in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(k, raising=False)

    def commit(repo, email, message):
        repo.mkdir()
        run = lambda *a: subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True, env=env)
        run("init", "-q")
        run("config", "user.name", "t")
        run("config", "user.email", email)
        (repo / "a.txt").write_text("x\n")
        run("add", "a.txt")
        run("-c", "core.hooksPath=/nonexistent", "commit", "-q", "-m", message)
        return repo

    clean = commit(tmp_path / "clean", "1+t@users.noreply.github.com", "Add a file")
    assert cs.last_commit_problems(clean, []) == []
    bad_author = commit(tmp_path / "author", "someone" + GMAIL, "Add a file")
    assert cs.last_commit_problems(bad_author, []) == ["author email address", "committer email address"]
    bad_message = commit(tmp_path / "message", "1+t@users.noreply.github.com", "Add a file\n\nmail x" + GMAIL)
    assert "commit message email address" in cs.last_commit_problems(bad_message, [])


def test_the_message_mode_prints_only_the_kind(tmp_path, capsys, monkeypatch):
    msg = tmp_path / "COMMIT_EDITMSG"
    address = "someone" + GMAIL
    msg.write_text("Fix\n\nmail " + address + "\n", encoding="utf-8")
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--message", str(msg)])
    assert cs.main() == 1
    err = capsys.readouterr().err
    assert "email address" in err and address not in err


def test_the_hooks_run_both_checks():
    hooks = Path(__file__).resolve().parent.parent / ".githooks"
    assert "check_secrets.py\" --identity" in (hooks / "pre-commit").read_text(encoding="utf-8")
    msg_hook = (hooks / "commit-msg").read_text(encoding="utf-8")
    assert msg_hook.startswith("#!/bin/sh") and "check_secrets.py\" --message \"$1\"" in msg_hook
    # A merge runs commit-msg but not pre-commit, so commit-msg checks the addresses too (PR #229 review).
    assert "check_secrets.py\" --identity" in msg_hook


# The final audit of main, 7 Dec 2026 (specs/012-commit-identity-guard, FR-007 to FR-011).

def _clean_env():
    import os
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _git_in(repo, *args, env=None):
    import subprocess
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env=env or _clean_env())


def test_the_names_list_is_found_from_a_linked_worktree(tmp_path, monkeypatch):
    for k in [k for k in list(__import__("os").environ) if k.startswith("GIT_")]:
        monkeypatch.delenv(k, raising=False)
    main = tmp_path / "main"
    main.mkdir()
    _git_in(main, "init", "-q")
    _git_in(main, "config", "user.name", "t")
    _git_in(main, "config", "user.email", "1+t@users.noreply.github.com")
    (main / "a.txt").write_text("x\n")
    _git_in(main, "add", "a.txt")
    _git_in(main, "-c", "core.hooksPath=/nonexistent", "commit", "-q", "-m", "Add a file")
    names = main / "config" / "names_denylist.txt"
    names.parent.mkdir()
    names.write_text("Alice Example\n", encoding="utf-8")
    side = tmp_path / "side"
    _git_in(main, "worktree", "add", "-q", str(side), "-b", "side")
    assert cs.names_file(main).resolve() == names.resolve()
    assert cs.names_file(side).resolve() == names.resolve()   # the worktree has no list of its own


def test_a_missing_names_list_is_reported(tmp_path, capsys, monkeypatch):
    for k in [k for k in list(__import__("os").environ) if k.startswith("GIT_")]:
        monkeypatch.delenv(k, raising=False)
    repo = tmp_path / "r"
    repo.mkdir()
    _git_in(repo, "init", "-q")
    monkeypatch.setattr(cs, "ROOT", repo)
    monkeypatch.setattr(cs, "NAMES_FILE", repo / "config" / "names_denylist.txt")
    msg = tmp_path / "MSG"
    msg.write_text("Fix the page\n", encoding="utf-8")
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--message", str(msg)])
    assert cs.main() == 0
    assert "no names list found" in capsys.readouterr().err


def test_the_scan_and_last_commit_modes_report_a_missing_names_list(tmp_path, capsys, monkeypatch):
    # PR #232, fourth review: only --message was tested for the notice. --staged shares --all's line.
    repo = _commit_repo(tmp_path / "r", "1+t@users.noreply.github.com", "Add a file", monkeypatch)
    monkeypatch.setattr(cs, "ROOT", repo)
    monkeypatch.setattr(cs, "NAMES_FILE", repo / "config" / "names_denylist.txt")
    for mode in ("--all", "--last-commit"):
        monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", mode])
        assert cs.main() == 0, mode
        assert "no names list found" in capsys.readouterr().err, mode


def test_a_name_split_by_whitespace_is_found():
    names = ["Alice Example"]
    for text in ("Thanks to Alice\nExample for it\n", "Thanks to Alice  Example\n", "Thanks to Alice\tExample\n",
                 "Thanks to Alice\r\nExample\r\n"):
        assert cs.message_problems(text, names), repr(text)
    assert cs.scan_text("f.md", "x\nThanks to Alice\nExample\n", names) == [("f.md", 2, "name on the local deny list")]
    assert cs.scan_text("f.md", "Alice Example\n", names) == [("f.md", 1, "name on the local deny list")]


def test_a_name_match_does_not_bridge_an_exempted_line():
    # PR #232 review: a skipped line made the lines around it adjacent.
    assert cs.scan_text("f.md", "Alice\nfoo  pragma: allowlist secret\nExample\n", ["Alice Example"]) == []


def _message_repo(tmp_path, monkeypatch, name="Alice Example", config=()):
    """A throwaway repository as ROOT, a names list holding `name`, and git config lines such as "core.commentChar=*"."""
    import subprocess
    names_file = tmp_path / "names.txt"
    names_file.write_text(name + "\n", encoding="utf-8")
    monkeypatch.setattr(cs, "NAMES_FILE", names_file)
    repo = tmp_path / "r"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True, env=_clean_env())
    for item in config:
        key, value = item.split("=", 1)
        subprocess.run(["git", "config", key, value], cwd=repo, check=True, capture_output=True, env=_clean_env())
    monkeypatch.setattr(cs, "ROOT", repo)
    return repo


def _message_mode(tmp_path, monkeypatch, data):
    msg = tmp_path / "COMMIT_EDITMSG"
    msg.write_bytes(data)
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--message", str(msg)])
    return cs.main()


def test_a_name_split_by_a_comment_line_that_git_strips_is_found(tmp_path, monkeypatch):
    # Continued review of main, 8 Dec 2026: git removes "#" lines after commit-msg has run, so the stored message held
    # the name split only by a line break. The check now asks git itself, with git stripspace (specs/012, FR-012).
    repo = _message_repo(tmp_path, monkeypatch)
    names = ["Alice Example"]
    for text in ("Thanks to Alice\n# a note that git strips\nExample\n", "Thanks to Alice\n#\n# two notes\nExample\n",
                 "Thanks to Alice\r\n# a note\r\nExample\r\n", "Thanks to Alice\n# note\x0czzz\nExample\n"):
        assert cs.message_problems(text, names, repo) == [("commit message", 1, "name on the local deny list")], text
    assert cs.message_problems("Thanks to Alice\nfor # this\nExample\n", names, repo) == []   # "#" inside a line
    assert cs.message_problems("Fix the page\n# Alice Example\n", names, repo)                 # on its own line


@__import__("pytest").mark.parametrize("kept", ["; Thanks to Alice", "@ Thanks to Alice"])
def test_a_line_git_keeps_stays_next_to_the_name(tmp_path, monkeypatch, kept):
    # PR #235, seventeenth review: with the default "#", git keeps a ";" or "@" line and strips only the "#" line.
    repo = _message_repo(tmp_path, monkeypatch)
    assert cs.message_problems(kept + "\n# a comment line\nExample for the idea\n", ["Alice Example"], repo)


@__import__("pytest").mark.parametrize("item, line", [
    ("core.commentChar=*", "* a note"), ("core.commentString=*", "* a note"), ("core.commentString=//", "// a note"),
    ("core.commentChar= ", " a note"), ("core.commentString= ;", " ; a note"),
])
def test_a_comment_string_set_in_git_config_is_used(tmp_path, monkeypatch, item, line):
    _message_repo(tmp_path, monkeypatch, config=[item])
    assert _message_mode(tmp_path, monkeypatch, ("Thanks to Alice\n" + line + "\nExample\n").encode()) == 1


@__import__("pytest").mark.parametrize("key", ["core.commentChar", "core.commentString"])
@__import__("pytest").mark.parametrize("value", ["auto", "Auto", "AUTO"])
@__import__("pytest").mark.parametrize("char", list("#;@!$%^&|:"))
def test_every_character_auto_may_pick_is_tried(tmp_path, monkeypatch, key, value, char):
    # git stripspace keeps the comment string set before "auto" ("#" when none is), while git commit picks a character
    # no line starts with, so the check asks git once for each character "auto" may pick. Git reads "auto" without case,
    # in either key (PR #235, twentieth review: no test set core.commentString=auto).
    _message_repo(tmp_path, monkeypatch, config=[key + "=" + value])
    assert _message_mode(tmp_path, monkeypatch, ("Thanks to Alice\n" + char + " a note\nExample\n").encode()) == 1


@__import__("pytest").mark.parametrize("config, line", [
    (["core.commentChar=auto", "core.commentString=//"], "// a note"),
    (["core.commentString=//", "core.commentChar=auto"], "; a note"),
])
def test_the_comment_setting_set_last_wins(tmp_path, monkeypatch, config, line):
    # PR #235, twentieth review: git treats the two keys as one setting, and the value set last wins. With "auto" set
    # first and "//" after it, git strips "//" lines, which the check did not try.
    _message_repo(tmp_path, monkeypatch, config=config)
    assert _message_mode(tmp_path, monkeypatch, ("Thanks to Alice\n" + line + "\nExample\n").encode()) == 1


def test_the_auto_readings_run_only_when_a_comment_key_reads_auto(tmp_path, monkeypatch):
    # PR #235, twenty-second review: running the ten "auto" readings for every commit passed every test. Without
    # "auto", git strips only "#" lines and keeps a ";" line, so the name is not joined in the stored message.
    repo = _message_repo(tmp_path, monkeypatch)
    assert cs.message_problems("Thanks to Alice\n; a note\nExample\n", ["Alice Example"], repo) == []


@__import__("pytest").mark.parametrize("config, data", [
    (["core.commentChar=auto"], b"Thanks to Alice\n; a note\nExample\n"),
    (["i18n.commitEncoding=cp037"], b"Fix the page\n"),
])
def test_the_git_config_variable_does_not_hide_the_settings(tmp_path, monkeypatch, config, data):
    # PR #235, twenty-eighth review: GIT_CONFIG changes only the git config command, which then reads only that file,
    # while git commit keeps the repository's settings. So the check missed "auto" and the commit encoding.
    _message_repo(tmp_path, monkeypatch, config=config)
    empty = tmp_path / "empty.cfg"
    empty.write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG", str(empty))
    assert _message_mode(tmp_path, monkeypatch, data) == 1


def test_a_comment_string_that_is_not_valid_utf8_is_compared_as_bytes(tmp_path, monkeypatch):
    # PR #235, third review: git compares comment strings as bytes, and so does git stripspace.
    repo = _message_repo(tmp_path, monkeypatch)
    config = repo / ".git" / "config"
    config.write_bytes(config.read_bytes() + b"[core]\n\tcommentString = \xe2\x80\n")
    assert _message_mode(tmp_path, monkeypatch, b"Thanks to Alice\n\xe2\x80\xa6 a note\nExample\n") == 1


def test_one_name_is_reported_once_when_a_line_holds_a_carriage_return(tmp_path, monkeypatch):
    # PR #235, second review: one name was reported twice.
    repo = _message_repo(tmp_path, monkeypatch)
    assert cs.message_problems("a\rb\nThanks to Alice Example\n# x\n", ["Alice Example"], repo) == [
        ("commit message", 2, "name on the local deny list")]
    # PR #235, twenty-fourth review: the address and key scan counted lines without a test.
    assert cs.message_problems("a\rb\nmail someone" + GMAIL + "\n", [], repo) == [("commit message", 2, "email address")]
    # PR #235, twenty-fifth review: the same for a name that only a cleaned reading finds.
    assert cs.message_problems("a\rb\nThanks to Alice\n# x\nExample\n", ["Alice Example"], repo) == [
        ("commit message", 2, "name on the local deny list")]


def test_each_kind_is_reported_once_across_the_readings(tmp_path, monkeypatch, capsys):
    # PR #235, eleventh and fourteenth reviews: a name found by more than one reading was printed more than once.
    _message_repo(tmp_path, monkeypatch)
    capsys.readouterr()
    assert _message_mode(tmp_path, monkeypatch, b"Thanks to Alice Example\n# a note\nAlice\n# n\nExample\n") == 1
    assert capsys.readouterr().err.count("name on the local deny list") == 1


def test_the_message_mode_reads_every_message_as_git_stores_it(tmp_path, monkeypatch):
    # PR #235, second and third reviews: a NUL byte made the message binary and unread, and FF FE made it UTF-16.
    # Git strips a NUL inside a comment line, and stores each byte that is not valid UTF-8 as its Latin-1 character.
    _message_repo(tmp_path, monkeypatch)
    for data in (b"Thanks to Alice\n#\0\nExample\n", b"Thanks to Alice Example\n#\0\n", b"\xff\xfeThanks to Alice Example\n"):
        assert _message_mode(tmp_path, monkeypatch, data) == 1, repr(data)


def test_the_message_mode_reads_bytes_that_are_not_utf8_as_git_stores_them(tmp_path, monkeypatch):
    # PR #235, third review: git stores a byte that is not valid UTF-8 as its Latin-1 character.
    _message_repo(tmp_path, monkeypatch, name="José Example")
    assert _message_mode(tmp_path, monkeypatch, b"Thanks to Jos\xe9 Example\n") == 1


def test_noncharacters_are_read_as_git_stores_them():
    # PR #235, fourth review: git also rewrites U+FDD0 to U+FDEF and U+xxFFFE and U+xxFFFF byte by byte.
    for code in (0xFDD0, 0xFDEF, 0xFFFE, 0xFFFF, 0x1FFFE, 0x1FFFF, 0x10FFFF):
        ch = chr(code)
        assert cs.decode_message(ch.encode("utf-8")) == ch.encode("utf-8").decode("latin-1"), hex(code)
    assert cs.decode_message("﷏ ﷰ � José".encode("utf-8")) == "﷏ ﷰ � José"


@__import__("pytest").mark.parametrize("encoding", ["Shift_JIS", "ISO-2022-JP", "hz-gb-2312", "UTF-16", "cp037",
                                                    "ISO-8859-1", "x-made-up", "idna", "UTF_8", "U-T-F-8", "",
                                                    " utf-8", "utf-8 "])
def test_a_commit_encoding_that_is_not_utf8_is_refused(tmp_path, monkeypatch, capsys, encoding):
    # PR #235, rebuilt after the nineteenth review: the check reads only UTF-8 messages, so a commit whose
    # i18n.commitEncoding is anything else is refused with a plain message, whatever the message says. Git counts only
    # "utf-8" and "utf8", without case, as UTF-8. For any other value, an empty one included, it writes an encoding
    # header and keeps the raw bytes (PR #235, twentieth review), also for " utf-8" with a space (twenty-first review).
    _message_repo(tmp_path, monkeypatch, config=["i18n.commitEncoding=" + encoding])
    capsys.readouterr()
    assert _message_mode(tmp_path, monkeypatch, b"Fix the page\n") == 1
    err = capsys.readouterr().err
    assert "i18n.commitEncoding" in err and "UTF-8" in err and "Traceback" not in err


@__import__("pytest").mark.parametrize("config", [[], ["i18n.commitEncoding=UTF-8"], ["i18n.commitEncoding=utf8"],
                                                  ["i18n.commitEncoding=Utf-8"], ["i18n.commitEncoding=UTF8"]])
def test_a_utf8_commit_passes_when_it_is_clean(tmp_path, monkeypatch, config):
    _message_repo(tmp_path, monkeypatch, config=config)
    assert _message_mode(tmp_path, monkeypatch, b"Fix the page\n\n# a comment\n") == 0


@__import__("pytest").mark.parametrize("error", [__import__("subprocess").CalledProcessError(3, "git"), OSError("no git")])
def test_a_commit_encoding_that_cannot_be_read_is_refused(tmp_path, monkeypatch, capsys, error):
    # PR #235, twentieth review fix: only "not set" (git config --get exit code 1) passes. A config git cannot read
    # fails closed.
    _message_repo(tmp_path, monkeypatch)
    real = cs._git

    def broken(root, *args):
        if "i18n.commitEncoding" in args:
            raise error
        return real(root, *args)
    monkeypatch.setattr(cs, "_git", broken)
    capsys.readouterr()
    assert _message_mode(tmp_path, monkeypatch, b"Fix the page\n") == 1
    assert "i18n.commitEncoding" in capsys.readouterr().err


@__import__("pytest").mark.parametrize("broken", ["folder", "latin-1"])
def test_a_names_list_that_cannot_be_read_is_refused_with_its_own_plain_line(tmp_path, monkeypatch, capsys, broken):
    # PR #235, twenty-fifth review: an unreadable names list was reported as a git stripspace failure. Twenty-sixth
    # review: a list that is not UTF-8 still gave a traceback.
    _message_repo(tmp_path, monkeypatch)
    if broken == "folder":
        cs.NAMES_FILE.unlink()
        cs.NAMES_FILE.mkdir()
    else:
        cs.NAMES_FILE.write_bytes(b"Jos\xe9 Example\n")
    capsys.readouterr()
    assert _message_mode(tmp_path, monkeypatch, b"Fix the page\n") == 1
    err = capsys.readouterr().err
    assert "names list could not be read" in err and "git stripspace" not in err and "Traceback" not in err


@__import__("pytest").mark.parametrize("error", [OSError("git stripspace is not there"),
                                                 __import__("subprocess").CalledProcessError(128, "git")])
def test_a_message_git_cannot_clean_is_refused_with_a_plain_line(tmp_path, monkeypatch, capsys, error):
    # If git stripspace cannot run or fails, the check cannot know what git stores, so it refuses (FR-011, FR-012).
    # PR #235, twenty-third review: the failing case was not tested.
    import subprocess
    _message_repo(tmp_path, monkeypatch)
    real = subprocess.run

    def broken(args, *a, **k):
        if "stripspace" in args:
            raise error
        return real(args, *a, **k)
    monkeypatch.setattr(cs.subprocess, "run", broken)
    capsys.readouterr()
    assert _message_mode(tmp_path, monkeypatch, b"Fix the page\n") == 1
    err = capsys.readouterr().err
    assert "git stripspace" in err and "Traceback" not in err


def test_the_message_mode_in_a_linked_worktree_uses_the_main_checkout_s_list(tmp_path, capsys, monkeypatch):
    # PR #232 review: the worktree test called only names_file, not the mode that uses it.
    for k in [k for k in list(__import__("os").environ) if k.startswith("GIT_")]:
        monkeypatch.delenv(k, raising=False)
    main = tmp_path / "main"
    main.mkdir()
    _git_in(main, "init", "-q")
    _git_in(main, "config", "user.name", "t")
    _git_in(main, "config", "user.email", "1+t@users.noreply.github.com")
    (main / "a.txt").write_text("x\n")
    _git_in(main, "add", "a.txt")
    _git_in(main, "-c", "core.hooksPath=/nonexistent", "commit", "-q", "-m", "Add a file")
    (main / "config").mkdir()
    (main / "config" / "names_denylist.txt").write_text("Alice Example\n", encoding="utf-8")
    side = tmp_path / "side"
    _git_in(main, "worktree", "add", "-q", str(side), "-b", "side")
    monkeypatch.setattr(cs, "ROOT", side)
    monkeypatch.setattr(cs, "NAMES_FILE", side / "config" / "names_denylist.txt")
    msg = tmp_path / "MSG"
    msg.write_text("Thanks to Alice Example\n", encoding="utf-8")
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--message", str(msg)])
    assert cs.main() == 1
    assert "no names list found" not in capsys.readouterr().err


def test_the_scan_and_last_commit_modes_in_a_linked_worktree_use_the_main_checkout_s_list(tmp_path, capsys,
                                                                                          monkeypatch):
    # PR #232, second review: only --message was tested from a linked worktree. --staged and --all share
    # one line (names = _names()), so --all covers both.
    for k in [k for k in list(__import__("os").environ) if k.startswith("GIT_")]:
        monkeypatch.delenv(k, raising=False)
    main = tmp_path / "main"
    main.mkdir()
    _git_in(main, "init", "-q")
    _git_in(main, "config", "user.name", "t")
    _git_in(main, "config", "user.email", "1+t@users.noreply.github.com")
    (main / "a.txt").write_text("x\n")
    _git_in(main, "add", "a.txt")
    _git_in(main, "-c", "core.hooksPath=/nonexistent", "commit", "-q", "-m", "Add a file")
    (main / "config").mkdir()
    (main / "config" / "names_denylist.txt").write_text("Alice Example\n", encoding="utf-8")
    side = tmp_path / "side"
    _git_in(main, "worktree", "add", "-q", str(side), "-b", "side")
    (side / "note.md").write_text("Thanks to Alice\nExample\n", encoding="utf-8")
    _git_in(side, "add", "note.md")
    _git_in(side, "-c", "core.hooksPath=/nonexistent", "commit", "-q", "-m", "Thanks to Alice Example")
    monkeypatch.setattr(cs, "ROOT", side)
    monkeypatch.setattr(cs, "NAMES_FILE", side / "config" / "names_denylist.txt")
    for mode in ("--all", "--last-commit"):
        monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", mode])
        assert cs.main() == 1, mode
        assert "no names list found" not in capsys.readouterr().err


def test_the_last_commit_check_gives_a_message_no_exemption(tmp_path, monkeypatch):
    # PR #232, second review: FR-009 for --last-commit.
    repo = _commit_repo(tmp_path / "r", "1+t@users.noreply.github.com",
                        "Fix\n\nmail someone" + GMAIL + "  pragma: allowlist secret", monkeypatch)
    assert "commit message email address" in cs.last_commit_problems(repo, [])


def test_the_test_dummy_exemption_does_not_apply_to_a_message():
    line = "mail someone" + GMAIL + "  pragma: allowlist secret\n"
    assert cs.message_problems(line, [])
    assert cs.scan_text("t.py", line) == []   # files keep the exemption
    # PR #235, twentieth review: a "#" line is read only as written (git -F keeps it), so it needs its own case.
    assert cs.message_problems("Fix\n\n# " + line, [])


def test_a_missing_message_file_and_an_unreadable_identity_give_a_plain_line(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--message", str(tmp_path / "missing")])
    assert cs.main() == 1
    err = capsys.readouterr().err
    assert "Traceback" not in err and "message file" in err

    def fail(*a, **k):
        raise cs.subprocess.CalledProcessError(128, ["git", "var"])
    monkeypatch.setattr(cs, "_git", fail)
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--identity"])
    assert cs.main() == 1
    assert "could not be read" in capsys.readouterr().err


def _hook_repo(tmp_path, author, committer):
    """A throwaway repository with the real hooks and script, a stand-in Python that runs this Python,
    and a names list of its own."""
    import shutil
    import sys
    root = Path(__file__).resolve().parent.parent
    repo = tmp_path / "hooked"
    repo.mkdir()
    _git_in(repo, "init", "-q")
    _git_in(repo, "config", "user.name", "t")
    _git_in(repo, "config", "user.email", author)
    (repo / "scripts").mkdir()
    shutil.copy(root / "scripts" / "check_secrets.py", repo / "scripts" / "check_secrets.py")
    (repo / ".githooks").mkdir()
    for hook in ("commit-msg", "pre-commit"):
        shutil.copy(root / ".githooks" / hook, repo / ".githooks" / hook)
    (repo / "config").mkdir()
    (repo / "config" / "names_denylist.txt").write_text("Alice Example\n", encoding="utf-8")
    stub = repo / ".venv" / "bin" / "python"
    stub.parent.mkdir(parents=True)
    py = Path(sys.executable).as_posix()
    # Only the identity check and the scans run for real. The test run and the red-commit question answer
    # as on a normal commit, so the pre-commit test needs no test suite.
    stub.write_bytes(("#!/bin/sh\ncase \"$*\" in\n  *--only-tests-staged*) exit 1 ;;\n  *\"-m pytest\"*) exit 0 ;;\n"
                      f"esac\nexec \"{py}\" \"$@\"\n").encode("utf-8"))
    stub.chmod(0o755)
    env = dict(_clean_env(), GIT_COMMITTER_EMAIL=committer)
    return repo, env


import shutil as _shutil  # noqa: E402

import pytest as _pytest  # noqa: E402


@_pytest.mark.skipif(_shutil.which("sh") is None or _shutil.which("git") is None, reason="needs sh and git")
def test_the_real_commit_msg_hook_refuses(tmp_path):
    import subprocess
    ok = "1+t@users.noreply.github.com"
    repo, env = _hook_repo(tmp_path, ok, ok)
    hook = repo / ".githooks" / "commit-msg"
    msg = repo / "MSG"

    def run(text, env=env):
        msg.write_text(text, encoding="utf-8")
        return subprocess.run(["sh", str(hook), str(msg)], cwd=repo, env=env, capture_output=True, text=True)
    assert run("Fix the page\n").returncode == 0
    assert run("Fix\n\nmail someone" + GMAIL + "\n").returncode == 1
    assert run("Thanks to Alice\nExample\n").returncode == 1
    assert run("Thanks to Alice\n# a note that git strips\nExample\n").returncode == 1
    assert run("Fix the page\n", env=dict(env, GIT_COMMITTER_EMAIL="someone" + GMAIL)).returncode == 1
    # PR #235, twenty-seventh review: with Git for Windows, sh rewrote an environment value that starts with "/"
    # before Python saw it, so the check read another comment string than git, and a name split by a "/" line got
    # through. The same rewrite changed a GIT_CONFIG_GLOBAL path.
    split = "Thanks to Alice\n/ a note\nExample\n"
    by_env = dict(env, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.commentChar", GIT_CONFIG_VALUE_0="/")
    assert run(split, env=by_env).returncode == 1
    if __import__("sys").platform == "win32":
        cfg = tmp_path / "global.cfg"
        cfg.write_text("[core]\n\tcommentChar = /\n", encoding="utf-8")
        rooted = "/" + cfg.as_posix().split(":", 1)[1].lstrip("/")   # a path from the drive root, as Windows reads it
        assert run(split, env=dict(env, GIT_CONFIG_GLOBAL=rooted)).returncode == 1
        # PR #235, thirtieth review: MSYS always rewrites HOME, so a HOME from the drive root reached the check as
        # another folder, without the global config git reads there. Such a HOME is refused.
        home = tmp_path / "home"
        home.mkdir()
        (home / ".gitconfig").write_text("[core]\n\tcommentChar = \";\"\n", encoding="utf-8")   # quoted: ";" starts a comment
        rooted_home = "/" + home.as_posix().split(":", 1)[1].lstrip("/")
        assert run("Thanks to Alice\n; a note\nExample\n", env=dict(env, HOME=rooted_home)).returncode == 1
        # PR #235, thirty-first review: a HOME that is already a Windows path, here under the temp folder that sh
        # shows as /tmp, reaches the check unchanged, so it is not refused.
        assert run("Fix the page\n", env=dict(env, HOME=str(home))).returncode == 0
        # PR #235, thirty-second review: an empty HOME makes git read the drive root's config, but sh hands the
        # check HOME "=", and a HOME cygpath cannot read must refuse, not pass.
        for odd, why in (("", "HOME is empty"), ("/proc/x", "cygpath could not read HOME")):
            done = run("Fix the page\n", env=dict(env, HOME=odd))
            assert done.returncode == 1 and why in done.stderr, (odd, done.stderr)
        # PR #235, thirty-third review: sh shows an empty HOME as a folder named "=", so a real HOME ending in such a
        # folder is refused too, and the line must say so rather than call it empty.
        eq = tmp_path / "eq" / "="
        eq.mkdir(parents=True)
        done = run("Fix the page\n", env=dict(env, HOME=str(eq)))
        assert done.returncode == 1 and 'last folder is named "="' in done.stderr, done.stderr


@_pytest.mark.skipif(_shutil.which("sh") is None or _shutil.which("git") is None, reason="needs sh and git")
def test_the_real_pre_commit_hook_refuses_a_personal_author(tmp_path):
    import os
    import subprocess
    ok = "1+t@users.noreply.github.com"
    repo, env = _hook_repo(tmp_path, ok, ok)
    gitleaks = tmp_path / "bin" / "gitleaks"          # a stand-in, so the test needs no gitleaks
    gitleaks.parent.mkdir()
    gitleaks.write_bytes(b"#!/bin/sh\nexit 0\n")
    gitleaks.chmod(0o755)
    env["PATH"] = str(gitleaks.parent) + os.pathsep + env["PATH"]
    hook = repo / ".githooks" / "pre-commit"
    clean = subprocess.run(["sh", str(hook)], cwd=repo, env=env, capture_output=True, text=True)
    assert clean.returncode == 0, clean.stderr
    bad = dict(env, GIT_AUTHOR_EMAIL="someone" + GMAIL)
    assert subprocess.run(["sh", str(hook)], cwd=repo, env=bad, capture_output=True, text=True).returncode == 1
    # The scan of the staged files runs for real too (PR #232 review).
    (repo / "note.md").write_text("mail someone" + GMAIL + "\n", encoding="utf-8")
    _git_in(repo, "add", "note.md")
    assert subprocess.run(["sh", str(hook)], cwd=repo, env=env, capture_output=True, text=True).returncode == 1


# --- The scan of the stored commits before a push (specs/015-pre-push-message-scan) ---

ZERO = "0" * 40


def _push_repo(tmp_path, monkeypatch, name="Alice Example", config=()):
    """A bare remote with a pushed trunk, and a work repository on a new branch "feat", as ROOT."""
    for k in [k for k in list(__import__("os").environ) if k.startswith("GIT_")]:
        monkeypatch.delenv(k, raising=False)
    remote = tmp_path / "remote.git"
    _git_in(tmp_path, "init", "-q", "--bare", str(remote))
    work = tmp_path / "work"
    work.mkdir()
    _git_in(work, "init", "-q", "-b", "trunk")
    _git_in(work, "config", "user.name", "t")
    _git_in(work, "config", "user.email", "1+t@users.noreply.github.com")
    for item in config:
        key, value = item.split("=", 1)
        _git_in(work, "config", key, value)
    _git_in(work, "remote", "add", "origin", str(remote))
    _pcommit(work, "Base")
    _git_in(work, "push", "-q", "origin", "trunk")
    _git_in(work, "switch", "-q", "-c", "feat")
    names = tmp_path / "names.txt"
    names.write_text(name + "\n", encoding="utf-8")
    monkeypatch.setattr(cs, "NAMES_FILE", names)
    monkeypatch.setattr(cs, "ROOT", work)
    return work


def _pcommit(work, message, *config):
    """A commit made without hooks, with the message stored as given. Returns its full ID."""
    args = []
    for item in ("core.hooksPath=/nonexistent",) + config:
        args += ["-c", item]
    msg = work.parent / "msg.txt"
    msg.write_bytes(message if isinstance(message, bytes) else message.encode("utf-8"))
    _git_in(work, *args, "commit", "-q", "--allow-empty", "--cleanup=verbatim", "-F", str(msg))
    return _git_in(work, "rev-parse", "HEAD").stdout.decode().strip()


def _push_mode(monkeypatch, capsys, *lines, remote="origin"):
    """--push as the hook runs it, with the URL the hook gets as its second argument: git runs the hook once for each
    push URL, so a remote's name stands for its first push URL here, and a path for itself. The input comes as
    UTF-8 bytes in a stream whose own text encoding is cp932 with strict errors, as a pipe on the owner's machine
    gives Python, so a decode of the text stream would misread it or fail."""
    import io
    data = "".join(line + "\n" for line in lines).encode("utf-8")
    monkeypatch.setattr(cs.sys, "stdin", io.TextIOWrapper(io.BytesIO(data), encoding="cp932", errors="strict"))
    names = _git_in(cs.ROOT, "remote").stdout.decode().split()
    url = (_git_in(cs.ROOT, "remote", "get-url", "--push", remote).stdout.decode().splitlines()[0]
           if remote in names else remote)
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--push", url])
    capsys.readouterr()
    code = cs.main()
    return code, capsys.readouterr().err


def _new(sha, branch="feat"):
    return f"refs/heads/{branch} {sha} refs/heads/{branch} {ZERO}"


@__import__("pytest").mark.parametrize("message, kind, hidden", [
    ("Thanks to Alice Example\n", "name on the local deny list", "Alice"),
    ("Thanks to Alice\nExample here\n", "name on the local deny list", "Alice"),   # PR #235, thirty-fourth review
    ("Fix\n\nmail someone" + GMAIL + "\n", "email address", GMAIL),
    ("Fix\n\nkey " + FAKE_KEY + "\n", "AWS access key id", FAKE_KEY),
])
def test_a_push_with_a_bad_stored_message_is_refused(tmp_path, monkeypatch, capsys, message, kind, hidden):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _pcommit(work, message)
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and sha[:7] in err and kind in err, err
    assert hidden not in err and "Traceback" not in err


def test_a_push_with_a_personal_author_or_committer_is_refused(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _pcommit(work, "Fix the page\n", "user.email=someone" + GMAIL)
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "author email address" in err and "committer email address" in err, err
    assert GMAIL not in err


def test_a_push_reads_a_commit_in_another_encoding_as_utf8(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch, name="José Example", config=["i18n.commitEncoding=latin1"])
    sha = _pcommit(work, b"Thanks to Jos\xe9 Example\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "name on the local deny list" in err, err


def test_a_replace_ref_cannot_hide_a_bad_commit(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    bad = _pcommit(work, "Thanks to Alice Example\n")
    clean = _git_in(work, "commit-tree", "HEAD^{tree}", "-p", "HEAD~1", "-m", "Fix the page").stdout.decode().strip()
    _git_in(work, "replace", bad, clean)
    code, err = _push_mode(monkeypatch, capsys, _new(bad))
    assert code == 1 and "name on the local deny list" in err, err


def test_a_push_whose_commits_cannot_be_read_is_refused_with_a_plain_line(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _pcommit(work, "Fix the page\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha), remote=str(tmp_path / "missing.git"))   # no such remote
    assert code == 1 and "could not be read" in err and "Traceback" not in err, err


def test_a_remote_sha_that_is_not_here_does_not_stop_the_check(tmp_path, monkeypatch, capsys):
    # The destination may hold commits this repository has not fetched; the check then just reads more commits.
    work = _push_repo(tmp_path, monkeypatch)
    bad = _pcommit(work, "Thanks to Alice Example\n")
    code, err = _push_mode(monkeypatch, capsys, f"refs/heads/feat {bad} refs/heads/feat {'1' * 40}")
    assert code == 1 and bad[:7] in err, err


def test_the_last_commit_check_reads_a_commit_in_another_encoding_as_utf8(tmp_path, monkeypatch):
    work = _push_repo(tmp_path, monkeypatch, name="José Example", config=["i18n.commitEncoding=latin1"])
    _pcommit(work, b"Thanks to Jos\xe9 Example\n")
    assert "commit message name on the local deny list" in cs.last_commit_problems(work, ["José Example"])


def test_clean_pushes_pass_and_commits_on_a_remote_are_not_scanned_again(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    # A bad commit already on the remote's trunk is not this push's concern.
    _git_in(work, "switch", "-q", "trunk")
    _pcommit(work, "Thanks to Alice Example\n")
    _git_in(work, "push", "-q", "origin", "trunk")
    _git_in(work, "switch", "-q", "-C", "feat", "trunk")
    first = _pcommit(work, "Fix the page\n")
    assert _push_mode(monkeypatch, capsys, _new(first))[0] == 0                              # a new branch
    _git_in(work, "push", "-q", "origin", "feat")
    second = _pcommit(work, "Fix the footer\n")
    assert _push_mode(monkeypatch, capsys, f"refs/heads/feat {second} refs/heads/feat {first}")[0] == 0  # an update
    _git_in(work, "switch", "-q", "trunk")
    _pcommit(work, "Fix the header\n")
    _git_in(work, "push", "-q", "origin", "trunk")
    _git_in(work, "switch", "-q", "feat")
    _git_in(work, "-c", "core.hooksPath=/nonexistent", "merge", "-q", "--no-edit", "trunk")
    merged = _git_in(work, "rev-parse", "HEAD").stdout.decode().strip()
    assert _push_mode(monkeypatch, capsys, f"refs/heads/feat {merged} refs/heads/feat {first}")[0] == 0  # a merge
    assert _push_mode(monkeypatch, capsys, f"(delete) {ZERO} refs/heads/old {first}")[0] == 0    # nothing to send


def test_without_a_names_list_the_push_check_says_so_and_still_checks_addresses(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(cs, "NAMES_FILE", tmp_path / "missing.txt")
    sha = _pcommit(work, "Fix\n\nmail someone" + GMAIL + "\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "no names list found" in err and "email address" in err, err


def test_a_push_reads_a_shift_jis_commit_as_utf8(tmp_path, monkeypatch, capsys):
    # Latin-1 bytes are read back by decode_message anyway, so only an encoding like Shift_JIS shows that the
    # message is asked for in UTF-8 (Claude's own check of this pull request before its first code commit).
    name = "山田 花子"   # a made-up name
    work = _push_repo(tmp_path, monkeypatch, name=name, config=["i18n.commitEncoding=shift_jis"])
    sha = _pcommit(work, ("Thanks to " + name + "\n").encode("shift_jis"))
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "name on the local deny list" in err, err


def test_a_pushed_message_gets_no_test_dummy_exemption(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _pcommit(work, "Fix\n\nmail someone" + GMAIL + "  pragma: allowlist secret\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "email address" in err, err


# The first fresh check of specs/015's change, before its code commit, found these.

def test_a_source_ref_with_spaces_is_read_from_the_right(tmp_path, monkeypatch, capsys):
    # A reflog date as the source gives a line of more than 4 fields; the last three are the shas and the remote ref.
    work = _push_repo(tmp_path, monkeypatch)
    sha = _pcommit(work, "Thanks to Alice Example\n")
    code, err = _push_mode(monkeypatch, capsys, f"feat@{{0 seconds ago}} {sha} refs/heads/spaced {ZERO}")
    assert code == 1 and sha[:7] in err, err
    code, err = _push_mode(monkeypatch, capsys, f"refs/heads/feat {sha}")            # a line too short to read
    assert code == 1 and "could not be read" in err and "Traceback" not in err, err


def test_a_commit_on_another_remotes_ref_is_still_scanned_for_this_remote(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    other = tmp_path / "other.git"
    _git_in(tmp_path, "init", "-q", "--bare", str(other))
    sha = _pcommit(work, "Thanks to Alice Example\n")
    _git_in(work, "remote", "add", "side", str(other))
    _git_in(work, "push", "-q", "side", "feat")                      # no hooks here, as with --no-verify
    code, err = _push_mode(monkeypatch, capsys, _new(sha))           # pushed to origin, where it is not
    assert code == 1 and sha[:7] in err, err
    assert _push_mode(monkeypatch, capsys, _new(sha), remote="side")[0] == 0   # side already has it


def test_a_replace_ref_cannot_hide_a_bad_parent_from_the_list(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    _pcommit(work, "Thanks to Alice Example\n")
    top = _pcommit(work, "Fix the page\n")
    trunk = _git_in(work, "rev-parse", "trunk").stdout.decode().strip()
    fake = _git_in(work, "commit-tree", "HEAD^{tree}", "-p", trunk, "-m", "Fix the page").stdout.decode().strip()
    _git_in(work, "replace", top, fake)                               # top now seems to sit on trunk
    code, err = _push_mode(monkeypatch, capsys, _new(top))
    assert code == 1 and "name on the local deny list" in err, err


def test_a_names_list_that_cannot_be_read_refuses_the_push_with_a_plain_line(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _pcommit(work, "Fix the page\n")
    cs.NAMES_FILE.write_bytes(b"Jos\xe9 Example\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "names list could not be read" in err and "Traceback" not in err, err


def test_a_push_check_without_git_is_refused_with_a_plain_line(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _pcommit(work, "Fix the page\n")

    def no_git(*args, **kwargs):
        raise OSError("git is not there")
    monkeypatch.setattr(cs, "_git", no_git)
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "could not be read" in err and "Traceback" not in err, err


# The second fresh check of specs/015's change, before its code commit, found these.

def test_push_input_is_read_as_utf8_bytes_split_at_ascii_spaces(tmp_path, monkeypatch, capsys):
    # A branch name may hold U+3000 or bytes that cp932 reads as U+3000; only ASCII spaces separate the fields.
    work = _push_repo(tmp_path, monkeypatch)
    clean = _pcommit(work, "Fix the page\n")
    assert _push_mode(monkeypatch, capsys, f"refs/heads/feat/\u3041@b {clean} refs/heads/feat/\u3041@b {ZERO}")[0] == 0
    assert _push_mode(monkeypatch, capsys, f"refs/heads/feat/\u3041 {clean} refs/heads/feat/\u3041 {ZERO}")[0] == 0
    _git_in(work, "push", "-q", "origin", "feat:refs/heads/x")
    bad = _pcommit(work, "Thanks to Alice Example\n")
    code, err = _push_mode(monkeypatch, capsys, f"refs/heads/x\u3000y {bad} refs/heads/x\u3000y {ZERO}")
    assert code == 1 and bad[:7] in err, err


def test_a_remote_with_its_own_push_url_does_not_count_its_tracking_refs(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    bad = _pcommit(work, "Thanks to Alice Example\n")
    _git_in(work, "push", "-q", "origin", "feat")                      # origin/feat now has it
    other = tmp_path / "other.git"
    _git_in(tmp_path, "init", "-q", "--bare", str(other))
    _git_in(work, "config", "remote.origin.pushurl", str(other))       # but pushes go elsewhere
    code, err = _push_mode(monkeypatch, capsys, _new(bad))
    assert code == 1 and bad[:7] in err, err


def test_a_push_to_a_url_counts_no_remote_refs(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    other = tmp_path / "other.git"
    _git_in(tmp_path, "init", "-q", "--bare", str(other))
    bad = _pcommit(work, "Thanks to Alice Example\n")
    _git_in(work, "push", "-q", "origin", "feat")                      # only origin has it
    code, err = _push_mode(monkeypatch, capsys, _new(bad), remote=str(other))
    assert code == 1 and bad[:7] in err, err


@__import__("pytest").mark.parametrize("encoding, body", [
    ("UTF-16", "Thanks to Alice Example\n".encode("utf-16-le")),         # git reads a message only up to a NUL byte
    ("UTF-7", b"Thanks to Alice+ACA-Example\n"),                         # an encoding this git does not convert
    (None, b"Fix the page\n\0Thanks to Alice Example\n"),              # a NUL byte without an encoding header
])
def test_a_commit_stored_in_an_encoding_git_may_misread_is_refused(tmp_path, monkeypatch, capsys, encoding, body):
    work = _push_repo(tmp_path, monkeypatch)
    tree = _git_in(work, "rev-parse", "HEAD^{tree}").stdout.decode().strip()
    parent = _git_in(work, "rev-parse", "HEAD").stdout.decode().strip()
    who = b"t <1+t@users.noreply.github.com> 1765000000 +1100"
    raw = (b"tree " + tree.encode() + b"\nparent " + parent.encode() + b"\nauthor " + who + b"\ncommitter " + who
           + (b"\nencoding " + encoding.encode() if encoding else b"") + b"\n\n" + body)
    obj = work.parent / "commit.raw"
    obj.write_bytes(raw)
    sha = _git_in(work, "hash-object", "-t", "commit", "-w", "--literally", str(obj)).stdout.decode().strip()
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and sha[:7] in err, err


# The third fresh check of specs/015's change, before its code commit, found these.

@__import__("pytest").mark.parametrize("encoding", ["UTF-8", "utf8"])
def test_a_commit_that_says_utf8_in_its_header_passes(tmp_path, monkeypatch, capsys, encoding):
    work = _push_repo(tmp_path, monkeypatch)
    tree = _git_in(work, "rev-parse", "HEAD^{tree}").stdout.decode().strip()
    parent = _git_in(work, "rev-parse", "HEAD").stdout.decode().strip()
    who = b"t <1+t@users.noreply.github.com> 1765000000 +1100"
    raw = (b"tree " + tree.encode() + b"\nparent " + parent.encode() + b"\nauthor " + who + b"\ncommitter " + who
           + b"\nencoding " + encoding.encode() + b"\n\nFix the page\n")
    obj = work.parent / "commit.raw"
    obj.write_bytes(raw)
    sha = _git_in(work, "hash-object", "-t", "commit", "-w", "--literally", str(obj)).stdout.decode().strip()
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 0, err


def test_a_remote_with_two_urls_does_not_count_its_tracking_refs(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    bad = _pcommit(work, "Thanks to Alice Example\n")
    _git_in(work, "push", "-q", "origin", "feat")                      # origin/feat has it
    second = tmp_path / "second.git"
    _git_in(tmp_path, "init", "-q", "--bare", str(second))
    _git_in(work, "remote", "set-url", "--add", "origin", str(second))   # but the push also goes here
    assert _push_mode(monkeypatch, capsys, _new(bad))[0] == 0                # the first URL has it
    code, err = _push_mode(monkeypatch, capsys, _new(bad), remote=str(second))   # git runs the hook for each URL
    assert code == 1 and bad[:7] in err, err


def test_a_remote_whose_name_overlaps_another_does_not_count_its_tracking_refs(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    side = tmp_path / "side.git"
    _git_in(tmp_path, "init", "-q", "--bare", str(side))
    bad = _pcommit(work, "Thanks to Alice Example\n")
    added = __import__("subprocess").run(["git", "remote", "add", "origin/side", str(side)], cwd=work,
                                         capture_output=True, env={**__import__("os").environ, "LC_ALL": "C"})
    if b"subset of existing remote" in added.stderr:   # newer git (2.56.1 on GitHub's runner) refuses this name
        __import__("pytest").skip("this git refuses a remote name that overlaps another")
    assert added.returncode == 0, added.stderr
    _git_in(work, "push", "-q", "origin/side", "feat")                 # refs/remotes/origin/side/feat has it
    code, err = _push_mode(monkeypatch, capsys, _new(bad))
    assert code == 1 and bad[:7] in err, err


# PR #244's first review: tracking refs need not show what the destination has, so the check asks the push URL.

def test_a_fetch_refspec_writing_under_this_remotes_refs_does_not_hide_a_commit(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    fork = tmp_path / "fork.git"
    _git_in(tmp_path, "init", "-q", "--bare", str(fork))
    bad = _pcommit(work, "Thanks to Alice Example\n")
    _git_in(work, "push", "-q", str(fork), "feat:refs/heads/bad")
    _git_in(work, "remote", "add", "fork", str(fork))
    _git_in(work, "config", "remote.fork.fetch", "+refs/heads/*:refs/remotes/origin/*")
    _git_in(work, "fetch", "-q", "fork")                                 # refs/remotes/origin/bad now has it
    top = _pcommit(work, "Fix the page\n")
    code, err = _push_mode(monkeypatch, capsys, _new(top))
    assert code == 1 and bad[:7] in err, err


def test_githubs_own_merge_address_is_allowed():
    # GitHub makes every merge commit with this committer, which is not personal data (PR #244, first review).
    assert cs.email_allowed("noreply@" + "github.com")
    assert not cs.email_allowed("someone" + GMAIL)


# PR #244's second review found these.

def test_a_push_url_that_ls_remote_would_rewrite_is_refused(tmp_path, monkeypatch, capsys):
    # With url.<mirror>.insteadOf, ls-remote on the push URL would list the mirror, not the destination.
    work = _push_repo(tmp_path, monkeypatch)
    dest = tmp_path / "remote.git"
    mirror = tmp_path / "mirror.git"
    _git_in(tmp_path, "init", "-q", "--bare", str(mirror))
    bad = _pcommit(work, "Thanks to Alice Example\n")
    _git_in(work, "push", "-q", str(mirror), "feat")                    # only the mirror has it
    _git_in(work, "config", f"url.{mirror.as_posix()}.insteadOf", dest.as_posix())
    code, err = _push_mode(monkeypatch, capsys, _new(bad), remote=dest.as_posix())
    assert code == 1 and "could not be read" in err, err


def test_a_replace_ref_cannot_hide_a_commit_from_the_encoding_check(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    tree = _git_in(work, "rev-parse", "HEAD^{tree}").stdout.decode().strip()
    parent = _git_in(work, "rev-parse", "HEAD").stdout.decode().strip()
    who = b"t <1+t@users.noreply.github.com> 1765000000 +1100"
    raw = (b"tree " + tree.encode() + b"\nparent " + parent.encode() + b"\nauthor " + who + b"\ncommitter " + who
           + b"\nencoding UTF-16\n\n" + "Thanks to Alice Example\n".encode("utf-16-le"))
    obj = work.parent / "commit.raw"
    obj.write_bytes(raw)
    bad = _git_in(work, "hash-object", "-t", "commit", "-w", "--literally", str(obj)).stdout.decode().strip()
    clean = _git_in(work, "commit-tree", tree, "-p", parent, "-m", "Fix the page").stdout.decode().strip()
    _git_in(work, "replace", bad, clean)
    code, err = _push_mode(monkeypatch, capsys, _new(bad))
    assert code == 1 and "commit encoding other than UTF-8" in err, err


@__import__("pytest").mark.skipif(__import__("shutil").which("ssh-keygen") is None, reason="needs ssh-keygen")
def test_a_signed_commit_passes_with_log_show_signature_on(tmp_path, monkeypatch, capsys):
    # With log.showSignature, git log adds signature lines to its output unless told not to.
    work = _push_repo(tmp_path, monkeypatch, config=["log.showSignature=true"])
    key = tmp_path / "key"
    __import__("subprocess").run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True,
                                 capture_output=True)
    sha = _pcommit(work, "Fix the page\n", "gpg.format=ssh", f"user.signingkey={key.as_posix()}", "commit.gpgsign=true")
    assert b"gpgsig" in _git_in(work, "cat-file", "commit", sha).stdout
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 0, err


def test_a_commit_sent_under_two_refs_is_reported_once(tmp_path, monkeypatch, capsys):
    # PR #244's third review: the commits are listed without repeats, which no test showed.
    work = _push_repo(tmp_path, monkeypatch)
    bad = _pcommit(work, "Thanks to Alice Example" + chr(10))
    code, err = _push_mode(monkeypatch, capsys, _new(bad, "a"), _new(bad, "b"))
    assert code == 1 and err.count(bad[:7]) == 1, err


# PR #244's fifth review found these.

def _raw_commit(work, headers=b"", body=b"Fix the page\n", author=None):
    """A commit object written by hand on top of HEAD, as only `hash-object --literally` can make it."""
    tree = _git_in(work, "rev-parse", "HEAD^{tree}").stdout.decode().strip()
    parent = _git_in(work, "rev-parse", "HEAD").stdout.decode().strip()
    who = author or b"t <1+t@users.noreply.github.com> 1765000000 +1100"
    raw = (b"tree " + tree.encode() + b"\nparent " + parent.encode() + b"\nauthor " + who + b"\ncommitter "
           + b"t <1+t@users.noreply.github.com> 1765000000 +1100\n" + headers + b"\n" + body)
    obj = work.parent / "commit.raw"
    obj.write_bytes(raw)
    return _git_in(work, "hash-object", "-t", "commit", "-w", "--literally", str(obj)).stdout.decode().strip()


@__import__("pytest").mark.parametrize("headers, author", [
    (b"x-note someone" + GMAIL.encode() + b" Alice Example\n", None),                         # a header git does not write
    (b"", b"t <1+t@users.noreply.github.com>\0Alice Example <someone" + GMAIL.encode() + b"> 1765000000 +1100"),  # a NUL in a header line
    (b"x-note clean\0more\n", None),                                                          # a NUL with clean text around it
])
def test_a_commit_header_that_is_not_read_is_refused(tmp_path, monkeypatch, capsys, headers, author):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _raw_commit(work, headers=headers, author=author)
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and sha[:7] in err and "Alice" not in err, err


def test_a_message_with_raw_latin1_bytes_and_no_encoding_header_is_read_as_git_stores_it(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch, name="Jos\u00e9 Example")
    sha = _raw_commit(work, body=b"Thanks to Jos\xe9 Example\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "name on the local deny list" in err, err


def test_the_remote_sha_counts_when_the_destination_hides_its_ref(tmp_path, monkeypatch, capsys):
    # uploadpack.hideRefs keeps a branch out of ls-remote, but git still gives the hook its sha.
    work = _push_repo(tmp_path, monkeypatch)
    remote = tmp_path / "remote.git"
    old_bad = _pcommit(work, "Thanks to Alice Example\n")
    _git_in(work, "push", "-q", "origin", "feat")
    _git_in(remote, "config", "uploadpack.hideRefs", "refs/heads/feat")
    clean = _pcommit(work, "Fix the page\n")
    code, err = _push_mode(monkeypatch, capsys, f"refs/heads/feat {clean} refs/heads/feat {old_bad}")
    assert code == 0, err


# PR #244's sixth review: an address or a name could hide in a header that git does write.

_ADDR = b"someone" + GMAIL.encode()
_WHO = b"t <1+t@users.noreply.github.com> 1765000000 +1100"


@__import__("pytest").mark.parametrize("headers", [
    b"parent Alice Example " + _ADDR + b"\n",                                          # an extra parent line
    b"gpgsig -----BEGIN PGP SIGNATURE-----\n Comment: Alice Example <" + _ADDR + b">\n -----END PGP SIGNATURE-----\n",
    b" Alice Example <" + _ADDR + b">\n",                                              # a stray continuation line
])
def test_an_address_or_a_name_in_any_header_line_is_refused(tmp_path, monkeypatch, capsys, headers):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _raw_commit(work, headers=headers)
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and sha[:7] in err and "Alice" not in err and GMAIL not in err, err


def test_a_second_author_line_is_checked_too(tmp_path, monkeypatch, capsys):
    # git shows one of two author lines; the other must not slip through.
    work = _push_repo(tmp_path, monkeypatch)
    sha = _raw_commit(work, author=b"Alice Example <" + _ADDR + b"> 1765000000 +1100\nauthor " + _WHO)
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "author email address" in err, err


def test_each_kind_of_header_problem_is_reported_once(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _raw_commit(work, headers=b"x-one " + _ADDR + b"\nx-two " + _ADDR + b"\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and err.count("email address") == 1, err


def test_a_tool_header_without_personal_data_passes(tmp_path, monkeypatch, capsys):
    # Some tools write their own headers, such as Jujutsu's change-id; a clean one is not refused.
    work = _push_repo(tmp_path, monkeypatch)
    sha = _raw_commit(work, headers=b"change-id kxzmovnpwrlsqtuzyxwvpqrsonmlkjih\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 0, err


def test_two_bad_author_lines_and_two_encodings_are_each_reported_once(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    bad = b"Alice Example <" + _ADDR + b"> 1765000000 +1100"
    sha = _raw_commit(work, author=bad + b"\nauthor " + bad, headers=b"encoding latin1\nencoding latin1\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and err.count("author email address") == 1 and err.count("encoding other than UTF-8") == 1, err


# PR #244's seventh review: a key in the author or committer line was checked for addresses only.

def test_a_key_in_a_raw_author_line_is_refused(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _raw_commit(work, author=FAKE_KEY.encode() + b" <1+t@users.noreply.github.com> 1765000000 +1100")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "AWS access key id" in err and FAKE_KEY not in err, err


@__import__("pytest").mark.parametrize("address", [
    "someone@gm" + "ä" + "il.com",   # a non-ASCII domain the raw-line search does not see
    "someone@gmail",                      # no top-level domain
])
def test_an_author_address_the_raw_line_search_misses_is_still_refused(tmp_path, monkeypatch, capsys, address):
    # PR #244's eighth review: only the full-match check of %ae and %ce refuses these.
    work = _push_repo(tmp_path, monkeypatch)
    sha = _pcommit(work, "Fix the page\n", "user.email=" + address)
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "author email address" in err and "committer email address" in err, err


def test_a_name_split_between_the_last_header_line_and_the_message_is_refused(tmp_path, monkeypatch, capsys):
    # PR #244's ninth review: the header lines and the message were scanned apart.
    work = _push_repo(tmp_path, monkeypatch)
    sha = _raw_commit(work, headers=b"x-note thanks Alice\n", body=b"Example helped\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "name on the local deny list" in err and "Alice" not in err, err


def test_a_header_line_gets_no_test_dummy_exemption(tmp_path, monkeypatch, capsys):
    # PR #244's tenth review: no test covered the rule for header lines.
    work = _push_repo(tmp_path, monkeypatch)
    sha = _raw_commit(work, headers=b"x-note " + _ADDR + b"  " + ("pragma: allowlist" + " secret").encode() + b"\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "commit header email address" in err, err


def test_a_header_line_with_raw_latin1_bytes_is_read_as_git_stores_it(tmp_path, monkeypatch, capsys):
    # PR #244's tenth review: the Latin-1 read was tested only for the message.
    work = _push_repo(tmp_path, monkeypatch, name="José Example")
    sha = _raw_commit(work, headers=b"x-note thanks Jos\xe9 Example\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "commit header name on the local deny list" in err, err


def test_push_with_more_than_one_url_prints_the_usage(monkeypatch, capsys):
    # PR #244's seventeenth review: the argument count of --push had no test.
    monkeypatch.setattr(cs.sys, "argv", ["check_secrets.py", "--push", "../r.git", "extra"])
    code = cs.main()
    assert code == 2 and "Usage" in capsys.readouterr().out


def test_a_name_in_the_message_alone_is_reported_once(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _pcommit(work, "Thanks to Alice Example\n")
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and err.count("name on the local deny list") == 1, err


def test_a_key_as_the_author_and_committer_name_is_refused(tmp_path, monkeypatch, capsys):
    work = _push_repo(tmp_path, monkeypatch)
    sha = _pcommit(work, "Fix the page\n", "user.name=" + FAKE_KEY)
    code, err = _push_mode(monkeypatch, capsys, _new(sha))
    assert code == 1 and "AWS access key id" in err and FAKE_KEY not in err, err
