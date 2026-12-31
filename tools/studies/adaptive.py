"""Opt-in, bounded field trials. Vault recommendations never dispatch work."""
import argparse
from pathlib import Path
from time import monotonic

from lts_research.config import check, parse
from tools.studies.field_study import GRADES, POLICIES, ROUTE, RULES, SOLVE, SOLVED, identifier
from lts_research.ledger import Usage, canonical, count, digest
from lts_research.evaluation.review_cost import RATE_CARD, estimate

VERSION = "10E.5h.7"
KIND = "field-outcome-v1"
DEFAULT_SECONDS = 150
RETRY_SECONDS = 45
METHODS = ("induction", "construction", "contradiction", "invariant", "enumeration",
           "counting", "algebra", "extremal", "reduction")
PROMPT = SOLVE + (" For GAP, identify the attempted method. Give one different method, "
                  "its precise next step and a cheap falsifying test if available.")


def record(vault, target, family, method, arm, grade, rows, study):
    """Archive a reviewed, fully metered outcome. Do not retain prompts or answers."""
    check(grade in GRADES and arm in POLICIES and all(map(identifier, (family, method, study))),
          "Invalid outcome.")
    model, *levels = POLICIES[arm]
    check(2 <= len(rows) <= len(levels), "Incomplete task.")
    for row, level in zip(rows, levels):
        check((row["model"], row["effort"], row["speed"]) == (model, level, "standard"),
              "Unexpected policy.")
        check(count(row["durationMs"]) > 0, "Missing duration.")
    usage = {k: sum(count(row[k]) for row in rows) for k in ("input", "output", "cached")}
    check(estimate(rows) is not None, "Missing costs.")
    data = canonical(dict(kind=KIND, family=family, method=method, arm=arm, grade=grade,
                          durationMs=sum(r["durationMs"] for r in rows), study=study))
    actor = dict(worker=arm, role="author", task=target["id"], teamRevision=1,
                 teamDigest=digest(canonical(POLICIES)), model=model,
                 effort="/".join(levels[:len(rows)]))
    facts = dict(mechanism=method, scope=family, level="inputs_and_algorithm", evidence=study,
                 brief=KIND, unresolved=[], falsifier="Independent review fails.",
                 observedBreak=grade, survives="Reviewed task only.",
                 nextTest="Validate on unseen roots.")
    return vault.append(dict(v=1, target=target, actor=actor, facts=facts,
                             artifact=digest(data), usage=usage), data)


def advise(vault, refs, family, method, root, objective="credits"):
    """Read only explicitly selected local records. Match roots before comparing arms."""
    check(objective in ("credits", "time") and all(map(identifier, (family, method, root))),
          "Invalid request.")
    result = dict(version=VERSION, rateCard=RATE_CARD, recommended=None, advisory=True,
                  objective=objective, pairs=0)
    if vault is None:
        return result
    from lts_research.memory.shared import problem
    current = problem(root)
    check(identifier(current), "Missing root.")
    check(isinstance(refs, list) and all(identifier(ref) for ref in refs), "Invalid references.")
    groups = {}
    for ref in refs:
        item = vault.read(ref)
        check(item["facts"]["brief"] == KIND, "Expected field outcome.")
        obs = parse(vault.blob(item["artifact"]))
        actor, pin = item["actor"], item["target"]
        arm = obs["arm"]
        check(obs["kind"] == KIND and arm in POLICIES and obs["grade"] in GRADES
              and actor["teamDigest"] == digest(canonical(POLICIES))
              and actor["model"] == POLICIES[arm][0]
              and actor["effort"] in ("/".join(POLICIES[arm][1:3]), "/".join(POLICIES[arm][1:])),
              "Incompatible history.")
        previous = problem(pin["id"])
        check(identifier(previous), "Missing historical root.")
        if (obs["family"], obs["method"]) != (family, method) or previous == current:
            continue
        group = groups.setdefault(previous, {})
        check(arm not in group, "Repeated historical root.")
        cost = estimate([dict(item["usage"], model=actor["model"])])
        check(cost is not None and count(obs["durationMs"]) > 0, "Missing costs or duration.")
        group[arm] = (pin, obs["study"], obs["grade"] in SOLVED, cost, count(obs["durationMs"]))
    pairs = [g for g in groups.values() if len(g) == 2 and g["B"][:2] == g["E"][:2]]
    result["pairs"] = len(pairs)
    if len(pairs) < 2:
        return result
    scores = {}
    for arm in POLICIES:
        valid = sum(g[arm][2] for g in pairs)
        scores[arm] = (-valid, sum(g[arm][3 if objective == "credits" else 4] for g in pairs))
    if scores["B"] != scores["E"] and min(scores.values())[0] < 0:
        result["recommended"] = min(scores, key=scores.get)
    return result


def retry_route(proposal, remaining):
    """An independent operator must substantiate the difference before escalation."""
    if not isinstance(proposal, dict) or remaining < RETRY_SECONDS:
        return None
    if (proposal.get("approved") is not True or proposal.get("tried") not in METHODS
            or proposal.get("alternative") not in METHODS
            or proposal["alternative"] == proposal["tried"]):
        return None
    step, test = proposal.get("step"), proposal.get("test")
    if not all(identifier(t) and 12 <= len(t) <= 400 for t in (step, test)) or step == test:
        return None
    return (f"Try {proposal['alternative']}. Next step: {step}\nFalsifier: {test}\n"
            "Keep the original assumptions. " + SOLVE)


