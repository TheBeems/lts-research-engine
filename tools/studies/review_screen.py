"""Blinded, fixed five-arm screen. No dispatch without explicit live selection."""
import argparse
import json
from pathlib import Path
from random import Random
import re
from time import monotonic

from lts_research.config import check
from tools.studies.effort_probe import HEADROOM, MODELS, allowance, usage
from lts_research.ledger import canonical, count, digest
from tools.studies.review_cases import cases
from lts_research.evaluation.review_cost import efficiency
from lts_research.research.review_context import instructions
from lts_research.research.telemetry import delta, summarize

CAP = 150_000
ASTRA, SOL = MODELS
ARMS = {
    "A": (SOL, "max", "max"),
    "B": (SOL, "high", "high"),
    "C": (SOL, "medium", "high", "max"),
    "D": (SOL, "low", "medium", "high", "max"),
    "E": (ASTRA, "medium", "high", "max"),
}
BLIND = ("For each independent question state one decisive check before seeing any proposals. "
         "Give exactly one plain line per item starting with the two-digit ID, a space and "
         "a brief check of at most 14 words. No Markdown, heading or other lines.\n")
REVIEW = ("Assess the proposed argument for each original question. Standard elementary steps "
          "may be implicit. Reject incorrect claims, unsupported steps and wrong scope. "
          "Lean tasks are static only. One plain line per ID, exactly: two-digit ID, space, "
          "OK or BAD or UNSURE, space, one specific reason in at most 16 words. "
          "Use UNSURE only for a concrete unresolved doubt. No other lines.\n")
RECHECK = "Reconsider only these unresolved IDs independently. Follow the same verdict format. "


def prompts(items):
    def block(field):
        return "\n".join(f"{key} {item[field]}" for key, item in items.items())
    return BLIND + block("question"), REVIEW + block("proposal")


def plan(seed, split="screen"):
    check(split in ("screen", "development", "holdout"), "Unknown split.")
    items = cases(split, seed)
    order = list(ARMS)
    Random(seed+1).shuffle(order)
    return dict(seed=seed, split=split, order=order, variants=ARMS, cases=len(items),
                casesDigest=digest(canonical(items)),
                protocolDigest=digest(canonical([instructions(), *prompts(items), RECHECK, ARMS])))


def parse_lines(answer, ids, blind=False):
    """Treat malformed, omitted or repeated lines as missing evidence."""
    result = {}
    for line in answer.strip().splitlines():
        if not line.strip():
            continue
        pattern = r"([0-9]{2})[.:)]?\s+" + (r"(.+)" if blind else r"(OK|BAD|UNSURE)[:.]?\s+(.+)")
        match = re.fullmatch(pattern, line.strip())
        if not match or match[1] not in ids or match[1] in result:
            return {}
        result[match[1]] = match[2]
    return result if set(result) == set(ids) else {}


def grade(items, answers):
    # No model, arm, time or cost is available to this scorer.
    good = {key for key, row in items.items() if row["verdict"] == "OK"}
    bad = set(items) - good
    return dict(correct=sum(answers.get(k) == v["verdict"] for k, v in items.items()),
                missed=sorted(k for k in bad if answers.get(k) == "OK"),
                rejectedValid=sorted(k for k in good if answers.get(k) == "BAD"),
                unresolved=sorted(k for k in items if answers.get(k) not in ("OK", "BAD")))


def report(state):
    items = cases(state["plan"].get("split", "screen"), state["plan"]["seed"])
    check(state["plan"]["casesDigest"] == digest(canonical(items)), "Answer key changed.")
    results = {}
    for arm in state["plan"]["order"]:
        rows = [t for t in state["turns"] if t["arm"] == arm]
        if not rows:
            continue
        stats = summarize(rows)
        if arm not in state["answers"]:
            results[arm] = dict(metrics=stats, complete=False)
            continue
        score = grade(items, state["answers"][arm])
        metrics = efficiency(rows, score["correct"])
        results[arm] = dict(metrics=metrics, complete=True, **score,
                            netPerCorrect=metrics["netPerCorrect"])
    return dict(stop=state["stop"], used=state["used"], pending=state["pending"],
                comparable=state["stop"] == "complete" and len(state["answers"]) == len(ARMS),
                variants=results)


def run(host, seed, reserve, save, cap=CAP, split="screen"):
    check(HEADROOM <= count(cap) <= CAP and count(reserve) <= 100, "Invalid budget.")
    state = run_panel(host, plan(seed, split), cases(split, seed), reserve, save, cap)
    return report(state)


