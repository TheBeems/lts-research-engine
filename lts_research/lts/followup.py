"""Read-only remote observation of submitted PRs. Never resubmit, edit or close."""
from contextlib import closing, contextmanager
import re
import sqlite3
from threading import Event, Thread
from time import time

from lts_research.lts import github_evidence as evidence
from lts_research import project
from lts_research.config import ConfigError, check, parse
from lts_research.lts.github_backoff import Cooldown
from lts_research.ledger import canonical
from lts_research.lts.network import as_purpose
from lts_research.lts.verification import Outcomes, Scope, backoff

UNAVAILABLE = (ConfigError, OSError, sqlite3.Error, ValueError, TypeError, KeyError, IndexError, AttributeError)


def observe(scope, blob, permissions, get):
    """Discover the latest attempt and separately check landing, including server-side merges."""
    adapter = evidence.Pull(permissions, scope, get)
    pr = adapter.verify_head()
    check(re.fullmatch("[a-f0-9]{40}", blob) and adapter.blob == blob, "Changed PR content.")
    check(pr["state"] in ("closed", "open") and type(pr["merged"]) is bool, "Invalid PR status.")
    result = dict(proof="unconfirmed", merge="merged" if pr["merged"] else pr["state"],
                  landing="unconfirmed", credit=None, points=None)
    if pr["merged"]:
        commit = pr["merge_commit_sha"]
        check(pr["state"] == "closed" and re.fullmatch("[0-9a-f]{40}", commit), "Unconfirmed merge.")
        result["commit"] = commit
        try:
            item = adapter.read(f"contents/{scope.path}?ref={commit}")
            if item["path"] == scope.path and item["type"] == "file":
                result["landing"] = "exact" if item["sha"] == blob else "different"
        except UNAVAILABLE:
            pass  # Landing and the official file verdict have separate evidence.
    try:
        result.update(check_proof(adapter))
    except UNAVAILABLE:
        result["checker"] = "unavailable"
    again = adapter.verify_head()
    check(all(again.get(k) == pr.get(k) for k in ("state", "merged", "merge_commit_sha")),
          "Changed PR during observation.")
    return result


def check_proof(adapter):
    scope = adapter.scope
    runs = adapter.read("actions/workflows/check-proof.yml/runs?event=pull_request&head_sha="
                        + scope.head + "&per_page=100")
    check(runs["total_count"] == len(runs["workflow_runs"]) <= 100, "Incomplete run list.")
    matches = [r for r in runs["workflow_runs"] if r["display_title"] == f"check-proof #{scope.pr}"]
    if not matches:
        return dict(checker="awaiting-run")
    latest = max(matches, key=lambda r: r["id"])
    reader = evidence.GitHub(adapter.permissions, scope, latest["id"], latest["run_attempt"], adapter.get)
    event, _ = reader.poll()
    check(reader.blob == adapter.blob, "PR file changed during verification.")
    ledger = Outcomes(scope)
    ledger.observe(event)
    note = ledger.explain()["state"]["proof"]
    return dict(proof=note["value"], evidence=note["evidence"], run=note["run"], attempt=note["attempt"],
                artifactDigest=event.get("artifactDigest"), diagnostic=(note["diagnostic"] or "")[:1500])


def next_action(result):
    verdict = result["proof"]
    if result["merge"] == "merged":
        return "Confirm credit and points separately. Review any conflicting verdict."
    if result["merge"] == "closed":
        return "Review closure. Do not resend."
    if result.get("checker") == "awaiting-run":
        return "No matching run visible for this head. Check the official queue. Do not push or resubmit."
    if verdict in ("checker_fault", "infrastructure"):
        return "Upstream check failed without a verdict. Await a recheck or ask a maintainer. Do not push or resubmit."
    if verdict == "rejected":
        if result["diagnostic"].lower().startswith("already proved:"):
            return "Check the earlier proof and replacement rules before further work."
        return "Review the diagnostic and independently check any repair on this same PR before requesting a push."
    if verdict == "accepted":
        return "Await merge and attribution."
    return "Await official evidence. Continue with another eligible target."


def saved(root):
    path = project.local(root, "vault/delivery.sqlite")
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='observations'").fetchone():
            return []
        return [parse(row[0]) for row in db.execute("SELECT data FROM observations ORDER BY rowid")]


