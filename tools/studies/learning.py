"""Observe a frozen choice and project later receipts. Never choose or dispatch a worker."""
from collections import defaultdict
import math

from lts_research.config import WORKERS, check, choice, fields, fingerprint, selections
from lts_research.skills.experiments import card
from lts_research.lts.verification import Outcomes, Scope, positive


from lts_research.evaluation.decisions import capture, context, enabled, validate_decision


def repeat_key(item):
    d = item["observation"]["decision"]
    facts = item["facts"]
    return fingerprint([item["target"], d["dependency"], facts["scope"], facts["mechanism"],
                        facts["falsifier"], d["arm"], item["observation"]["cohort"]["versions"][d["arm"]]])


def settle(decision, receipts, cutoff):
    """Only outcomes known by the cutoff count. A stale dependency invalidates the comparison."""
    unknown = dict(verdict="pending", receipt=None, independent=False, liveEdge=False)
    scope = decision["scope"]
    ledger = Outcomes(Scope(**scope)) if scope else None
    failed = False
    edge = (0, False)
    for receipt in receipts:
        fields(receipt, ("at", "dependency", "event"))
        check(positive(receipt["at"]) and receipt["at"] >= decision["seen"], "Receipt predates choice.")
        if receipt["at"] > cutoff:
            continue
        if receipt["dependency"] != decision["dependency"]:
            return unknown
        event = receipt["event"]
        if isinstance(event, dict) and event.get("kind") == "branch":
            if (event.get("scope") == scope and event.get("source") == "lts" and event.get("evidence")
                    and type(event.get("active")) is bool):
                if receipt["at"] > edge[0]:
                    edge = (receipt["at"], event["active"])
                elif receipt["at"] == edge[0] and not event["active"]:
                    edge = (edge[0], False)
        elif event == "no-progress":
            failed = True
        elif ledger:
            ledger.observe(event)
    if not ledger:
        return dict(unknown, verdict="no-progress") if failed else unknown
    result = ledger.explain()
    if result["verdict"] == "rejected" or failed and not result["state"]:
        return dict(unknown, verdict="no-progress")
    if result["verdict"] != "accepted" or failed:
        return unknown
    # Acceptance alone never implies a live reduction or a closed root.
    if decision["objective"] != "reduction" or not scope["path"].startswith("reductions/"):
        return unknown
    state = result["state"]
    return dict(verdict="official-reduction", receipt=state["proof"]["evidence"],
                independent=state.get("independent", {}).get("value") == "checked",
                liveEdge=edge[1] and state.get("merge", {}).get("value") == "merged")


def project(ref, item, receipts, cutoff):
    observation = item["observation"]
    d = observation["decision"]
    check(observation["choice"] == d["arm"], "Changed frozen choice.")
    c = observation["cohort"]
    return dict(d, id=ref, tokens=d["teamTokens"], cohort=fingerprint(c),
                comparison=c, repeat=repeat_key(item), **settle(d, receipts, cutoff))


class Index:
    """In-memory only. One build per cutoff, discard after a permission or evidence change."""
    def __init__(self):
        self.groups = defaultdict(list)

    def add(self, row):
        self.groups[(row["experiment"], row["family"], row["objective"], row["cohort"])].append(row)

    def lookup(self, study):
        return self.groups.get(tuple(study[k] for k in ("experiment", "family", "objective", "cohort")), [])


def export(run, db, study, receipts):
    check(enabled(run), "Learning disabled.")
    check(positive(study["cutoff"]), "Missing cutoff.")
    rows = []
    for ref in db.refs():
        item = db.read(ref)
        observation = item.get("observation")
        if not observation:
            continue
        d = observation["decision"]
        if d["seen"] > study["cutoff"] or d["experiment"] != study["experiment"]:
            continue
        # Reject the complete comparison on drift. Never silently drop a losing arm.
        check(observation == capture(run, item, d) | {"profile":observation["profile"],
              "revision":observation["revision"]}, "Changed permissions or skill versions.")
        check(item["actor"]["teamDigest"] == run["teamDigest"], "Changed team.")
        db.blob(item["artifact"])
        window = study["split"] if d["seen"] <= study["split"] else study["cutoff"]
        history = receipts.get(ref, [])
        row = project(ref, item, history, window)
        if window < study["cutoff"] and settle(d, history, window) != settle(d, history, study["cutoff"]):
            row.update(verdict="pending", receipt=None, independent=False, liveEdge=False)
        rows.append(row)
    return dict(study=study, rows=rows, liveChanges=False, provenance="private-replay")
