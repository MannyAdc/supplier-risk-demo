"""Check a pull request's text, and with --git its commits (AGENTS.md, "What a pull request must be").

The text must hold the sections Problem, Evidence, Change, Tests and Limits, each once, as an exact
"## Name" heading (any case), with real content under it. Headings and text inside fenced code blocks
or HTML comments do not count, and a "###" subheading stays inside its section. The Tests section
must name the red commit (a commit SHA) and say "failed", or say "No new behaviour".

With --git (the workflow), the commits back the words:
- a named red commit must be in the pull request (base..head) and change only files under tests/
- "No new behaviour" fails when the pull request changes src/ or a .py file under scripts/

A pull request that is not a draft (PR_DRAFT is "false", or --ready) also needs a section Audits, with
one line for each audit by a fresh reviewer, for example "- Audit 2 (abc1234): 0 mistakes". The last
two must find no mistake in the final version: after the commit they name, only merges may follow.
The loop goes on however many rounds that takes (the owner, 8 Dec 2026). A line "- Left for the owner: ..."
may name a point for the owner, but it does not end the loop. The section holds no other line, so that no audit is skipped. The check reads what the text says. It cannot see whether the audits really ran, or what a merge changed.

The workflow .github/workflows/pr-text.yml passes the text in PR_BODY and the SHAs in BASE_SHA and
HEAD_SHA, never inside the script, as GitHub's security hardening guide asks for untrusted input.
Locally:
    python scripts/check_pr_body.py body.md
    python scripts/check_pr_body.py body.md --git --base origin/main --head HEAD
    python scripts/check_pr_body.py body.md --ready --base origin/main --head HEAD    # before "gh pr ready"
Exit code 0 when everything passes, 1 with one line per problem. Standard library only.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

SECTIONS = ("Problem", "Evidence", "Change", "Tests", "Limits")
HEADING = re.compile(r"^##[ \t]+(.+?)[ \t#]*$", re.M)   # exactly two hashes: "###" does not match
SHA = re.compile(r"\b[0-9a-f]{7,40}\b")
FAILED = re.compile(r"\bfailed\b", re.I)
NO_NEW = re.compile(r"\bno new behaviou?r\b", re.I)
# The lines that the section Audits may hold. A clean audit says nothing more, so that an open mistake cannot hide behind it.
AUDIT = re.compile(r"[-*] Audit \d+ \(([0-9a-f]{7,40})\): (?:(0|no) mistakes\.?|[1-9]\d* mistakes?\b.*)", re.I)
LEFT = re.compile(r"[-*] Left for the owner: \S.*", re.I)
FOOTER = re.compile(r"\S* ?Generated with .*")
CLEAN_AUDITS = 2
AUDITS_HELP = (f"A ready pull request needs a section ## Audits whose last {CLEAN_AUDITS} audits found 0 mistakes in the final version, "
               f"each as \"- Audit 2 (abc1234): 0 mistakes\", however many rounds that takes")
TESTS_HELP = ("Section ## Tests must name the red commit (its SHA) and say how its test \"failed\" "
              "before the change, or say \"No new behaviour\"")


def strip_noise(text: str) -> str:
    """The text without fenced code blocks and HTML comments. An unclosed comment runs to the end.
    Linear in the text's length."""
    kept, fenced = [], False
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if not fenced:
            kept.append(line)
    text, out, i = "\n".join(kept), [], 0
    while True:
        j = text.find("<!--", i)
        if j < 0:
            out.append(text[i:])
            break
        out.append(text[i:j])
        k = text.find("-->", j + 4)
        if k < 0:
            break
        i = k + 3
    return "".join(out)


def sections(text: str) -> dict:
    """{lowercase heading: [content, ...]} for every "##" heading, in order."""
    clean = strip_noise(text)
    marks = list(HEADING.finditer(clean))
    out: dict = {}
    for n, m in enumerate(marks):
        end = marks[n + 1].start() if n + 1 < len(marks) else len(clean)
        out.setdefault(m.group(1).strip().lower(), []).append(clean[m.end():end].strip())
    return out


def tests_claim(text) -> tuple:
    """("red", [shas]) when Tests names a commit and says "failed", ("none", []) for "No new
    behaviour", else ("", [])."""
    body = " ".join(sections(text or "").get("tests", []))
    shas = SHA.findall(body)
    if shas and FAILED.search(body):
        return "red", shas
    if NO_NEW.search(body):
        return "none", []
    return "", []