@as_purpose("background")
def refresh(root, permissions, *, get=evidence.github, clock=time, active=lambda: True):
    """One bounded pass. Never hold the delivery journal while reading upstream."""
    from lts_research.lts.delivery_session import status
    evidence.authorize_read(permissions)
    path = project.local(root, "vault/delivery.sqlite")
    if not path.exists():
        return
    previous = {r["session"]: r for r in saved(root)}
    wait = Cooldown(project.local(root, "workspace/github-wait-v1.sqlite"))
    def allowed():
        check(active(), "Observation ended.")
        evidence.authorize_read(permissions)

    def read(url):
        from lts_research.lts.network import guarded
        allowed()
        with guarded(allowed):
            return get(url)

    def fetch(url):
        return wait.call(read, url)

    def due(item):
        return previous.get(item["session"], {}).get("nextRead", 0)

    ready = [i for i in status(root) if i.get("submitted") is True and i["stage"] == "monitor"
             and i.get("wiki") in ("closed", "offline") and i.get("desk") in ("released", "settled")
             and due(i) is not None and due(i) <= clock()]
    for item in sorted(ready, key=due)[:4]:
        if not active():
            return
        sid = item["session"]
        old = previous.get(sid)
        scope = Scope(item["pr"], item["head"], item["path"])
        try:
            blob = item.get("blob")
            if not blob:
                from lts_research.memory.shared import blob_id
                from lts_research.ledger import digest
                raw = project.local(root, item["file"]).read_bytes()
                check(digest(raw) == item["sha256"], "Changed local file.")
                blob = blob_id(raw)
            result = observe(scope, blob, permissions, fetch)
            result["nextAction"] = next_action(result)
        except UNAVAILABLE:
            result = dict(proof="unconfirmed", merge="unknown", landing="unconfirmed", credit=None,
                          points=None, nextAction="Recheck the exact PR, head and official evidence. Do not resend.")
        if not active():
            return
        evidence.authorize_read(permissions)
        repeats = old["unchanged"]+1 if old and old["result"] == result else 0
        done = (result["merge"] == "closed" or result["landing"] == "exact") and result["proof"] in (
            "accepted", "rejected")
        now = int(clock())
        data = dict(session=sid, scope=vars(scope), result=result, observed=now, unchanged=repeats,
                    nextRead=None if done else now+backoff(repeats))
        if result["proof"] in ("accepted", "rejected"):
            data["lastVerdict"] = dict(result=result, observed=now)
        elif old and old["scope"] == vars(scope) and "lastVerdict" in old:
            data["lastVerdict"] = old["lastVerdict"]
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS observations(id TEXT PRIMARY KEY, data BLOB)")
            current = db.execute("SELECT summary FROM individual WHERE id=?", (sid,)).fetchone()
            prior = db.execute("SELECT data FROM observations WHERE id=?", (sid,)).fetchone()
            if current and parse(current[0]) == item and (parse(prior[0]) if prior else None) == old:
                db.execute("INSERT OR REPLACE INTO observations VALUES(?,?)", (sid, canonical(data)))


@contextmanager
def background(root, deadline, enabled):
    """One optional worker. Closing the budget window prevents any further reads."""
    from lts_research import journey, preferences
    from lts_research.store import Store
    stop, wake = Event(), Event()
    worker = None

    def active():
        return not stop.is_set() and time() < deadline

    def permissions():
        with Store(project.settings(root), readonly=True) as db:
            run = db.bind({})
        check(run["permissions"]["storage"] == "vault"
              and preferences.approval(root, run, journey.receipt(root)) == ("autonomous", True),
              "Periodic follow-up disabled.")
        return run["permissions"]

    def watch():
        while active():
            wake.clear()
            try:
                refresh(root, permissions, active=active)
            except UNAVAILABLE:
                return  # Receipts stay in the journal for an explicit refresh.
            wake.wait(15)

    def notify():
        nonlocal worker
        if enabled and active() and project.local(root, "vault/delivery.sqlite").exists():
            if worker is None or not worker.is_alive():
                from contextvars import copy_context
                worker = Thread(target=copy_context().run,args=(watch,),daemon=True)
                worker.start()
            else:
                wake.set()

    try:
        yield notify
    finally:
        stop.set()
        wake.set()