def run_panel(host, design, items, reserve, save, cap, *, stop=None, threads=None):
    """Run a preselected panel. A study can share its window, deadline and thread set."""
    initial, proposals = prompts(items)
    opening, reset = allowance(host.limits())
    state = dict(plan=design, opening=opening, reset=reset, reserve=reserve, cap=cap,
                 used=0, stop=None, pending=None, turns=[], answers={})
    threads = set() if threads is None else threads
    turn_ids = set()
    started = monotonic()

    def guard():
        balance, window = allowance(host.limits())
        check(abs(window-reset) <= 2, "Weekly window changed.")
        state["remaining"] = balance
        if balance <= reserve:
            state["stop"] = "weekly-reserve"
        elif cap-state["used"] < HEADROOM:
            state["stop"] = "token-headroom"
        elif monotonic()-started > 2700:
            state["stop"] = "time"
        elif stop:
            state["stop"] = stop(balance, window)
        return state["stop"] is None

    def trial(arm):
        model, *levels = ARMS[arm]
        thread = host.start(model, levels[0], instructions())
        check(thread and thread not in threads, "Thread reuse between arms.")
        threads.add(thread)
        before = dict(input=0, cached=0, output=0, reasoning=0)
        answers = {}
        for step, effort in enumerate(levels):
            ids = list(items) if step < 2 else sorted(k for k, v in answers.items() if v == "UNSURE")
            if not ids:
                break
            if not guard():
                return
            prompt = (initial if step == 0 else proposals if step == 1
                      else RECHECK + ", ".join(ids))
            state["pending"] = dict(arm=arm, step=step+1, requested=effort, prompt=digest(prompt.encode()))
            save(state)
            left = cap - state["used"] + before["input"] - before["cached"] + before["output"]
            t = monotonic()
            reply = host.turn(thread, model, effort, prompt, left)
            duration = round((monotonic()-t)*1000)
            key = (thread, reply["id"])
            check(key not in turn_ids and reply["id"], "Repeated turn.")
            turn_ids.add(key)
            totals = reply["totals"]
            stats = delta(usage(before), usage(totals), before["reasoning"], totals["reasoning"])
            state["used"] += stats["net"]
            response = reply["answer"]
            decoded = parse_lines(response, ids, blind=step == 0)
            state["turns"].append(dict(**state["pending"], effective=reply["effort"], model=reply["model"],
                threadDigest=digest(thread.encode()), turnDigest=digest(reply["id"].encode()),
                remainingBefore=state["remaining"], durationMs=duration, response=response,
                formatValid=bool(decoded), **stats))
            state["pending"] = None
            save(state)
            check(state["used"] <= cap and reply["model"] == model and reply["effort"] == effort,
                  "Budget or host mismatch.")
            if not decoded:
                # A bad format must not expose proposals after an invalid requirements turn.
                return
            if step:
                answers.update(decoded)
            before = totals
        state["answers"][arm] = answers

    save(state)
    try:
        for arm in design["order"]:
            if not guard():
                break
            trial(arm)
            if state["stop"]:
                break
        if not state["stop"]:
            balance, window = allowance(host.limits())
            check(abs(window-reset) <= 2, "Weekly window changed.")
            state["remaining"] = balance
            state["stop"] = "complete" if set(state["answers"]) == set(design["order"]) else "missing-format"
    except Exception:
        state["stop"] = "unconfirmed"
        raise
    finally:
        save(state)
    return state


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--seed", type=int, default=17)
    cli.add_argument("--split", choices=("screen", "development", "holdout"), default="screen")
    cli.add_argument("--reserve", type=int, default=20, choices=range(101), metavar="PERCENT")
    cli.add_argument("--cap", type=int, default=CAP)
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args(argv)
    if args.live != bool(args.output) or not HEADROOM <= args.cap <= CAP:
        cli.error("Supply a new private output only with --live and a cap of 15000 to 150000.")
    if not args.live:
        print(json.dumps(plan(args.seed, args.split)))
        return 0
    from lts_research.evaluation.probe_host import connect
    try:
        with args.output.open("xb") as stream, connect(MODELS) as host:
            host.turn_timeout = 360
            def save(snapshot):
                stream.write(canonical(snapshot) + b"\n")
                stream.flush()
            result = run(host, args.seed, args.reserve, save, args.cap, args.split)
            print(json.dumps(result))
            return 0 if result["comparable"] else 2
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
        print(f"Screen stopped ({type(exc).__name__}). Check private journal before any retry.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
