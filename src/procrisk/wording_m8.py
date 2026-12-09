"""The wording sources of the M8 check (M8 step 1). A module of its own, because wording_overlap.py is
frozen for M5 to M7. It adds the M8 plan folder and the open M8 questions to M7's sources, and leaves out
the M8 sealed folder. The open questions count from the start, also before they are committed, so the check
cannot pass before the seal and fail after it (PR #169 review, finding 6)."""
from pathlib import Path

from . import wording_overlap as wo

SEALED_M8 = "eval/sealed_m8/"
OPEN_M8 = "eval/questions_m8_tune.jsonl"
M8_SPEC_DIRS = wo.M7_SPEC_DIRS + ("specs/007-search-tuning",)


def sources(root) -> dict:
    """Every wording the building session has seen, with its source paths (git-ignored sealed folders stay out)."""
    root = Path(root)
    sets = (wo.M5_SET, wo.M6_SET) + ((OPEN_M8,) if (root / OPEN_M8).is_file() else ())
    return wo._sources(root, M8_SPEC_DIRS, wo.M7_REQUIRED, sets, SEALED_M8)
