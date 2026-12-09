"""The wording check for the M5 sealed set (specs/004-ai-router research R7).

The building session has seen the example wordings in the M5 plan, and later in the AI
router's prompt. A sealed question that is a copy or a light rewording of one of them would
not be a fair test of the AI router. This module finds such questions and reports only counts,
so the sealed questions are never printed.

A question counts as close to an example question when either of these holds:
- the characters are fairly similar (score at or above NEAR) and at least half of the content
  words are shared, which catches a copy, a changed word ending and a swapped word ("discuss"
  for "mention")
- every content word of the example (at least three) is in the question, which catches a
  reworded question built around the example
Content words leave out common small words, and a final "s" is dropped, so "tariff" and
"tariffs" match. The character score alone is not enough: a short question on another topic
scored 0.81 against an example [tested, PR #117 fixes].
A quoted phrase that is not a whole question (for example a fragment of wording) counts as
close when it appears inside the question.

The same natural shape on another topic is not close. Flagging it would push the writer away
from ordinary wordings, which would be unfair to the keyword router (PR #117 review).
"""
import ast
import json
import os
import re
import subprocess
from difflib import SequenceMatcher
from pathlib import Path

QUOTED = re.compile(r'"([^"\n]{3,300})"')
NEAR = 0.7          # character similarity needed, together with SHARED
SHARED = 0.5        # share of content words (of both together) needed, together with NEAR
MIN_WORDS = 3       # fewest words for a quoted phrase, and for the all-words rule
STOP = set("a an and any are as at be by did do does for from had has have how in is it its of on or "
           "that the their them these this those to was were what which who whose with".split())


def plan_files(root: Path) -> list[Path]:
    """Every Markdown file of the M5 plan."""
    return sorted((Path(root) / "specs" / "004-ai-router").rglob("*.md"))


def example_files(root: Path) -> list[Path]:
    """The plan files, then the AI router's prompt file once it exists (task S3)."""
    files = plan_files(root)
    prompt = Path(root) / "src" / "procrisk" / "agent" / "ai_router.py"
    return files + [prompt] if prompt.exists() else files


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", text.casefold()).split())


def _content(text: str) -> set[str]:
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in _norm(text).split() if w not in STOP}


def example_wordings(paths) -> list[str]:
    """Every quoted text of at least three words: whole questions (ending with "?") and phrases."""
    found = []
    for p in paths:
        for q in QUOTED.findall(Path(p).read_text(encoding="utf-8")):
            if len(_norm(q).split()) >= MIN_WORDS:
                found.append(q)
    return found


def is_close(question: str, example: str) -> bool:
    q, e = _norm(question), _norm(example)
    if not example.rstrip().endswith("?"):               # a phrase: close when it is inside the question
        return f" {e} " in f" {q} "
    ratio = SequenceMatcher(None, q, e).ratio()
    cq, ce = _content(question), _content(example)
    if ratio >= NEAR and cq and ce and len(cq & ce) / len(cq | ce) >= SHARED:
        return True
    return len(ce) >= MIN_WORDS and ce <= cq


def close_matches(questions, examples) -> int:
    """How many questions are close to at least one example."""
    return sum(1 for q in questions if any(is_close(q, e) for e in examples))


# ---- M6 (specs/005-level3-search research R6) ----
# The M6 check compares each sealed question with every wording the building session has seen:
# - every quoted whole question (ending with "?") in any tracked text file
# - the question field of every tracked JSON lines file
# - the git-ignored M5 set, read by name
# - the question templates in questions.py, up to their last "?"
# - quoted phrases of at least PHRASE_WORDS content words in the M5 and M6 specs and the router prompt.
#   Shorter phrases are ordinary shapes that the writer is asked to use, so they are left out
#   (PR #142 review).
# Every required source must exist, so the writer's run cannot pass because one is absent.
# An error carries a fixed message with a file name, a line number and a field, never text.

M6_SPEC_DIRS = ("specs/004-ai-router", "specs/005-level3-search")
ROUTER_PROMPT = "src/procrisk/agent/ai_router.py"
# M6, at the freeze (research R6, task T10): the Level 4 router prompt is a required source. Its
# example questions are quoted whole questions, read like those of every tracked file. Its other
# quoted text is pieces of Python lines and log strings, not wordings, so it is not read as phrases
# (PR #155 review, findings 3 and 7).
ROUTER4_PROMPT = "src/procrisk/agent/router4.py"
TEMPLATES = "src/procrisk/questions.py"
M5_SET = "eval/sealed_m5/questions_m5.jsonl"
M6_REQUIRED = ("eval/sealed/questions_test.jsonl", "eval/questions_draft.jsonl",
               "eval/questions_handmade.jsonl", M5_SET, TEMPLATES, ROUTER_PROMPT, ROUTER4_PROMPT)
SEALED_M6 = "eval/sealed_m6/"
PHRASE_WORDS = 5


class CheckError(Exception):
    """A failure of the M6 check. Its message never holds question text."""


def _cut(text: str) -> str:
    """A whole question: the text up to its last "?", or with "?" added when it has none."""
    t = re.sub(r"\s+\?", "?", " ".join(text.split()))
    i = t.rfind("?")
    return t[:i + 1] if i != -1 else t + "?"


def _json_lines(path) -> list[tuple[int, dict]]:
    """(line number, record) for every line. A bad line raises with its number only."""
    out = []
    name = Path(path).name
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            raise CheckError(f"{name} line {n}: not valid JSON") from None
        if not isinstance(rec, dict):
            raise CheckError(f"{name} line {n}: not a JSON object")
        out.append((n, rec))
    return out


