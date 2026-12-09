"""Run Level 2 or Level 3 on the M6 set with the frozen run script. COSTS MONEY (M6 task T8).

Usage:
    python scripts/run_answers_m6.py --level 2 --m6-set --dry-run
    python scripts/run_answers_m6.py --level 3 --router ai --m6-set --dry-run
    python scripts/run_answers_m6.py --level 3 --router ai --m6-set --confirm-cost

scripts/run_answers.py runs Level 2 and Level 3. It is frozen, and eval/level3_freeze.json records each
change. Since M8 (D110) it sends more text for a question about exactly one company, so a new run does not
repeat the M6 baselines. It knows --test-set and --m5-set only. This wrapper adds --m6-set to its argument
parser and then runs its own main, unchanged. The loader (src/procrisk/testset.py) does the rest: the seal
check, the field names, and log names that end in _m6.

It takes the same arguments as run_answers.py, and --m6-set is required. --max-calls defaults to
1488 here (48 questions at the AI router's worst case of 31 calls each), because run_answers.py's
default of 150 would stop a Level 3 run partway. AGENTS.md rule 6 applies: --confirm-cost only after
the owner's yes on the dry-run cost. One attempt per call, as there.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import run_answers  # noqa: E402
from procrisk.agent.budget import CALL_CAPS, ROUTER_CALL_CAP  # noqa: E402

_frozen_parser = run_answers.build_parser
MAX_CALLS_M6 = 48 * (CALL_CAPS["many"] + ROUTER_CALL_CAP)     # 1488: the set at the worst case


def build_parser():
    """run_answers.py's own parser, with --m6-set added to its group of set flags, and a --max-calls
    default that fits the M6 set."""
    ap = _frozen_parser()
    group = next(g for g in ap._mutually_exclusive_groups
                 if {"--test-set", "--m5-set"} <= {s for a in g._group_actions for s in a.option_strings})
    group.add_argument("--m6-set", action="store_true", help="the unsealed M6 set, checked against its seal")
    ap.set_defaults(max_calls=MAX_CALLS_M6)
    return ap


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if "--m6-set" not in argv:
        print("Stopped: this wrapper runs the M6 set only. Give --m6-set, or use scripts/run_answers.py.",
              file=sys.stderr)
        return 2
    run_answers.build_parser = build_parser     # run_answers.main looks the name up when it runs
    old_argv = sys.argv
    sys.argv = [str(ROOT / "scripts" / "run_answers.py")] + argv
    try:
        return run_answers.main()
    finally:
        sys.argv = old_argv
        run_answers.build_parser = _frozen_parser


if __name__ == "__main__":
    sys.exit(main())
