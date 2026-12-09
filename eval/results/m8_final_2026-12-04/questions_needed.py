"""How many questions a later test needs, so that a real difference between two searches shows. Free: only arithmetic.

Usage:
    python eval/results/m8_final_2026-12-04/questions_needed.py > eval/results/m8_final_2026-12-04/questions_needed.txt

One search finds the needed text for some share of questions that the other misses, and never misses one that the other
finds. "Shows" means an exact McNemar p below 0.05, which needs at least 6 such questions. With losses, a test needs more.
"""
from math import comb

WINS = next(w for w in range(1, 20) if 2 * 0.5 ** w < 0.05)


def chance(n: int, share: float) -> float:
    """The chance of at least WINS questions out of n."""
    return 1 - sum(comb(n, k) * share ** k * (1 - share) ** (n - k) for k in range(WINS))


def needed(share: float, wanted: float = 0.8) -> int:
    return next(n for n in range(WINS, 5000) if chance(n, share) >= wanted)


if __name__ == "__main__":
    print(f"at least {WINS} questions won and none lost: p below 0.05")
    for label, won, asked in (("as on the 88 older questions", 7, 88), ("as on the 40 hidden questions", 1, 40)):
        print(f"{label} ({won} won of {asked}): {needed(won / asked)} questions for an 80% chance, "
              f"and {100 * chance(40, won / asked):.0f}% with 40 questions")
