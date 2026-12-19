"""Synthetic, opt-in Codex experiment. Default operation only prints a plan."""
import argparse
from pathlib import Path
from random import Random
from secrets import token_hex
from time import monotonic

from .config import check
from .ledger import canonical, count, digest
from .telemetry import delta, summarize

MODELS = ("gpt-6.3-astra", "gpt-6.2-sol")
ARMS = {
    "A": ("high", "high", "high"),
    "B": ("high", "medium", "high"),
    "C": ("medium", "high", "max"),
    "D": ("max", "medium", "low"),
    "E": ("high", "high", "high"),
    "F": ("high", "medium", "high"),
    "G": ("high", "medium", None),
}
CAP = 60_000
REVIEW_CAP = 100_000
HEADROOM = 15_000
INSTRUCTIONS = ("Synthetic arithmetic check. No tools, delegation or external actions. "
                "Return exactly the marker from this thread or NONE if absent, "
                "a single space and the requested integer. No explanation.")
TABLE = "\n".join(f"{i} squared modulo 17 equals {i*i%17}" for i in range(1, 121))


def schedule(seed):
    rng = Random(seed)
    plan = []
    for group in ("AB", "G", "EF", "CD"):
        pairs = [(m, a) for m in MODELS for a in group]
        rng.shuffle(pairs)
        for model, arm in pairs:
            plan.append(dict(model=model, arm=arm, efforts=list(ARMS[arm]), fresh=arm in "EF"))
    return plan


def quota_snapshot(limits):
    v = (limits.get("rateLimitsByLimitId") or {}).get("codex", limits.get("rateLimits"))
    check(v and (v.get("credits") or {}).get("hasCredits") is False,
          "Missing limits or paid credits available.")
    windows = [v[k] for k in ("primary", "secondary") if v.get(k)]
    check(all(count(w["usedPercent"]) <= 100 for w in windows), "Invalid usage percentage.")
    weekly = [w for w in windows if w["windowDurationMins"] == 10080]
    check(len(weekly) == 1 and count(weekly[0]["resetsAt"]) > 0, "Unknown weekly window.")
    return 100 - weekly[0]["usedPercent"], weekly[0]["resetsAt"], any(w["usedPercent"] == 100 for w in windows)


def allowance(limits):
    remaining, reset, exhausted = quota_snapshot(limits)
    check(not exhausted, "Exhausted quota.")
    return remaining, reset


def usage(v):
    return {k: v[k] for k in ("input", "cached", "output")}


def compare(rows):
    """Keep initial turns out of the follow-up ratios. Require both complete arms."""
    pairs = []
    for model in MODELS:
        for control, test in ("AB", "AE", "BF", "EF"):
            def metrics(arm):
                group = [r for r in rows if r["model"] == model and r["arm"] == arm]
                if len(group) == 3 and all(r["answerMatch"] and r["settingsMatch"] for r in group):
                    return summarize(group[1:])
            a, b = metrics(control), metrics(test)
            if a and b and None not in (a["cacheRatio"], b["cacheRatio"]):
                pairs.append(dict(model=model, control=control, test=test,
                                  cacheDeltaPP=100*(b["cacheRatio"]-a["cacheRatio"]),
                                  netDelta=b["net"]-a["net"], durationDeltaMs=b["durationMs"]-a["durationMs"]))
    return pairs


