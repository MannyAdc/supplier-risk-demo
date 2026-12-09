"""The hidden M8 questions, loaded only after the owner's unseal (specs/007-search-tuning/confirm.md).

A module of its own, because testset.py is frozen for the other sets. Like its loader, it refuses a file that
is sealed, missing, changed or the wrong size. Error messages name the check that failed, never the file's text.
The final test uses final(), which also needs the finished check of the answer keys (key-check.md).
"""
import hashlib
import json
from pathlib import Path

SEAL = "eval/test_set_m8_seal.json"
KEYS = "eval/m8_key_check.json"                         # written by scripts/m8_keys.py, with the SHA-256 of the corrections
FIXABLE = {"answer", "alternatives", "needs"}


class HiddenError(Exception):
    """The hidden questions cannot be used."""


def load(root) -> list[dict]:
    root = Path(root)
    seal = json.loads((root / SEAL).read_text(encoding="utf-8"))
    if seal.get("unsealed") is not True:
        raise HiddenError("the M8 questions are still sealed")
    path = root / seal["file"]
    if not path.exists():
        raise HiddenError("the M8 question file is missing")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != seal["sha256"]:
        raise HiddenError("the M8 question file was changed after the seal")
    rows = [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    if len(rows) != seal["total"]:
        raise HiddenError(f"the M8 question file has {len(rows)} questions, the seal says {seal['total']}")
    return [{**q, "qid": q["id"], "tickers": [q["ticker"]]} for q in rows]


def corrected(rows: list, fixes: dict) -> list[dict]:
    """The questions with corrected keys. One whose correction is null is left out, for every search version."""
    if set(fixes) - {r["id"] for r in rows}:
        raise HiddenError("a correction names an unknown question")
    if any(set(f) - FIXABLE for f in fixes.values() if f is not None):
        raise HiddenError("a correction may change the answer key only")
    return [{**r, **fixes.get(r["id"], {})} for r in rows if fixes.get(r["id"], {}) is not None]


def once(rows: list) -> list[dict]:
    """Questions with the same passages count once: the first one is kept (confirm.md, "What counts as found")."""
    seen: dict = {}
    for r in rows:
        seen.setdefault(frozenset((p["accession"], p["phrase"]) for fact in r["needs"] for p in fact), r)
    return list(seen.values())


def final(root) -> list[dict]:
    root = Path(root)
    if not (root / KEYS).exists():
        raise HiddenError("the answer keys are not checked yet (key-check.md)")
    record = json.loads((root / KEYS).read_text(encoding="utf-8"))
    data = (root / record["file"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise HiddenError("the corrections were changed after the key check")
    return once(corrected(load(root), json.loads(data)))