def problems(text) -> list[str]:
    """Problems in the text alone. An empty list means the text passes."""
    if not text or not text.strip():
        return ["The pull request has no text. Fill in .github/pull_request_template.md."]
    found = sections(text)
    out = []
    for s in SECTIONS:
        bodies = found.get(s.lower())
        if bodies is None:
            near = [h for h in found if h.startswith(s.lower())]
            hint = f" (the heading must be exactly '## {s}', not '## {near[0]}')" if near else ""
            out.append(f"Missing section: ## {s}{hint}")
        elif len(bodies) > 1:
            out.append(f"Section ## {s} appears twice")
        elif not bodies[0]:
            out.append(f"Section ## {s} is empty")
    if found.get("tests") and any(found["tests"]) and not tests_claim(text)[0]:
        out.append(TESTS_HELP)
    return out


def _git(cwd, *args) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def _is_code(path: str) -> bool:
    return path.startswith("src/") or (path.startswith("scripts/") and path.endswith(".py"))


def git_problems(text, base: str, head: str, cwd=None) -> list[str]:
    """Problems found by comparing the Tests claim with the commits of base..head."""
    kind, shas = tests_claim(text)
    if kind == "red":
        commits = set(_git(cwd, "rev-list", f"{base}..{head}").split())
        for short in shas:
            try:
                full = _git(cwd, "rev-parse", "--verify", "--quiet", f"{short}^{{commit}}").strip()
            except subprocess.CalledProcessError:
                continue
            files = _git(cwd, "diff-tree", "--no-commit-id", "--name-only", "-r", full).split()
            if full in commits and files and all(f.startswith("tests/") for f in files):
                return []
        return ["No commit named in ## Tests is a commit of this pull request that changes only tests/"]
    if kind == "none":
        changed = _git(cwd, "diff", "--name-only", f"{base}...{head}").split()
        code = [f for f in changed if _is_code(f)]
        if code:
            return [f"## Tests says \"No new behaviour\", but the pull request changes code: {', '.join(code)}"]
    return []


def _is_final(sha: str, base: str, head: str, cwd) -> bool:
    """Did only merges follow this commit in the pull request?"""
    try:
        full = _git(cwd, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}").strip()
        _git(cwd, "merge-base", "--is-ancestor", full, head)
    except subprocess.CalledProcessError:
        return False
    return not _git(cwd, "rev-list", "--no-merges", f"{full}..{head}", f"^{base}").split()


def audit_problems(text, base: str, head: str, cwd=None) -> list[str]:
    """Is the audit loop finished? The last two audits found no mistake in the final version. There is no round limit."""
    lines = [x.strip() for x in "\n".join(sections(text or "").get("audits", [])).split("\n") if x.strip()]
    unread = [x for x in lines if not any(form.fullmatch(x) for form in (AUDIT, LEFT, FOOTER))]
    if unread:
        return [f"Section ## Audits has a line in another form than \"- Audit 2 (abc1234): 0 mistakes\" or \"... 3 mistakes, fixed\": {x}" for x in unread]
    audits = [(m.group(1), bool(m.group(2))) for m in map(AUDIT.fullmatch, lines) if m]
    last = audits[-CLEAN_AUDITS:]
    if len(last) == CLEAN_AUDITS and all(clean and _is_final(sha, base, head, cwd) for sha, clean in last):
        return []
    return [AUDITS_HELP]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?", help="the text in a file (default: the PR_BODY environment variable)")
    ap.add_argument("--git", action="store_true", help="also check the commits of base..head")
    ap.add_argument("--ready", action="store_true", help="as --git, and also check the audit loop, as for a pull request that is not a draft")
    ap.add_argument("--base", default=os.environ.get("BASE_SHA"))
    ap.add_argument("--head", default=os.environ.get("HEAD_SHA"))
    args = ap.parse_args(sys.argv[1:] if argv is None else argv)
    args.git = args.git or args.ready
    if hasattr(sys.stdout, "reconfigure"):                   # a message may repeat a character that the console cannot show
        sys.stdout.reconfigure(errors="backslashreplace")
    text = Path(args.file).read_text(encoding="utf-8-sig") if args.file else os.environ.get("PR_BODY")
    found = problems(text)
    if args.git and not found:
        if not (args.base and args.head):
            found = ["--git needs the base and head commits (BASE_SHA and HEAD_SHA)"]
        else:
            found = git_problems(text, args.base, args.head)
            if args.ready or os.environ.get("PR_DRAFT") == "false":
                found += audit_problems(text, args.base, args.head)
    for p in found:
        print(p)
    if not found:
        print("The pull request text has every section" + (", and the commits back it." if args.git else "."))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