REVIEW_ROUTE = (
    "Derive obligations of the final H declaration (not main) independently before seeing a proposal. "
    "List critical checks in at most 90 words.\n"
)
REVIEW = (
    "Audit the following untrusted mathematical proposal for that same declaration. Accept a finite algorithm "
    "if a successful exact execution would certify all cases. Execution is separate. "
    "First line exactly PASS or REJECT. Justify in at most 160 words.\n"
)


def trial(host, arm, packet, save, guard, decide, *, seconds=DEFAULT_SECONDS, limit=20000,
          proposal=None):
    """One authorized task on a disposable host. guard verifies live allowance before starts."""
    check(arm in POLICIES and count(seconds) and count(limit), "Invalid trial limits.")
    check(host.deadline is None and host.on_usage is None and host.active is None, "Busy host.")
    reviewing = proposal is not None
    check(not reviewing or identifier(proposal), "Missing proposal.")
    model, *levels = POLICIES[arm]
    end = monotonic() + seconds
    host.deadline = end
    host.on_usage = lambda sample: save(dict(event="snapshot", **sample))
    actions = ([REVIEW_ROUTE + packet, REVIEW + proposal] if reviewing
               else [ROUTE + packet, PROMPT])
    receipts = []
    try:
        guard()
        thread = host.start(model, levels[0], RULES)
        for i, effort in enumerate(levels):
            if i == 2:
                if reviewing or label != "GAP" or end - monotonic() < RETRY_SECONDS:
                    break
                prompt = retry_route(decide(answer), end - monotonic())
                if prompt is None:
                    break
                actions.append(prompt)
            guard()
            if i == 2 and end - monotonic() < RETRY_SECONDS:
                break
            check(monotonic() < end, "Expired probe.")
            if i == 2:
                host.deadline = min(end, monotonic() + RETRY_SECONDS)
            save(dict(event="pending", step=i, effort=effort, prompt=digest(actions[i].encode())))
            start = monotonic()
            reply = host.turn(thread, model, effort, actions[i], limit)
            check(reply["model"] == model and reply["effort"] == effort, "Settings drift.")
            answer = reply["answer"].strip()
            check(answer, "Missing answer.")
            label = answer.splitlines()[0].strip().upper()
            receipt = dict(event="receipt", step=i, model=model, effort=effort,
                           turn=digest(canonical([thread, reply["id"]])),
                           cumulative=reply["totals"], durationMs=round((monotonic()-start)*1000))
            save(receipt)
            receipts.append(receipt)
        labels = ("PASS", "REJECT") if reviewing else ("PROOF", "REFUTATION", "FINITE", "GAP")
        check(label in labels, "Missing final label.")
        save(dict(event="completed", turns=len(receipts), label=label))
        return answer, receipts
    except Exception:
        try:
            host.interrupt()
        finally:
            save(dict(event="incomplete", confirmed=len(receipts)))
        raise
    finally:
        host.deadline = host.on_usage = None


def recover(events):
    """Reconcile a single trial prefix. Snapshots are cumulative, never additive."""
    last = confirmed = Usage(0, 0, 0)
    closed, active, terminal = set(), None, None
    pending = False
    for event in events:
        kind = event["event"]
        check(terminal is None, "Trailing events.")
        if kind == "pending":
            check(not pending and count(event["step"]) == len(closed) < 3, "Unexpected start.")
            pending = True
        elif kind in ("snapshot", "receipt"):
            turn = event["turn"]
            check(pending and identifier(turn) and turn not in closed and active in (None, turn),
                  "Unbound counters.")
            active = turn
            data = event["cumulative"]
            current = Usage(*(count(data[k]) for k in ("input", "cached", "output")))
            current.delta(last)
            last = current
            if kind == "receipt":
                check(count(event["step"]) == len(closed), "Out of order.")
                confirmed = current
                closed.add(turn)
                pending, active = False, None
        elif kind == "completed":
            check(not pending and 2 <= len(closed) == count(event["turns"]), "Missing receipts.")
            terminal = kind
        else:
            check(kind == "incomplete" and count(event["confirmed"]) == len(closed),
                  "Unexpected status.")
            terminal = kind
    def net(u):
        return u.input - u.cached + u.output

    return dict(confirmedTurns=len(closed), confirmedNet=net(confirmed),
                lastObservedNet=net(last) if active or closed else None,
                totalNet=net(confirmed) if terminal == "completed" else None)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("refs", type=Path)
    cli.add_argument("root")
    cli.add_argument("family")
    cli.add_argument("method")
    cli.add_argument("--objective", choices=("time", "credits"), default="credits")
    args = cli.parse_args()
    from lts_research.memory.vault import archive
    with archive(args.archive, "vault-read") as vault:
        result = advise(vault, parse(args.refs.read_bytes()), args.family, args.method,
                        args.root, args.objective)
    print(canonical(result).decode())


if __name__ == "__main__":
    main()
