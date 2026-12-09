"""Look for the owner's real secrets, letter by letter, in everything a git repository ever held.

Only a person runs this, never a coding agent: it reads the secrets on this computer. It prints where a secret was found, and
never the secret. Nothing is saved or sent.

    .venv\\Scripts\\python.exe scripts\\find_my_secrets.py                       # this repository
    .venv\\Scripts\\python.exe scripts\\find_my_secrets.py --repo C:\\path\\copy   # another one, for example the copy to publish
    .venv\\Scripts\\python.exe scripts\\find_my_secrets.py --ask                  # also asks for secrets that are only in AWS (what you paste stays hidden)

It searches every file version, old file names, commit messages, authors, tags, and the pull requests when the GitHub program can
read them. It says what it could not search. It cannot find a secret that was split or changed.
"""
import argparse
import getpass
import os
import re
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
MIN_LENGTH = 6                                              # a shorter value would be found everywhere
SECRET_NAMES = ("PASSWORD", "CODE", "SECRET", "TOKEN", "KEY", "AGENT", "EMAIL", "CONTACT")
ONLY_IN_AWS = ("the AWS account number", "the live demo's access code", "the live demo's database password")
PLACES = {"commit": "commit messages", "tree": "a file name", "tag": "a tag"}


class CannotSearch(Exception):
    """The search would be incomplete, so it stops and says why."""


def git(repo: Path, *args: str) -> bytes:
    run = subprocess.run(["git", *args], cwd=repo, capture_output=True)
    if run.returncode:
        raise CannotSearch(f"{repo} is not a git repository that can be read.")
    return run.stdout


def from_settings(path: Path) -> dict:
    """The secrets in the settings file, and an email address inside one of them, by name."""
    if not path.exists():
        raise CannotSearch(f"{path.name} is missing in {path.parent}, so the secrets in it cannot be searched.")
    settings, out = dotenv_values(path), {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name = line.partition("=")[0].strip().removeprefix("export ").strip()
        if name and not name.startswith("#") and name not in settings:
            raise CannotSearch(f"A line in {path.name} cannot be read (perhaps a quote mark is missing), so its secret cannot be searched.")
    for name, value in settings.items():
        if value and value.lower() not in ("true", "false") and any(w in name.upper() for w in SECRET_NAMES):
            out[name] = value
            for address in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", value):
                out[f"the email address in {name}"] = address
    return out


def from_aws() -> dict:
    import boto3
    try:
        c = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess")).get_credentials()
    except Exception as e:
        raise CannotSearch(f"The AWS key on this computer could not be read ({type(e).__name__}).") from None
    if not c:
        raise CannotSearch("There is no AWS key on this computer, so it cannot be searched.")
    return {"the AWS key id": c.access_key, "the AWS secret key": c.secret_key}


def forms(value: str) -> list:
    """The ways a value can stand in a file: plain, in UTF-16, escaped, and a number also with and without hyphens."""
    values = {value, value.replace("\\", "\\\\").replace('"', '\\"')}
    digits = re.sub(r"[\s-]", "", value)
    if digits.isdigit():
        values |= {digits, "-".join(digits[i:i + 4] for i in range(0, len(digits), 4))}
    return [f for v in values for f in (v.encode("utf-8"), v.encode("utf-16-le"), v.encode("utf-16-be"))]


def search(repo: Path, secrets: dict) -> tuple:
    """Where each secret was found, and what could not be searched."""
    if git(repo, "rev-parse", "--show-prefix").strip():
        raise CannotSearch(f"{repo} is not the top folder of its repository.")
    if git(repo, "rev-parse", "--is-shallow-repository").strip() == b"true":
        raise CannotSearch(f"{repo} does not hold its whole history. Clone it without --depth.")
    if git(repo, "status", "--porcelain").strip():
        raise CannotSearch(f"{repo} has files that are not committed yet. Commit them first, or they are not searched.")
    wanted = {k: forms(v) for k, v in secrets.items()}
    found = {k: set() for k in secrets}

    def look(place: str, data: bytes):
        for k, variants in wanted.items():
            if any(f in data for f in variants):
                hidden = any(f in place.encode() for other in wanted.values() for f in other)
                found[k].add("a file whose name holds a secret" if hidden else place)

    cat = subprocess.Popen(["git", "cat-file", "--batch"], cwd=repo, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for line in git(repo, "rev-list", "--objects", "--all").decode("utf-8", "replace").splitlines():
        oid, _, path = line.partition(" ")
        cat.stdin.write(oid.encode() + b"\n")
        cat.stdin.flush()
        head = cat.stdout.readline().split()
        data = cat.stdout.read(int(head[2]))
        cat.stdout.read(1)
        look(PLACES.get(head[1].decode(), path), data)
    cat.stdin.close()
    cat.wait()
    missed = []
    if git(repo, "remote").strip():
        try:
            run = subprocess.run(["gh", "pr", "list", "--state", "all", "--limit", "1000", "--json", "title,body,comments,reviews"], cwd=repo, capture_output=True)
        except FileNotFoundError:
            run = None
        if run is None or run.returncode:
            missed.append("pull requests")
        else:
            look("pull requests", run.stdout)
    return {k: sorted(v) for k, v in found.items()}, missed


def report(found: dict, missed=(), skipped=()) -> int:
    for name, places in found.items():
        print(f"FOUND in {', '.join(places[:5])}: {name}" if places else f"not found: {name}")
    for what in missed:
        print(f"NOT SEARCHED: {what}")
    for name in skipped:
        print(f"NOT SEARCHED, it is shorter than {MIN_LENGTH} characters: {name}")
    return 1 if any(found.values()) or missed or skipped else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", type=Path, default=ROOT, help="the git repository to search")
    ap.add_argument("--ask", action="store_true", help="also ask for the secrets that are only in AWS")
    args = ap.parse_args()
    try:
        secrets = {**from_settings(ROOT / ".env"), **from_aws()}
        unknown = []
        for name in ONLY_IN_AWS:
            value = getpass.getpass(f"Paste {name} (hidden, Enter to skip): ").strip() if args.ask else ""
            if value:
                secrets[name] = value
            else:
                unknown.append(name)
        skipped = [k for k, v in secrets.items() if len(v) < MIN_LENGTH]
        found, missed = search(args.repo, {k: v for k, v in secrets.items() if len(v) >= MIN_LENGTH})
    except CannotSearch as e:
        print(f"Nothing was searched. {e}")
        return 2
    return report(found, missed + unknown, skipped)


if __name__ == "__main__":
    sys.exit(main())
