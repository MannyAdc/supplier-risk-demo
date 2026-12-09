"""The one check of the "m7" section of eval/level3_freeze.json, shared by every freeze test.

M7 and M8 step 6 change a frozen file only through that section (specs/006-judge-fix/plan.md). Each changed file
has a chain of steps: the first step's "from" is the file's frozen hash, each later "from" is the
previous "to", the last "to" is the file's current hash, and every step names its task and reason.
So a file can change more than once without losing an earlier step, and nothing frozen changes
unrecorded. The M2, M5 and M6 sections are never rewritten.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FREEZE = ROOT / "eval" / "level3_freeze.json"


def lf_sha256(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def m7_changes() -> dict:
    return json.loads(FREEZE.read_text(encoding="utf-8")).get("m7", {}).get("changed", {})


def chain_problem(path: str, frozen_hash: str, changes: dict | None = None, current: str | None = None):
    """None when the file's m7 chain runs from its frozen hash to its current hash, else the reason."""
    steps = (m7_changes() if changes is None else changes).get(path)
    if not isinstance(steps, list) or not steps:
        return "no m7 chain"
    prev = frozen_hash
    for n, s in enumerate(steps, 1):
        if s.get("from") != prev:
            return f"step {n} does not start where the chain stands"
        if not (s.get("to") and s.get("task") and s.get("reason")):
            return f"step {n} lacks its new hash, task or reason"
        prev = s["to"]
    now = lf_sha256(path) if current is None else current
    return None if prev == now else "the chain does not end at the current hash"


def recorded(path: str, frozen_hash: str) -> bool:
    return chain_problem(path, frozen_hash) is None


def all_frozen() -> dict:
    """Every frozen file and its hash, from the M2, M5 and M6 sections. A file in more than one
    section has the same hash in each (the older freeze tests hold that)."""
    f = json.loads(FREEZE.read_text(encoding="utf-8"))
    return {**f["files"], **f.get("m5", {}).get("files", {}), **f.get("m6", {}).get("files", {})}


def m7_problems() -> list[str]:
    """Every m7 entry must name a frozen file and hold a whole chain."""
    frozen = all_frozen()
    out = []
    for path in m7_changes():
        if path not in frozen:
            out.append(f"{path}: not a frozen file")
        elif (why := chain_problem(path, frozen[path])) is not None:
            out.append(f"{path}: {why}")
    return out
