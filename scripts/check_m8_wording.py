"""Are any of the new M8 questions close to a wording the building session has seen? No model call.

Usage (the separate writer session, then the owner):
    set M8_OVERLAP_QUESTIONS to the file, then: python scripts/check_m8_wording.py

It prints counts, the IDs of close questions and the files they are close to, never a question's text.
M8_OVERLAP_ROOT is set only by the tests. Exit code 0 when no question is close.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import wording_m8, wording_overlap as wo  # noqa: E402


def main() -> int:
    path = os.environ.get("M8_OVERLAP_QUESTIONS")
    if not path:
        print("Set M8_OVERLAP_QUESTIONS to the question file.", file=sys.stderr)
        return 2
    try:
        records = wo.load_records(path)
        found = wording_m8.sources(os.environ.get("M8_OVERLAP_ROOT") or ROOT)
    except (wo.CheckError, FileNotFoundError) as e:
        print(f"wording check: fail ({e})")                   # fixed messages, no text from the set
        return 1
    except Exception as e:                                    # its name only
        print(f"wording check: fail ({type(e).__name__})")
        return 1
    ids = wo.close_ids(records, list(found))
    print(wo.report([r["question"] for r in records], list(found)))
    for qid, files in wo.close_sources(records, found).items():
        print(f"{qid}: {', '.join(files)}")
    return 1 if ids else 0


if __name__ == "__main__":
    sys.exit(main())
