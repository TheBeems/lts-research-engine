"""A revision stays within one original question, worker, thread, pin and reservation."""
from pathlib import Path

from lts_research.config import check, fields
from lts_research.ledger import canonical, digest
from lts_research.research.meter import remaining as round_remaining, usage
from lts_research.lts.target_cli import read_snapshot
from lts_research.lts.targets import text

STARTUP = 12_500


def startup(db, role, worker):
    """Use recent matching first-turn costs as a conservative floor, never a discount."""
    return max([STARTUP, *startup_observations(db, role, worker)])


def startup_observations(db, role, worker):
    key = (role, worker["model"], worker["reasoningEffort"])
    rows = db.execute("SELECT cost FROM starts WHERE role=? AND model=? AND effort=? "
                      "ORDER BY rowid DESC LIMIT 8", key)
    return [row[0] for row in rows]


def review_packet(root, state, task, proposal, previous):
    """Return one bounded first read or the correction against that exact read."""
    from difflib import unified_diff
    from lts_research.lts.preflight import proposal_bytes

    check(task["role"] == "proof_reviewer" and task.get("candidateDigest"),
          "Reserve an independent reviewer with a pinned candidate first.")
    raw = proposal_bytes(root, state, proposal)
    check(len(raw) <= 12000, "Use a bounded proposal for compact review.")
    sha = proposal["sha256"]
    body = raw.decode("utf-8")
    packet = dict(sha256=sha, format="full", content=body)
    if "packetDigest" not in task:
        check(previous is None and sha == task["candidateDigest"], "First read must match the reservation.")
    else:
        check(isinstance(previous, dict) and previous.get("sha256") == task["packetDigest"],
              "Supply the exact last disclosed proposal.")
        old = proposal_bytes(root, state, previous)
        check(sha != task["packetDigest"], "Unchanged proposal. Send a question only.")
        # Preserve CRs and final newlines, even in a newline-only edit.
        patch = "\n".join(unified_diff(old.decode("utf-8").split("\n"), body.split("\n"),
                                       "previous", "current", n=2, lineterm=""))
        diff = dict(sha256=sha, base=task["packetDigest"], format="diff", content=patch)
        if len(canonical(diff)) < len(canonical(packet)):
            packet = diff
    task["packetDigest"] = task["candidateDigest"] = sha
    return packet


def revise(state, req, now, root):
    fields(req, ("session", "task", "thread", "finalTurn", "snapshot", "balance", "delta"),
           ("requirements", "proposal", "previous"))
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
    remaining = (round_remaining(state) if state.get("sharedBudget") else
                 min(task["workTokens"], task["reserved"] - measured["charged"]))
    check(remaining is None or remaining > 0, "No tokens left in this reservation.")
    graph, _ = read_snapshot(Path(text(req["snapshot"])), state["snapshot"])
    check(graph.open(state["target"])["pin"] == state["pin"], "Target changed.")
    if task["role"] == "proof_reviewer" and not task.get("requirementsDigest"):
        task["requirementsDigest"] = digest(text(req.get("requirements")).encode())
    else:
        check("requirements" not in req, "Independent requirements may be recorded only once.")
    delta = text(req["delta"])
    check(len(delta) <= 1500, "Send only the changed facts and the remaining question.")
    check("proposal" in req or "previous" not in req, "A previous file needs a proposal.")
    packet = None
    if "proposal" in req:
        check(len(delta) <= 400, "Give one specific objection or review question.")
        packet = review_packet(root, state, task, req["proposal"], req.get("previous"))
    key = " ".join(delta.casefold().split())
    fingerprint = digest(canonical([key, packet["sha256"]]) if packet else key.encode())
    sent = task.setdefault("revisions", [])
    check(fingerprint not in sent, "Duplicate follow-up.")
    sent.append(fingerprint)
    task["lastRevision"] = req["finalTurn"]
    brief = dict(task=req["task"], previous=req["finalTurn"], pin=state["pin"], delta=delta,
                 remaining=remaining, deadline=task["deadline"])
    if packet:
        brief["untrustedProposal"] = packet
    return dict(thread=task["thread"], task=req["task"], message=canonical(brief).decode(),
                remaining=remaining, startupTokens=0, dispatched=False)