def run(host, plan, reserve, save, cap=CAP, *, review=False):
    check(HEADROOM <= count(cap) <= (REVIEW_CAP if review else CAP) and count(reserve) <= 100, "Invalid budget.")
    if review:
        from . import review_experiment, review_context
        instructions = review_context.instructions()
    else:
        instructions = INSTRUCTIONS
    rows, threads, turns = [], set(), set()
    started = monotonic()
    opening, reset = allowance(host.limits())
    result = dict(version=1, opening=opening, reset=reset, reserve=reserve, cap=cap,
                  plan=plan, turns=rows, used=0, pending=False, stop=None)

    def guard():
        balance, window = allowance(host.limits())
        check(abs(window-reset) <= 2, "Weekly window changed.")
        result["remaining"] = balance
        if result["stop"]:
            return False
        if balance <= reserve:
            result["stop"] = "weekly-reserve"
        elif cap - result["used"] < HEADROOM:
            result["stop"] = "token-headroom"
        elif monotonic() - started > 1500:
            result["stop"] = "time"
        return not result["stop"]

    def trial(case):
        model = case["model"]
        marker = token_hex(8)
        for i, setting in enumerate(case["efforts"]):
            if not guard():
                return
            new = i == 0 or case["fresh"]
            if new:
                thread = host.start(model, setting, instructions)
                check(thread and thread not in threads, "Thread reuse across cases.")
                threads.add(thread)
                previous = dict(input=0, cached=0, output=0, reasoning=0)
                prior = None
            expected = setting or prior
            if review:
                prompt, answer = review_experiment.request(case, i, marker)
            else:
                target = 42 + i
                prompt = (f"Marker {marker}. " if i == 0 else "") + (
                    f"Return the marker and the residue of {target} squared modulo 17.\n{TABLE}")
                answer = ("NONE" if new and i else marker) + f" {target*target%17}"
            if not guard():
                return
            result["pending"] = dict(arm=case["arm"], model=model, step=i+1, pair=case.get("pair"))
            save(result)
            t = monotonic()
            reply = host.turn(thread, model, setting, prompt, cap - result["used"] + previous["input"]
                              - previous["cached"] + previous["output"])
            elapsed = round(1000*(monotonic()-t))
            key = (thread, reply["id"])
            check(key not in turns and reply["id"], "Repeated turn.")
            turns.add(key)
            totals = reply["totals"]
            stats = delta(usage(previous), usage(totals), previous["reasoning"], totals["reasoning"])
            result["used"] += stats["net"]
            settings_ok = reply["model"] == model and reply["effort"] == expected
            rows.append(dict(arm=case["arm"], step=i+1, model=model, first=new,
                             remainingBefore=result["remaining"], pair=case.get("pair"),
                             threadDigest=digest(thread.encode()), turnDigest=digest(reply["id"].encode()),
                             requestedEffort=setting, previousEffort=prior, effectiveEffort=reply["effort"],
                             durationMs=elapsed, settingsMatch=settings_ok,
                             answerMatch=reply["answer"].strip() == answer, **stats))
            result["pending"] = False
            save(result)
            check(result["used"] <= cap and settings_ok and rows[-1]["answerMatch"],
                  "Budget, settings or isolated recall failed.")
            prior, previous = expected, totals

    try:
        for case in plan:
            trial(case)
            if result["stop"]:
                break
        guard()
        if len(rows) == sum(len(c["efforts"]) for c in plan):
            result["stop"] = "complete"
    except Exception:
        result["stop"] = "unconfirmed"
        raise
    finally:
        result["observed"] = summarize(rows)
        result["comparisons"] = review_experiment.results(rows) if review else compare(rows)
        save(result)
    return result


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--preflight", action="store_true", help="read signed-in limits and models only")
    mode.add_argument("--live", action="store_true", help="dispatch synthetic prompts on the signed-in host")
    cli.add_argument("--output", type=Path, help="new private JSONL journal required for live work")
    cli.add_argument("--seed", type=int, default=17)
    cli.add_argument("--review-cache", action="store_true", help="compare reviewer startup layouts")
    cli.add_argument("--reserve", type=int, default=20, choices=range(101), metavar="PERCENT")
    cli.add_argument("--cap", type=int, default=CAP)
    a = cli.parse_args(argv)
    if a.review_cache:
        from . import review_experiment
        plan = review_experiment.schedule(a.seed)
    else:
        plan = schedule(a.seed)
    maximum = REVIEW_CAP if a.review_cache else CAP
    if a.cap < HEADROOM or a.cap > maximum or bool(a.output) != a.live:
        cli.error(f"Use a cap from 15000 to {maximum} and supply a new private output only with --live.")
    if not (a.preflight or a.live):
        print(canonical(dict(plan=plan, reserve=a.reserve, cap=a.cap, live=False)).decode())
        return 0
    from .probe_host import connect
    try:
        models = tuple(dict.fromkeys(case["model"] for case in plan))
        efforts = tuple(dict.fromkeys(e for case in plan for e in case["efforts"] if e))
        with connect(models, efforts) as host:
            if a.preflight:
                remaining, reset = allowance(host.limits())
                print(canonical(dict(remaining=remaining, reset=reset, models=models,
                                     aboveReserve=remaining > a.reserve, live=False)).decode())
                return 0
            with a.output.open("xb") as journal:
                def save(state):
                    journal.write(canonical(state) + b"\n")
                    journal.flush()
                result = run(host, plan, a.reserve, save, a.cap, review=a.review_cache)
                print(canonical(dict(stop=result["stop"], observed=result["observed"])).decode())
                return 0 if result["stop"] == "complete" else 2
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
        print(f"Probe stopped ({type(exc).__name__}). Check host and journal before any retry.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
