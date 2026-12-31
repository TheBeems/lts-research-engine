"""Verify and squash one private round. Never merge a contribution or an LTS PR."""
from contextlib import closing
from time import sleep

from lts_research.memory import shared
from lts_research.memory.archive_remote import ArchiveUnavailable, HISTORY, blob_id, oid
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
    check(pr["number"] == number and pr["base"]["ref"] == HISTORY and pr["head"]["ref"] == "round/" + key
          and pr["head"]["sha"] == head, "Archive PR scope changed.")
    return pr


def _commit(source, sha, previous=None):
    commit = source.api("/git/commits/" + oid(sha))
    parents = [oid(p["sha"]) for p in commit["parents"]]
    check(commit["sha"] == sha and parents and parents[:-1] == ([oid(previous)] if previous else []),
          "Unexpected archive history.")
    return parents[-1], oid(commit["tree"]["sha"])


def _expected(source, parent, row, actual=None):
    before = source.tree(parent, full=True)
    check("README.md" not in before or before["README.md"][0] == "100644", "Unexpected index mode.")
    tree = {p: sha for p, (_, sha) in before.items()}
    def expected(navigation):
        files = shared.indexed_files(source, row, tree, navigation=navigation)
        return before | {p: ("100644", blob_id(data)) for p, data in files.items()}
    original = expected(False)
    # Accept an exact original-only archival PR if navigation was unavailable
    # when proposed. Never accept arbitrary extra files.
    return original if actual == original else expected(True)


def refresh_index(db, root, cfg, source, row, receipt, save):
    """Explicit backlog repair. Only cross a chain of locally verified round squashes."""
    head, key = oid(receipt["head"]), row["id"]
    branch = "round/" + key
    current = source.head(HISTORY)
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
              and source.tree(head, full=True) == _expected(source, parent, row, source.tree(head, full=True)), "Unexpected old archive PR.")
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
              and source.tree(head, full=True) == _expected(source, current, row, source.tree(head, full=True))
              and source.head(HISTORY) == current and shared.config(root) == cfg,
              "Unexpected refreshed archive tree.")
        source.api("/git/refs/heads/" + branch, dict(sha=head, force=False), method="PATCH")
    return receipt


def _sync(root, cfg, source, row, *, indexed=False):
    snapshot = shared.sync(root, cfg, source)
    head = snapshot["heads"][HISTORY]
    tree = source.tree(head, full=True)
    files = shared.round_files(row)
    check(all(tree.get(p) == ("100644", blob_id(data)) for p, data in files.items()),
          "Round changed after merge.")
    if indexed or "README.md" in tree:
        from lts_research.memory.round_index import VERSION, page
        check("README.md" in tree and tree["README.md"][0] == "100644", "Round index missing.")
        index = source.blob(tree["README.md"][1]).decode()
        if VERSION in index:
            name = page(row["id"])
            check(name in tree and f"]({name})" in index, "Missing shard.")
            index = source.blob(tree[name][1]).decode()
        check(index.splitlines().count(shared.index_line(row)) == 1,
              "Missing or changed round index entry.")
    path = f"rounds/{row['id']}/record.json"
    with closing(shared.cache(root, cfg)) as db:
        cached = db.execute("SELECT sha,data FROM records WHERE branch=? AND path=?", (HISTORY, path)).fetchone()
        check(cached == (blob_id(files[path]), files[path]), "Cached round differs from the checkpoint.")
        if "research" in row:
            note = files[f"rounds/{row['id']}/research.json"]
            entry = db.execute("SELECT sha,data FROM research WHERE path=?", (path,)).fetchone()
            check(entry == (blob_id(note), note), "Cached research differs from the attachment.")
        for target in row["target"].split(","):
            check(db.execute("SELECT 1 FROM targets WHERE root=? AND path=?",
                             (shared.problem(target.strip()), path)).fetchone(), "Missing archive lookup.")
    check(source.head(HISTORY) == head, "Archive changed during verification.")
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
    expected = _expected(source, parent, row, actual_tree)
    check(actual_tree == expected, "Archive PR contains unexpected changes.")
    source.verify(cfg["id"])
    pr = _pull(source, number, key, head, previous=receipt.get("previous"))
    merge = receipt.get("merge")
    if merge is not None:
        check(pr["merged"] is True, "Previously confirmed merge changed. Reconcile the receipt.")
    if pr["merged"] is False:
        check(pr["state"] == "open" and pr["draft"] is False and pr.get("mergeable") is not False
              and pr["base"]["sha"] == parent and source.head(HISTORY) == parent,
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
    synced = _sync(root, cfg, source, row, indexed="README.md" in expected)
    return dict(receipt, status="archived", parent=parent, merge=actual, synced=synced, verified=True)
