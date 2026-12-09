"""The sealed test sets, loaded only after the unseal (M2 task T020, specs/001 research R9 step 5;
M5 task S7a, specs/004-ai-router plan.md).

A set is named by the value the scripts call `test_set`:
- False: the 148 development questions (not sealed)
- True: the M2 test set, eval/test_set_seal.json
- "m5": the M5 natural-wording set, eval/test_set_m5_seal.json
- "m6": the M6 set, eval/test_set_m6_seal.json (M6 task T8). It keeps the M5 field names.
- "m7": the M7 set, eval/test_set_m7_seal.json (M7 task 4). It keeps the M5 field names too.

load(root, which) reads the set's seal record and refuses unless "unsealed" is true, the file it
names exists, its SHA-256 matches the seal, and it holds the sealed number of questions. Error
messages name the check that failed. They never quote the file.

The M5 file keeps its own field names (specs/004-ai-router/data-model.md). The loader adds the
names the scripts read, and keeps the originals: id to qid, kind to qtype, expected_tickers to
tickers, expected_fiscal_years to fiscal_years. Nothing on disk changes.
"""
import hashlib
import json
from pathlib import Path

SEALS = {True: "eval/test_set_seal.json", "m5": "eval/test_set_m5_seal.json", "m6": "eval/test_set_m6_seal.json",
         "m7": "eval/test_set_m7_seal.json"}
SUFFIX = {True: "_test", "m5": "_m5", "m6": "_m6", "m7": "_m7"}
FLAG = {True: "--test-set", "m5": "--m5-set", "m6": "--m6-set", "m7": "--m7-set"}
M5_NAMES = {"id": "qid", "kind": "qtype", "expected_tickers": "tickers", "expected_fiscal_years": "fiscal_years"}
RENAMED = ("m5", "m6", "m7")      # the sets that keep the M5 field names


class SealError(Exception):
    """The test file cannot be used: still sealed, missing, changed, or the wrong size."""


def which(args) -> bool | str:
    """The set a script's flags ask for: "m7" for --m7-set, "m6" for --m6-set, "m5" for --m5-set, True
    for --test-set, else False."""
    if getattr(args, "m7_set", False):
        return "m7"
    if getattr(args, "m6_set", False):
        return "m6"
    return "m5" if getattr(args, "m5_set", False) else bool(getattr(args, "test_set", False))


def load(root: Path, which: bool | str = True) -> list[dict]:
    seal_name = SEALS[which]
    seal = json.loads((root / seal_name).read_text(encoding="utf-8"))
    if seal.get("unsealed") is not True:
        raise SealError(f"the test set is still sealed ({seal_name})")
    path = root / seal["file"]
    if not path.exists():
        raise SealError(f"the test file is missing: {seal['file']}")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != seal["sha256"]:
        raise SealError("the test file's SHA-256 does not match the seal, so it was changed. Refusing to run.")
    questions = [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    if len(questions) != seal["total"]:
        raise SealError(f"the test file has {len(questions)} questions, the seal says {seal['total']}")
    if which in RENAMED:
        questions =[{**q, **{new: q[old] for old, new in M5_NAMES.items() if old in q and new not in q}}
                     for q in questions]
    return questions


def _suffix_of(log_path) -> bool | str:
    name = Path(log_path).name
    for set_name, suffix in SUFFIX.items():
        if name.endswith(f"{suffix}.jsonl"):
            return set_name
    return False


def log_mismatch(log_path, test_set: bool | str) -> str | None:
    """A problem text when a run log's name and the set flag disagree, else None.

    run_answers.py ends test-set log names in _test.jsonl and M5 log names in _m5.jsonl, and the M6
    runs end in _m6.jsonl. The log records hold no other marker.
    """
    name = Path(log_path).name
    has = _suffix_of(log_path)
    if has == test_set:
        return None
    if has and has != test_set:
        return f"{name} is a log of another set (its name ends in {SUFFIX[has]}.jsonl): add {FLAG[has]}"
    return f"{FLAG[test_set]} was given, but {name} does not end in {SUFFIX[test_set]}.jsonl"


SEALED_FOLDERS = ("eval/sealed", "eval/sealed_m5", "eval/sealed_m6", "eval/sealed_m7")


def load_question_file(path, root: Path) -> list[dict]:
    """Development questions from a JSON lines file (M6 task T9, D83).

    A path inside a sealed folder is refused before anything is read, because only the seal check
    above may open those (PR #153 review). Each line needs a qid, a qtype and a non-blank question,
    and no qid may repeat. Errors name the file and the line, never the text.
    """
    resolved = Path(path).resolve()
    for folder in SEALED_FOLDERS:
        if resolved.is_relative_to((Path(root) / folder).resolve()):
            raise ValueError(f"{path} is in a sealed folder ({folder}). Use the set's own flag.")
    out, seen = [], set()
    for n, line in enumerate(resolved.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        q = json.loads(line)
        for field in ("qid", "qtype", "question"):
            if type(q.get(field)) is not str or not q[field].strip():
                raise ValueError(f"{path}, line {n}: no {field}")
        if q["qid"] in seen:
            raise ValueError(f"{path}, line {n}: qid {q['qid']} is repeated")
        seen.add(q["qid"])
        out.append(q)
    return out


def questions(test_set: bool | str, root: Path) -> list[dict]:
    """A sealed set through load(), or the 148 development questions."""
    if test_set:
        return load(root, test_set)
    with open(root / "eval" / "questions_draft.jsonl", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
