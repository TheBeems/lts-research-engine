"""Verify and squash one private round. Never merge a contribution or an LTS PR."""
from contextlib import closing
from time import sleep

from lts_research.memory import shared
from lts_research.memory.archive_remote import ArchiveUnavailable, MAIN, blob_id, oid
from lts_research.config import check, parse


def _pull(source, number, key, head, *, previous=None):
    check(type(number) is int and number > 0, "Invalid archive PR.")
    for delay in (1, 2, 4, None):
        pr = source.api(f"/pulls/{number}")
        if not previous or pr["head"]["sha"] != previous or delay is None:
            break
        # After a fast-forward GitHub can briefly serve the old PR. Retry only the read.
        sleep(delay)
    for side in ("base", "head"):
        repo = pr[side]["repo"]
        check(repo["id"] == source.identity and repo["full_name"] == source.repo and repo["private"] is True,
              "Archive PR repository changed.")
    check(pr["number"] == number and pr["base"]["ref"] == MAIN and pr["head"]["ref"] == "round/" + key
          and pr["head"]["sha"] == head, "Archive PR scope changed.")
    return pr


def _commit(source, sha, previous=None):
    commit = source.api("/git/commits/" + oid(sha))
    parents = [oid(p["sha"]) for p in commit["parents"]]
    check(commit["sha"] == sha and parents and parents[:-1] == ([oid(previous)] if previous else []),
          "Unexpected archive history.")
    return parents[-1], oid(commit["tree"]["sha"])


def _expected(source, parent, row):
    before = source.tree(parent, full=True)
    tree = {p: sha for p, (mode, sha) in before.items() if mode == "100644"}
    files = shared.indexed_files(source, row, tree)
    check(all(p not in before for p in files), "Unexpected archive entry.")
    return before | {p: ("100644", blob_id(data)) for p, data in files.items()}


def refresh_index(db, root, cfg, source, row, receipt, save):
    """Explicit backlog repair. Only cross a chain of locally verified round squashes."""
    head, key = oid(receipt["head"]), row["id"]
    branch = "round/" + key
    current = source.head(MAIN)
    previous = receipt.get("previous")
    if not previous:
        parent, _ = _commit(source, head)
        if current == parent:
            return receipt
        pr = _pull(source, receipt["pr"], key, head)
        if pr["merged"] is True:
            return receipt
        # A conflicting PR can still report its original base after the live ref advances.
        # The live ref must independently trace back to the topic parent below.
        check(pr["state"] == "open" and pr["draft"] is False and pr["base"]["sha"] in (parent, current)
              and source.tree(head, full=True) == _expected(source, parent, row), "Unexpected old archive PR.")
        records = db.execute("SELECT receipt FROM archive_queue WHERE repo=? AND receipt IS NOT NULL", (cfg["id"],))
        chain = {r["merge"]: r["parent"] for (raw,) in records if (r := parse(raw)).get("verified")
                 and r.get("merge") and r.get("parent")}
        cursor = current
        while cursor != parent:
            check(cursor in chain, "Archive advanced outside verified round merges.")
            cursor = chain.pop(cursor)
        check(shared.config(root) == cfg, "Archive policy changed.")
        source.verify(cfg["id"])
        files = shared.indexed_files(source, row, source.tree(current))
        previous = head
        head = source.create_commit(current, "docs(round): refresh private index", files, previous=previous)
        receipt = dict(receipt, head=head, previous=previous)
        save(receipt)  # Persist both identities before changing the remote ref.
    if source.head(branch) == previous:
        check(_commit(source, head, previous)[0] == current
              and source.tree(head, full=True) == _expected(source, current, row)
              and source.head(MAIN) == current and shared.config(root) == cfg,
              "Unexpected refreshed archive tree.")
        source.api("/git/refs/heads/" + branch, dict(sha=head, force=False), method="PATCH")
    return receipt


def _sync(root, cfg, source, row):
    snapshot = shared.sync(root, cfg, source)
    head = snapshot["heads"][MAIN]
    tree = source.tree(head, full=True)
    from .problems import layout
    files = shared.round_files(row, layout(tree))
    check(all(tree.get(p) == ("100644", blob_id(data)) for p, data in files.items() if not p.endswith("/problem.json")),
          "Round changed after merge.")
    check(source.head(MAIN) == head, "Archive changed during verification.")
    from lts_research.memory import reviews
    return reviews.flush(root, cfg, source, head)


def finish(root, cfg, source, row, receipt, save):
    """A persisted PR receipt also lets us recover a lost merge or sync response."""
    key = row["id"]
    check(cfg.get("autoMerge") is True and cfg["autoPR"] is True and source.repo == cfg["repo"]
          and source.identity == cfg["id"] and shared.config(root) == cfg, "Archive policy changed.")
    shared.round_files(row)
    if receipt["status"] == "archived" and "pr" not in receipt:
        return dict(status="archived", head=_sync(root, cfg, source, row), verified=True)
    number, head = receipt["pr"], oid(receipt["head"])
    parent, tree = _commit(source, head, receipt.get("previous"))
    actual_tree = source.tree(head, full=True)
    expected = _expected(source, parent, row)
    check(actual_tree == expected, "Archive PR contains unexpected changes.")
    source.verify(cfg["id"])
    pr = _pull(source, number, key, head, previous=receipt.get("previous"))
    merge = receipt.get("merge")
    if merge is not None:
        check(pr["merged"] is True, "Previously confirmed merge changed. Reconcile the receipt.")
    if pr["merged"] is False:
        check(pr["state"] == "open" and pr["draft"] is False and pr.get("mergeable") is not False
              and pr["base"]["sha"] == parent and source.head(MAIN) == parent,
              "Archive PR closed, conflicted or based on an older index.")
        check(shared.config(root) == cfg, "Archive policy changed.")
        try:
            response = source.api(f"/pulls/{number}/merge", dict(sha=head, merge_method="squash"),
                                  method="PUT")
            check(response["merged"] is True, "Archive merge was not confirmed.")
            merge = oid(response["sha"])
        except ArchiveUnavailable:
            # Observe the PR before deciding whether a lost reply represents a failure.
            pass
        pr = _pull(source, number, key, head)
    check(pr["state"] == "closed" and pr["merged"] is True, "Archive PR requires reconciliation.")
    actual = oid(pr["merge_commit_sha"])
    check((merge is None or actual == merge) and _commit(source, actual) == (parent, tree),
          "Unexpected archive squash commit.")
    # Persist the exact squash independently of local indexing and review sync.
    if "merge" not in receipt:
        save(dict(receipt, status="merged", parent=parent, merge=actual, verified=False))
    synced = _sync(root, cfg, source, row)
    return dict(receipt, status="archived", parent=parent, merge=actual, synced=synced, verified=True)
