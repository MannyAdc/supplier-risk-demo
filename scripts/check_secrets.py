"""Scan files for keys and personal data. Runs before every commit and in CI.

Usage:
    python scripts/check_secrets.py --staged              # what is about to be committed (pre-commit hook)
    python scripts/check_secrets.py --all                 # every tracked file (CI)
    python scripts/check_secrets.py --only-tests-staged   # exit 0 if every staged change is under tests/
    python scripts/check_secrets.py --identity            # the next commit's author and committer addresses
    python scripts/check_secrets.py --message FILE        # a commit message (commit-msg hook)
    python scripts/check_secrets.py --last-commit         # the commit already made at HEAD (the public copy)
    python scripts/check_secrets.py --push URL            # the commits a push to URL would send (pre-push hook, input on stdin)

Flags:
- AWS access key ids and private key blocks.
- Email addresses, except reserved test domains (.test, example.com/.org/.net),
  GitHub noreply addresses (noreply@github.com included), noreply@anthropic.com and the git SSH remote
  git@github.com. So a personal address is caught without ever being written
  into this repository. Percent-encoded addresses and non-ASCII domains are not
  caught (known limit).
- Names on the local deny list config/names_denylist.txt (git-ignored, one term per
  line, case-insensitive, lines starting with # ignored). The owner keeps personal
  names and paths there. A name is found also when whitespace (a line break, two
  spaces, a tab) splits it. A linked worktree reads the main checkout's list. The
  modes that read the list (--staged, --all, --message, --last-commit, --push) print a
  notice when no list is found.

A line of a file that must keep a flagged string (a test dummy) ends with
"pragma: allowlist secret". A commit message gets no such exemption. A commit
message is also checked as git will store it, cleaned by git stripspace, and a commit whose
i18n.commitEncoding is not UTF-8 is refused. Before a push, --push reads the stored
commits instead, so it does not depend on git's cleanup, settings or HOME
(specs/015-pre-push-message-scan).
Exit code 1 when anything is found.
UTF-16 files (with a byte-order mark) are scanned. Other files with NUL bytes are
treated as binary and skipped.
"""
import bisect
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMES_FILE = ROOT / "config" / "names_denylist.txt"
ALLOW = "pragma: allowlist secret"

PATTERNS = [
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key id"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key"),
]
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
ALLOWED_EMAIL_DOMAINS = re.compile(
    r"(?:^|\.)(?:example\.(?:com|org|net)|users\.noreply\.github\.com)$|\.test$", re.I)
ALLOWED_EMAILS = {"noreply@anthropic.com", "noreply@github.com", "git@github.com"}   # GitHub makes its merges as noreply@github.com


def email_allowed(address: str) -> bool:
    """A reserved test domain, a GitHub noreply address (GitHub's own merge address included), noreply@anthropic.com or
    the git SSH remote."""
    m = EMAIL.fullmatch(address.strip())
    return bool(m) and (m.group(0).lower() in ALLOWED_EMAILS or bool(ALLOWED_EMAIL_DOMAINS.search(m.group(1))))


def scan_text(path: str, text: str, names: list[str] | None = None,
              allow_pragma: bool = True, by_line_feed: bool = False) -> list[tuple[str, int, str]]:
    """(path, line number, kind) for every finding in one file's text. A line ending in the test-dummy
    exemption is skipped only when allow_pragma is true, which a commit message never needs (FR-009).
    With by_line_feed, lines end only at a line feed, as git counts the lines of a commit message."""
    hits, skipped = [], set()
    for no, line in enumerate(text.split("\n") if by_line_feed else text.splitlines(), start=1):
        if allow_pragma and line.rstrip().endswith(ALLOW):
            skipped.add(no)
            continue
        for rx, kind in PATTERNS:
            if rx.search(line):
                hits.append((path, no, kind))
        for m in EMAIL.finditer(line):
            if not email_allowed(m.group(0)):
                hits.append((path, no, "email address"))
    hits += [(path, no, "name on the local deny list") for no in _name_lines(text, names, skipped,
                                                                             by_line_feed=by_line_feed)]
    return sorted(hits, key=lambda h: h[1])


