"""A revision stays within one original question, worker, thread, pin and reservation."""
from pathlib import Path

from .config import check, fields
from .ledger import canonical, digest
from .meter import usage
from .target_cli import read_snapshot
from .targets import text

STARTUP = 12_500


def startup(db, role, worker):
    """Use recent matching first-turn costs as a conservative floor, never a discount."""
    key = (role, worker["model"], worker["reasoningEffort"])
    rows = db.execute("SELECT cost FROM starts WHERE role=? AND model=? AND effort=? "
                      "ORDER BY rowid DESC LIMIT 8", key)
    return max([STARTUP, *(row[0] for row in rows)])


def revise(state, req, now):
    fields(req, ("session", "task", "thread", "finalTurn", "snapshot", "balance", "delta"), ("requirements",))
    task = state["tasks"].get(text(req["task"]))
    check(task and "workTokens" in task and task["status"] == "running" and task["thread"] == req["thread"],
          "Use the active specialist on the original thread.")
    check(all(t["status"] != "reserved" and not t.get("overrun") and
              (now < t["deadline"] if t["status"] == "running" else t.get("cost") is not None)
              for t in state["tasks"].values()), "Stop expired work or reconcile previous dispatch.")
    measured = task.get("meter")
    check(usage(measured) and measured["turn"] == req["finalTurn"] and measured["status"] == "completed",
          "Need a completed measured turn on this assignment.")
    check(task.get("lastRevision") != req["finalTurn"], "Follow-up already issued. Reconcile with the host.")
    remaining = min(task["workTokens"], task["reserved"] - measured["charged"])
    check(remaining > 0, "No tokens left in this reservation.")
    graph, _ = read_snapshot(Path(text(req["snapshot"])), state["snapshot"])
    check(graph.open(state["target"])["pin"] == state["pin"], "Target changed.")
    if task["role"] == "proof_reviewer" and not task.get("requirementsDigest"):
        task["requirementsDigest"] = digest(text(req.get("requirements")).encode())
    else:
        check("requirements" not in req, "Independent requirements may be recorded only once.")
    delta = text(req["delta"])
    check(len(delta) <= 1500, "Send only the changed facts and the remaining question.")
    fingerprint = digest(" ".join(delta.casefold().split()).encode())
    sent = task.setdefault("revisions", [])
    check(fingerprint not in sent, "Duplicate follow-up.")
    sent.append(fingerprint)
    task["lastRevision"] = req["finalTurn"]
    brief = dict(task=req["task"], previous=req["finalTurn"], pin=state["pin"], delta=delta,
                 remaining=remaining, deadline=task["deadline"])
    return dict(thread=task["thread"], task=req["task"], message=canonical(brief).decode(),
                remaining=remaining, startupTokens=0, dispatched=False)
