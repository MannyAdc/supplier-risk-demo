"""embed.no_retry_config: one attempt per call, and a read timeout long enough for slow evenings.

On 25 Nov 2026 the test-set Level 1 run stopped twice on the 30-second read timeout, while
Bedrock answered about 3 times slower than that morning (D31). The timeout is now 120 seconds.
It is still one attempt, so the first error stops a run (AGENTS.md rule 6).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import embed  # noqa: E402


def test_one_attempt_only():
    assert embed.no_retry_config().retries == {"total_max_attempts": 1, "mode": "standard"}


def test_read_timeout_is_120_seconds():
    assert embed.no_retry_config().read_timeout == 120
