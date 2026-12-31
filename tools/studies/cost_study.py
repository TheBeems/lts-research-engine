"""Offline plan by default. Run an explicitly authorized synthetic crossover."""
import argparse
import json
from pathlib import Path
from time import monotonic

from lts_research.config import check
from tools.studies.effort_probe import HEADROOM, MODELS, allowance
from lts_research.ledger import canonical, count, digest
from lts_research.evaluation.review_cost import RATE_CARD, efficiency, estimate
from tools.studies.review_screen import ARMS, grade, run_panel
from tools.studies.review_workload import design, schedule, workload

CAP = 300_000
CYCLES = 4


def plan(cycles, cap, reserve):
    check(1 <= count(cycles) <= CYCLES and HEADROOM <= count(cap) <= CAP
          and count(reserve) <= 100, "Invalid study bounds.")
    panels = [design(c, p, a, workload(c, p)) for c, p, a in schedule(cycles)]
    return dict(cycles=cycles, cap=cap, reserve=reserve, rateCard=RATE_CARD, threads=len(panels),
                policies={a: ARMS[a] for a in "BE"}, planDigest=digest(canonical(panels)))


def summarize(panels):
    """Match by exact stimulus and panel. Retain the cost of incomplete panels."""
    matched = set()
    seen, complete = set(), set()
    for r in panels:
        key = (r["cycle"], r["panel"], r["casesDigest"], r["protocolDigest"])
        arm = r["arm"]
        check((key, arm) not in seen and arm in ("B", "E"), "Repeated or unknown arm.")
        seen.add((key, arm))
        if r["stop"] == "complete":
            complete.add((key, arm))
            if all((key, a) in complete for a in "BE"):
                matched.add(key)
    results = {}
    for arm in "BE":
        pair = [r for r in panels if r["arm"] == arm and r["stop"] == "complete" and
                (r["cycle"], r["panel"], r["casesDigest"], r["protocolDigest"]) in matched]
        if not pair:
            continue
        turns = [t for r in pair for t in r["turns"]]
        total = sum(r["correct"] for r in pair)
        drop = sum(r["opening"] - r["remaining"] for r in pair)
        result = efficiency(turns, total, drop)
        for key in ("missed", "rejectedValid", "unresolved"):
            result[key] = sum(len(r[key]) for r in pair)
        result.update(cases=12*len(pair), escalations=sum(t["step"] > 2 for t in turns),
                      startupCached=sum(t["cached"] for t in turns if t["step"] == 1))
        results[arm] = result
    charged = [t for r in panels for t in r["turns"]]
    return dict(pairs=len(matched), unmatched=len(panels)-2*len(matched),
                used=sum(t["net"] for t in charged), estimatedCredits=estimate(charged),
                variants=results)


def run(host, save, cycles=CYCLES, cap=CAP, reserve=20):
    spec = plan(cycles, cap, reserve)
    opening, reset = allowance(host.limits())
    last, used, panels, threads = opening, 0, [], set()
    start = monotonic()
    save(dict(event="start", plan=spec, opening=opening, reset=reset))

    def guard(balance, window):
        nonlocal last
        check(abs(window-reset) <= 2 and balance <= last, "Changed window or rising balance.")
        last = balance
        if monotonic()-start >= 2700:
            return "time"
        if balance <= reserve:
            return "weekly-reserve"
        if opening-balance >= 3:
            return "weekly-budget"

    reason = "complete"
    for cycle, panel, arm in schedule(cycles):
        if cap-used < HEADROOM:
            reason = "token-headroom"
            break
        balance, window = allowance(host.limits())
        stop = guard(balance, window)
        if stop:
            reason = stop
            break
        items = workload(cycle, panel)
        spec_panel = design(cycle, panel, arm, items)
        def snapshot(state):
            save(dict(event="panel", priorUsed=used, state=state))
        state = run_panel(host, spec_panel, items, reserve, snapshot, cap-used,
                          stop=guard, threads=threads)
        check(state["remaining"] <= state["opening"] <= balance, "Inconsistent weekly baseline.")
        used += state["used"]
        stop = guard(state["remaining"], state["reset"])
        row = dict(spec_panel, arm=arm, opening=state["opening"], remaining=state["remaining"],
                   turns=state["turns"], stop=state["stop"])
        if state["stop"] == "complete":
            row.update(grade(items, state["answers"][arm]))
        panels.append(row)
        if state["stop"] != "complete" or stop:
            reason = stop or state["stop"]
            break
        if len(panels) % 12 == 0:
            summary = summarize(panels)
            if all(v["observedWeeklyDrop"] for v in summary["variants"].values()):
                reason = "observed-both"
                break
    result = summarize(panels)
    check(result["used"] == used <= cap, "Unreconciled budget.")
    result.update(stop=reason, opening=opening, remaining=last,
                  outsidePanels=opening-last-sum(r["opening"]-r["remaining"] for r in panels),
                  elapsedMs=round((monotonic()-start)*1000))
    save(dict(event="end", result=result))
    return result


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--cycles", type=int, default=CYCLES)
    cli.add_argument("--cap", type=int, default=CAP)
    cli.add_argument("--reserve", type=int, default=20)
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args(argv)
    if args.live != bool(args.output):
        cli.error("Supply a new private journal only with --live.")
    spec = plan(args.cycles, args.cap, args.reserve)
    if not args.live:
        print(json.dumps(spec))
        return 0
    from lts_research.evaluation.probe_host import connect
    try:
        with args.output.open("xb") as stream, connect(MODELS) as host:
            host.turn_timeout = 360
            def save(event):
                stream.write(canonical(event) + b"\n")
                stream.flush()
            result = run(host, save, args.cycles, args.cap, args.reserve)
            print(json.dumps(result))
            return 0 if result["stop"] in ("observed-both", "complete") else 2
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
        print(f"Stopped ({type(exc).__name__}). Reconcile the private journal before any retry.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
