"""One authorized write by the trusted lead. Never load a transport from a project."""
from contextlib import closing
import sqlite3
from time import time

from lts_research.lts import delivery_cli
from lts_research import journey, onboarding, preferences, project
from lts_research.research import sessions
from lts_research.config import check
from lts_research.ledger import digest
from lts_research.store import Store


def authority(root, sid, spec, evidence):
    state = onboarding.last(root)
    check(state and not state["closed"] and state["id"] == sid
          and state["target"] == evidence["target"] and state["revision"] == evidence["revision"]
          and time() < state["deadline"], "Require a current session on the exact assignment.")
    with Store(project.settings(root)) as db:
        run = db.bind({})
    if spec["path"].startswith("statements/"):
        check(state.get("periodic") and state["target"] + ".lean" == spec["path"]
              and preferences.statement_approval(root, run, journey.receipt(root)),
              "Require explicit project scope for this statement.")
    check(run["digest"] == state["digest"] and
          preferences.approved(root, run, journey.receipt(root)) == "autonomous",
          "Autonomous delivery has not been confirmed.")
    from lts_research.lts.github_evidence import authorize_read
    authorize_read(run["permissions"])
    review = evidence["review"]
    check(any(task["role"] == "proof_reviewer" and task["status"] == "ok" and
              task.get("candidateDigest") == spec["sha256"] and task.get("thread") == review["reviewer"]
              and task.get("resultDigest") == digest(("APPROVE " + spec["sha256"]).encode())
              and task.get("cost") is not None for task in state["tasks"].values()),
          "Require metered independent review of the exact contribution.")
    check(review["author"] == state["lead"] and not sessions.report(state)["overrun"], "Round budget exceeded.")


def submit(root, sid, spec, evidence, transport, guard):
    """The host supplies current lease, protocol and attribution checks and safe GitHub I/O."""
    delivery_cli.validate(spec)
    authority(root, sid, spec, evidence)
    guard()
    from lts_research.lts.delivery_session import DeliverySession
    verify = transport.verify_main if isinstance(transport, DeliverySession) else None
    payload = delivery_cli.handoff(root, spec, evidence, transport.read, verify_main=verify)
    key = payload["key"]
    with closing(sqlite3.connect(project.local(root, "vault/delivery.sqlite"))) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS dispatch(path TEXT PRIMARY KEY, job TEXT UNIQUE)")
        changed = db.execute("INSERT OR IGNORE INTO dispatch VALUES(?,?)", (spec["path"], key))
        check(changed.rowcount == 1, "Possible previous dispatch. Reconcile this path before any retry.")
    guard()
    authority(root, sid, spec, evidence)
    check(evidence["stop"] is False and time() < evidence["leaseUntil"] and 0 <= time()-evidence["observedAt"] <= 300,
          "Lease or current evidence expired. Reconcile dispatch.")
    delivery_cli.authorize_version(root, spec["path"], delivery_cli.candidate_bytes(root, spec),
                                   evidence["review"], evidence["revision"], evidence["target"],
                                   evidence["observedAt"], authorized=evidence["authorized"])
    number = transport.create_individual(payload)
    check(type(number) is int and number > 0, "Missing receipt. Reconcile this dispatch.")
    result = delivery_cli.journal(root, "resume", key, get=transport.read)
    check(result["stage"] in ("monitor", "closed") and result["pr"] == number,
          "Uncertain submission. Reconcile the journal entry.")
    return dict(job=key, submitted=True, pr=number, head=spec["head"], official=None, credit=None,
                nextAction="Confirm desk and Wiki receipts, monitor the exact head and release the lease.")