def load_records(path) -> list[dict]:
    """The sealed questions, each with a text `id` and `question`, checked without printing text."""
    records = []
    for n, rec in _json_lines(path):
        for field in ("id", "question"):
            if not isinstance(rec.get(field), str):
                raise CheckError(f"{Path(path).name} line {n}: no {field}")
        records.append(rec)
    return records


def set_questions(path, required: bool = True) -> list[str]:
    """The question of every line of a question set, as a whole question.

    In a required set every line must have one. In other tracked files, lines without one are skipped.
    """
    found = []
    for n, rec in _json_lines(path):
        q = rec.get("question")
        if isinstance(q, str):
            found.append(_cut(q))
        elif required:
            raise CheckError(f"{Path(path).name} line {n}: no question")
    return found


def template_wordings(path) -> list[str]:
    """The fixed words of every question template in a Python file, up to the last "?".

    Only f-strings count, because every template is one. Their placeholders are dropped and the
    fixed parts are kept together, so a question built on the template is close to it. Plain
    strings with "?" in questions.py are patterns and notes, not templates (PR #142 review).
    """
    found = []
    for node in ast.walk(ast.parse(Path(path).read_text(encoding="utf-8"))):
        if isinstance(node, ast.JoinedStr):
            text = "".join(v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str))
            if "?" in text:
                found.append(_cut(text))
    return found


def tracked_files(root: Path, exclude: str = SEALED_M6) -> list[Path]:
    """The files git tracks under `root`, without the sealed folder being checked (M6's by default)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, env=env, check=True,
                         capture_output=True).stdout.decode("utf-8")
    return [Path(root) / rel for rel in out.split("\0") if rel and not rel.startswith(exclude)]


def _text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return None          # an image or another binary file


def m6_sources(root: Path) -> dict:
    """Every wording the building session has seen, for the M6 check (research R6), with the
    sources it came from: each wording maps to the repository paths that hold it, in order."""
    return _sources(Path(root), M6_SPEC_DIRS, M6_REQUIRED, (M5_SET,), SEALED_M6)


def _sources(root: Path, spec_dirs, required, sets, exclude) -> dict:
    """The sources of a wording check: quoted questions in every tracked file except the folder being
    checked, the questions of tracked JSON lines files, the git-ignored `sets` read by name, the
    question templates, and long phrases in the spec folders and the router prompt."""
    for d in spec_dirs:
        if not any((root / d).rglob("*.md")):
            raise CheckError(f"no Markdown file in {d}")
    for rel in required:
        if not (root / rel).is_file():
            raise FileNotFoundError(f"missing source: {rel}")
    found: dict = {}

    def add(wordings, source):
        for w in wordings:
            found.setdefault(w, [])
            if source not in found[w]:
                found[w].append(source)

    def rel(path):
        return Path(path).relative_to(root).as_posix()
    for path in tracked_files(root, exclude):
        text = _text(path)
        if text is None:
            continue
        add([_cut(q) for q in QUOTED.findall(text)
             if q.rstrip().endswith("?") and len(_norm(q).split()) >= MIN_WORDS], rel(path))
        if path.suffix == ".jsonl":
            add(set_questions(path, required=False), rel(path))
    for s in sets:
        add(set_questions(root / s), s)
    add(template_wordings(root / TEMPLATES), TEMPLATES)
    spec_files = sorted(p for d in spec_dirs for p in (root / d).rglob("*.md")) + [root / ROUTER_PROMPT]
    for path in spec_files:
        add([p for p in example_wordings([path])
             if not p.rstrip().endswith("?") and len(_content(p)) >= PHRASE_WORDS], rel(path))
    return found


def m6_examples(root: Path) -> list[str]:
    """Every wording the building session has seen, for the M6 check (research R6)."""
    return list(m6_sources(root))


# ---- M7 (specs/006-judge-fix/plan.md, task 4) ----
# M6's sources, plus two the building session has seen since: the M6 set (unsealed, D86, git-ignored,
# read by name) and the M7 plan folder. The M7 sealed folder is left out of the tracked files.
M6_SET = "eval/sealed_m6/questions_m6.jsonl"
M7_SPEC_DIRS = M6_SPEC_DIRS + ("specs/006-judge-fix",)
M7_REQUIRED = M6_REQUIRED + (M6_SET,)
SEALED_M7 = "eval/sealed_m7/"


def m7_sources(root: Path) -> dict:
    """Every wording the building session has seen, for the M7 check, with its source paths."""
    return _sources(Path(root), M7_SPEC_DIRS, M7_REQUIRED, (M5_SET, M6_SET), SEALED_M7)


def m7_examples(root: Path) -> list[str]:
    return list(m7_sources(root))


def close_ids(records, examples) -> list[str]:
    """The IDs of the questions close to at least one example. Never the question text."""
    return [r["id"] for r in records if any(is_close(r["question"], e) for e in examples)]


def close_sources(records, sources: dict) -> dict:
    """id -> the sorted source paths of every wording the question is close to. Only the IDs of close
    questions appear, and paths are file names, never sealed text (PR #155 review, finding 2)."""
    out = {}
    for r in records:
        hits = sorted({s for w, srcs in sources.items() if is_close(r["question"], w) for s in srcs})
        if hits:
            out[r["id"]] = hits
    return out


def report(questions, examples) -> str:
    """Counts only, never the text of a question."""
    n = close_matches(questions, examples)
    return f"wording check: {n} of {len(questions)} questions close to an example ({'pass' if n == 0 else 'fail'})"