def _name_lines(text: str, names: list[str] | None, skipped: set[int],
                by_line_feed: bool = False) -> list[int]:
    """The lines where a deny-listed name starts. The text is matched with all whitespace collapsed to
    one space, so a name split by a line break, two spaces or a tab is found too (FR-008). With
    by_line_feed, lines end only at a line feed, as in git, not also at \\r, \\f and the other breaks of
    str.splitlines (PR #235, first review)."""
    wanted = [" ".join(n.lower().split()) for n in (names or []) if n.strip()]
    if not wanted:
        return []
    parts, size, starts, lines = [], 0, [], []   # pieces joined once at the end, so long files stay fast
    for no, line in enumerate(text.split("\n") if by_line_feed else text.splitlines(), start=1):
        if no in skipped:
            parts.append("\0 ")   # a break no name can span, so the lines around a skipped line stay apart
            size += 2
            continue
        for word in line.lower().split():
            starts.append(size)
            lines.append(no)
            parts.append(word + " ")
            size += len(word) + 1
    joined = "".join(parts)
    found = set()
    for name in wanted:
        i = joined.find(name)
        while i != -1:
            found.add(lines[bisect.bisect_right(starts, i) - 1])
            i = joined.find(name, i + 1)
    return sorted(found)


def decode(data: bytes) -> str | None:
    """File bytes as text: UTF-16 if it has a byte-order mark, None for binary, else UTF-8."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    if b"\0" in data[:4096]:
        return None
    return data.decode("utf-8", errors="replace")


def read_names(path: Path) -> list[str]:
    """The local deny list. utf-8-sig, so a byte-order mark does not hide the first entry."""
    if not path.exists():
        return []
    return [ln.strip() for ln in path.read_text(encoding="utf-8-sig").splitlines()
            if ln.strip() and not ln.strip().startswith("#")]


def names_file(root: Path) -> Path | None:
    """The names list of this checkout, or else of the main checkout: a linked worktree has no git-ignored
    files of its own (FR-007). None when neither has one."""
    own = root / "config" / "names_denylist.txt"
    if own.exists():
        return own
    try:
        common = _git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    except (subprocess.CalledProcessError, OSError):
        return None
    shared = Path(common.decode("utf-8", "replace").strip()).parent / "config" / "names_denylist.txt"
    return shared if shared.exists() else None


def _names() -> list[str]:
    """The names to check, with a notice when no list is found, so a missing list is never silent."""
    path = NAMES_FILE if NAMES_FILE.exists() else names_file(ROOT)
    if path is None:
        print("check_secrets: no names list found, names were not checked.", file=sys.stderr)
        return []
    return read_names(path)


def _git(root: Path, *args: str) -> bytes:
    """git's output, without GIT_CONFIG: that variable changes only the git config command, which then reads only
    the file it names, while git commit keeps every other setting (PR #235, twenty-eighth review)."""
    env = {k: v for k, v in os.environ.items() if k.upper() != "GIT_CONFIG"}
    return subprocess.run(["git", *args], cwd=root, capture_output=True, check=True, env=env).stdout


def _paths(out: bytes) -> list[str]:
    """Paths from a NUL-separated (-z) git listing, so unusual names arrive unquoted."""
    return [p.decode("utf-8", errors="surrogateescape") for p in out.split(b"\0") if p]


def staged_paths(root: Path) -> list[str]:
    """Every staged change, with renames shown as a delete plus an add, deletions included."""
    return _paths(_git(root, "diff", "--cached", "--name-only", "--no-renames", "-z"))


def only_test_files_staged(root: Path) -> bool:
    """True if something is staged and every staged change (deletions too) is under tests/."""
    paths = staged_paths(root)
    return bool(paths) and all(p.startswith("tests/") for p in paths)


def staged_files(root: Path) -> list[tuple[str, str]]:
    """(path, staged text) for every staged file that exists after the commit."""
    out = []
    for p in _paths(_git(root, "diff", "--cached", "--name-only", "--no-renames", "--diff-filter=d", "-z")):
        text = decode(_git(root, "show", f":{p}"))
        if text is not None:
            out.append((p, text))
    return out


def all_files(root: Path) -> list[tuple[str, str]]:
    out = []
    for p in _paths(_git(root, "ls-files", "-z")):
        f = root / p
        if f.is_file():
            text = decode(f.read_bytes())
            if text is not None:
                out.append((p, text))
    return out


def identity_problems(root: Path) -> list[str]:
    """The kinds of address problem in the identity git would give the next commit (specs/012-commit-identity-guard).
    The address is checked, and any address written in the name (PR #229, fifth review). The name is not checked
    against the deny list, so a deny-listed user name cannot block every commit."""
    problems = []
    for var, who in (("GIT_AUTHOR_IDENT", "author"), ("GIT_COMMITTER_IDENT", "committer")):
        ident = _git(root, "var", var).decode("utf-8", "replace")
        m = re.search(r"<([^>]*)>", ident)
        if not m or not email_allowed(m.group(1)) or not _name_allowed(ident[:m.start()]):
            problems.append(f"{who} email address")
    return problems


def _name_allowed(name: str) -> bool:
    """No address that is not allowed appears in a commit's name field."""
    return all(email_allowed(m.group(0)) for m in EMAIL.finditer(name))


# The characters git commit may pick for core.commentChar=auto. git stripspace does not pick one: it keeps the comment
# string set before "auto" ("#" when none is), so the check asks it once for each of them (PR #235, twenty-second
# review).
AUTO_COMMENT_CHARS = "#;@!$%^&|:"


def _is_noncharacter(ch: str) -> bool:
    return 0xFDD0 <= ord(ch) <= 0xFDEF or ord(ch) & 0xFFFE == 0xFFFE


def decode_message(data: bytes) -> str:
    """A commit message's bytes as git stores them when i18n.commitEncoding is not set or is "utf-8" or "utf8" (the
    only case the check reads): valid UTF-8 apart from the
    noncharacters (U+FDD0 to U+FDEF, U+xxFFFE, U+xxFFFF), and each other byte as its Latin-1 character (PR #235,
    third and fourth reviews)."""
    text = data.decode("utf-8", "surrogateescape")
    text = "".join(ch.encode("utf-8").decode("latin-1") if _is_noncharacter(ch) else ch for ch in text)
    return re.sub("[\udc80-\udcff]", lambda m: chr(ord(m.group()) - 0xdc00), text)


def _config(root: Path, key: str) -> str:
    """A git config value, with git -c settings, or "" when it is not set or cannot be read. Only git's own line feed
    is removed, so a value such as " " keeps its space."""
    try:
        return _git(root, "config", "--get", key).decode("latin-1").removesuffix("\n")
    except (subprocess.CalledProcessError, OSError):
        return ""


def commit_encoding(root: Path) -> str | None:
    """The i18n.commitEncoding set in git config, unless it is not set or is a name git counts as UTF-8: "utf-8" or
    "utf8", without case. For any other value, an empty one included, git writes an encoding header and keeps the raw
    bytes (PR #235, fourth and twentieth reviews). A value that cannot be read counts as set, so the check fails
    closed."""
    try:
        value = _git(root, "config", "--get", "i18n.commitEncoding").decode("latin-1").removesuffix("\n")
    except subprocess.CalledProcessError as error:
        if error.returncode == 1:   # git config --get: the key is not set
            return None
        return "(unreadable)"
    except OSError:
        return "(unreadable)"
    return None if value.lower() in ("utf-8", "utf8") else value


def _stripspace(data: bytes, root: Path, config: tuple[str, ...] = ()) -> bytes:
    """git's comment-stripping cleanup of `data`, run in `root` with any extra git -c settings."""
    args = ["git"] + [part for item in config for part in ("-c", item)] + ["stripspace", "--strip-comments"]
    return subprocess.run(args, cwd=root, input=data, capture_output=True, check=True).stdout


def cleaned_messages(data: bytes, root: Path) -> list[bytes]:
    """The messages git may store for this commit message: as written, and git's comment-stripping cleanup with the
    comment setting as git resolves it, plus once for each character "auto" may pick when either comment key reads
    auto. git stripspace does the cleanup in `root`, so the comment strings, git config, git -c settings, which of the
    two keys was set last, and the trimming are git's own (PR #235, rebuilt on git stripspace after the nineteenth
    review, and the twentieth review). git's whitespace-only cleanup is not read on its own: it only trims line ends
    and blank lines, which the scan ignores in a UTF-8 message, the only kind the check reads. Raises OSError or
    CalledProcessError when git stripspace cannot run."""
    readings = [data, _stripspace(data, root)]
    if "auto" in (_config(root, "core.commentChar").lower(), _config(root, "core.commentString").lower()):
        for char in AUTO_COMMENT_CHARS:
            readings.append(_stripspace(data, root, (f"core.commentChar={char}", f"core.commentString={char}")))
    return readings


def message_problems(message: str | bytes, names: list[str] | None = None,
                     root: Path | None = None) -> list[tuple[str, int, str]]:
    """Findings in a commit message, with the rules for files, in each message git may store (cleaned_messages). Every
    line counts: git keeps "#" lines with -F and a cleanup of whitespace or verbatim (PR #229 review), and git's own
    editor-mode lines are scanned too, so the check fails closed (PR #229, fifth review). The test-dummy exemption does
    not apply. Lines end only at line feeds, as git counts them. Each kind of finding is reported once: every finding
    in the message as written, then the first of a kind that only a cleaned message shows."""
    data = message if isinstance(message, bytes) else message.encode("utf-8")
    readings = cleaned_messages(data, root if root is not None else ROOT)
    hits = scan_text("commit message", decode_message(readings[0]), names, allow_pragma=False, by_line_feed=True)
    for reading in readings[1:]:
        for hit in scan_text("commit message", decode_message(reading), names, allow_pragma=False, by_line_feed=True):
            if not any(h[2] == hit[2] for h in hits):
                hits.append(hit)
    return sorted(hits, key=lambda h: h[1])


def commit_problems(root: Path, rev: str, names: list[str] | None = None) -> list[str]:
    """The kinds of problem in one stored commit: an address in its author's or committer's line, its header lines,
    its message, and a stored encoding git may misread. git reads the commit without replace refs, without signature
    lines and in UTF-8, so no setting changes what is read; %ae and %ce ignore .mailmap. A commit stored
    with an encoding other than UTF-8 is refused, because git does not convert every encoding, and a NUL byte anywhere
    in the raw commit is refused, because git reads a message or a header line only up to it. In every author
    and committer line, however many there are, each address the search finds must be allowed and no key may appear
    (the names list is not applied to it, a stated limit), and every other header line (parent
    lines, signatures, a merged tag, a tool's own header, continuation lines) is scanned with the rules for files
    except the test-dummy exemption,
    because the reads below see only one author and one committer. Those header lines and the message are also
    scanned for names as one text, so a name split between them is found (specs/015-pre-push-message-scan)."""
    def field(fmt: str) -> bytes:
        return _git(root, "--no-replace-objects", "log", "-1", "--no-show-signature", "--encoding=UTF-8",
                    f"--format={fmt}", rev, "--")
    problems = []
    header, _, body = _git(root, "--no-replace-objects", "cat-file", "commit", rev).partition(b"\n\n")
    other = []
    for line in header.split(b"\n"):
        if line.startswith((b"author ", b"committer ")):
            who = "author" if line.startswith(b"author ") else "committer"
            text = line.decode("utf-8", "surrogateescape")
            if not all(email_allowed(m.group(0)) for m in EMAIL.finditer(text)):
                problems.append(f"{who} email address")
            problems += [f"commit header {kind}" for rx, kind in PATTERNS if rx.search(text)]   # keys, not names
            continue
        other.append(line)
        if line.startswith(b"encoding ") and line[9:].decode("latin-1").lower() not in ("utf-8", "utf8"):
            problems.append("commit encoding other than UTF-8")
    other_text = decode_message(b"\n".join(other))
    problems += sorted({f"commit header {kind}" for _, _, kind in
                        scan_text("commit header", other_text, names, allow_pragma=False, by_line_feed=True)})
    if b"\0" in header:
        problems.append("commit header with a NUL byte")
    if b"\0" in body:
        problems.append("commit message with a NUL byte")
    for fmt, who in (("%ae", "author"), ("%ce", "committer")):   # the raw lines above hold the name fields
        if not email_allowed(field(fmt).decode("utf-8", "replace").strip()):
            problems.append(f"{who} email address")
    message = decode_message(field("%B"))
    problems += sorted({f"commit message {kind}" for _, _, kind in
                        scan_text("commit message", message, names, allow_pragma=False, by_line_feed=True)})
    if not any(p.endswith("name on the local deny list") for p in problems) and _name_lines(
            other_text + "\n" + message, names, set(), by_line_feed=True):
        problems.append("commit header and message name on the local deny list")
    return list(dict.fromkeys(problems))   # each kind once


def last_commit_problems(root: Path, names: list[str] | None = None) -> list[str]:
    """The kinds of problem in the commit already made at HEAD. For a folder where the hooks are not turned on, such as
    the public copy (docs/BEFORE_PUBLISHING.md)."""
    return commit_problems(root, "HEAD", names)


def push_commits(root: Path, lines: list[str], url: str) -> list[str]:
    """The commits a push to `url` would send that `url` does not already have, from the lines git gives the pre-push
    hook ("<local ref> <local sha> <remote ref> <remote sha>"), in order and without repeats. The fields are split only
    at ASCII spaces, as git writes them, and read from the right, because a source such as "feat@{0 seconds ago}"
    holds spaces. A deletion sends nothing. git runs the hook once for each push URL and gives it as the hook's second
    argument, so `git ls-remote url` tells what that destination really has, whatever the remote's tracking refs,
    fetch refspecs or other URLs say. ls-remote would rewrite a URL that an insteadOf rule matches, and then list
    another place, so such a URL is refused. Commits it has that are not here are skipped (--ignore-missing). Raises
    CalledProcessError or OSError when git cannot list the commits, and ValueError for a line it cannot read or a
    missing URL (specs/015-pre-push-message-scan)."""
    if not url:
        raise ValueError("no push URL")
    if _git(root, "ls-remote", "--get-url", url).decode("utf-8", "surrogateescape").strip() != url:
        raise ValueError("ls-remote would ask another URL than the push URL")
    have = [line.split()[0] for line in _git(root, "ls-remote", url).decode("ascii", "replace").splitlines()
            if line.strip()]
    commits: list[str] = []
    for line in lines:
        parts = [field for field in line.rstrip("\r").split(" ") if field]
        if not parts:
            continue
        if len(parts) < 4:
            raise ValueError("a pre-push line with fewer than 4 fields")
        local_sha, remote_sha = parts[-3], parts[-1]
        if set(local_sha) == {"0"}:
            continue
        exclude = have + ([remote_sha] if set(remote_sha) != {"0"} else [])
        listed = subprocess.run(["git", "--no-replace-objects", "rev-list", "--ignore-missing", "--stdin"], cwd=root,
                                input="\n".join([local_sha] + ["^" + sha for sha in exclude]).encode("ascii") + b"\n",
                                capture_output=True, check=True,
                                env={k: v for k, v in os.environ.items() if k.upper() != "GIT_CONFIG"}).stdout
        for sha in listed.decode("ascii").split():
            if sha not in commits:
                commits.append(sha)
    return commits


def main() -> int:
    args = sys.argv[1:]
    if args == ["--only-tests-staged"]:
        return 0 if only_test_files_staged(ROOT) else 1
    if args == ["--identity"]:
        try:
            problems = identity_problems(ROOT)
        except subprocess.CalledProcessError:   # git's own error text, which can hold the identity, is not shown
            print("check_secrets: the commit's identity could not be read. Set user.name and user.email.",
                  file=sys.stderr)
            return 1
        for kind in problems:   # never the address itself
            print(f"check_secrets: commit {kind} is not allowed. Use the GitHub noreply address.", file=sys.stderr)
        return 1 if problems else 0
    if args == ["--last-commit"]:
        if subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=ROOT, capture_output=True).returncode:
            print("check_secrets: there is no commit yet to check.", file=sys.stderr)
            return 1
        problems = last_commit_problems(ROOT, _names())
        for kind in problems:   # never the address, the name or the text itself
            print(f"check_secrets: the last commit's {kind} is not allowed.", file=sys.stderr)
        return 1 if problems else 0
    if args[:1] == ["--push"] and len(args) <= 2:
        try:
            names = _names()
        except (OSError, ValueError):
            print("check_secrets: the names list could not be read, so the push was not checked.", file=sys.stderr)
            return 1
        try:
            lines = sys.stdin.buffer.read().decode("utf-8", "surrogateescape").split("\n")
            found = [(sha, kind) for sha in push_commits(ROOT, lines, "".join(args[1:]))
                     for kind in commit_problems(ROOT, sha, names)]
        except (subprocess.CalledProcessError, OSError, ValueError):
            print("check_secrets: the commits of this push could not be read, so the push was not checked.",
                  file=sys.stderr)
            return 1
        for sha, kind in found:   # never the address, the name or the text itself
            print(f"check_secrets: commit {sha[:7]}: {kind} is not allowed.", file=sys.stderr)
        return 1 if found else 0
    if len(args) == 2 and args[0] == "--message":
        try:
            data = Path(args[1]).read_bytes()
        except OSError:
            print("check_secrets: the commit message file could not be read.", file=sys.stderr)
            return 1
        # The check reads only UTF-8 messages, so a commit whose i18n.commitEncoding is anything else is refused (PR #235,
        # rebuilt after the nineteenth review). The value is not printed.
        if commit_encoding(ROOT) is not None:
            print("check_secrets: i18n.commitEncoding is set to an encoding other than UTF-8, or could not be read. The "
                  "check reads only UTF-8 commit messages, so this commit is refused. Unset it or set it to UTF-8.",
                  file=sys.stderr)
            return 1
        try:
            names = _names()
        except (OSError, ValueError):   # PR #235, twenty-fifth and twenty-sixth reviews: a list that cannot be read
            # or is not UTF-8 is not reported as a git stripspace failure, and gives no traceback
            print("check_secrets: the names list could not be read, so the commit message could not be checked.",
                  file=sys.stderr)
            return 1
        try:
            hits = message_problems(data, names, ROOT)
        except (subprocess.CalledProcessError, OSError):
            print("check_secrets: git stripspace could not clean the commit message, so it could not be checked.",
                  file=sys.stderr)
            return 1
        for path, no, kind in hits:
            print(f"check_secrets: {path}:{no}: {kind}", file=sys.stderr)
        return 1 if hits else 0
    if args not in (["--staged"], ["--all"]):
        print(__doc__)
        return 2
    names = _names()
    files = staged_files(ROOT) if args == ["--staged"] else all_files(ROOT)
    hits = [h for path, text in files for h in scan_text(path, text, names)]
    for path, no, kind in hits:
        # The finding is never printed, only where it is and what kind it is.
        print(f"check_secrets: {path}:{no}: {kind}", file=sys.stderr)
    if hits:
        print(f"check_secrets: {len(hits)} finding(s). Fix them, or end a test-dummy line with '{ALLOW}'.",
              file=sys.stderr)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
