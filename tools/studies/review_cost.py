"""Standard-speed estimates separate from measured account usage."""
from math import isfinite

from lts_research.config import check
from lts_research.ledger import Usage, count
from lts_research.research.telemetry import summarize

# https://learn.chatgpt.com/docs/pricing#token-rates
RATE_CARD = "codex-standard-2026-12-18"
# Tenths of a credit per million tokens, to keep all sums integral.
RATES = {"gpt-6.2-sol": (500, 25, 2500), "gpt-6.3-astra": (2000, 100, 10000)}


def estimate(rows):
    """Charge cached input once. Reasoning already belongs to output."""
    total = 0
    for row in rows:
        rate = RATES.get(row.get("model"))
        counts = Usage(*(row.get(k) for k in ("input", "cached", "output"))).totals()
        if not rate or counts is None:
            return None
        total += sum(n*r for n, r in zip(counts, rate))
    return total / 10_000_000 if rows else None


def efficiency(rows, correct, weekly_drop=None, awarded_points=None):
    """Only supply reconciled weekly deltas and verified, deduplicated LTS points."""
    count(correct)
    if weekly_drop is not None:
        check(count(weekly_drop) <= 100, "Invalid weekly drop.")
    if awarded_points is not None:
        check(type(awarded_points) in (float, int) and isfinite(awarded_points)
              and awarded_points >= 0, "Invalid points.")
    totals = summarize(rows)
    for row in rows:
        if row.get("durationMs") is not None:
            count(row["durationMs"])
        if all(row.get(k) is not None for k in ("input", "cached", "output", "net")):
            check(count(row["net"]) == row["input"]-row["cached"]+row["output"], "Net mismatch.")
    cost = estimate(rows)
    ms, net = totals["durationMs"], totals["net"]
    return dict(**totals, correct=correct, rateCard=RATE_CARD, estimatedCredits=cost,
                netPerCorrect=net/correct if correct and net is not None else None,
                creditsPerCorrect=cost/correct if correct and cost is not None else None,
                correctPerHour=correct*3_600_000/ms if ms else None,
                observedWeeklyDrop=weekly_drop,
                correctPerObservedPoint=correct/weekly_drop if weekly_drop else None,
                awardedPoints=awarded_points,
                pointsPerObservedPoint=(awarded_points/weekly_drop
                                        if weekly_drop and awarded_points is not None else None))
