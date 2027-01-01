"""One exact private squash. No official client, fork, or public write."""
from lts_research.memory.archive_merge import _commit
from lts_research.memory.archive_remote import HISTORY, MAIN, blob_id, oid
from lts_research.config import check
from lts_research.ledger import canonical, digest


def publish(source, base, parent, files, title):
    """Call only with a verified private Remote and explicit auto-merge authority."""
    check(base in (MAIN, HISTORY) and files and source.head(base) == oid(parent),
          "Refresh the private base before proposing changes.")
    before = source.tree(parent, full=True)
    patch = {p: ("100644", blob_id(b)) for p, b in files.items()}
    check(all(p not in before or before[p][0] == "100644" for p in patch),
          "Unexpected mode in archive.")
    expected = before | patch
    if expected == before:
        return dict(verified=True, unchanged=True, merge=parent)
    branch = "vault/" + digest(canonical([base, parent, patch]))[:24]
    result = source.proposal(base, parent, branch, title, files)
    head, number = oid(result["head"]), result["pr"]
    check(type(number) is int and number > 0, "Invalid private PR number.")
    url = f"/pulls/{number}"
    pr = source.api(url)
    for side in ("base", "head"):
        repo = pr[side]["repo"]
        check(repo["id"] == source.identity and repo["full_name"] == source.repo
              and repo["private"] is True, "Private repository identity changed.")
    check(pr["number"] == number and pr["state"] == "open" and pr["draft"] is False
          and pr["base"]["ref"] == base and pr["base"]["sha"] == parent
          and pr["head"]["ref"] == branch and pr["head"]["sha"] == head
          and pr.get("mergeable") is not False, "Private PR scope or base changed.")
    previous, tree = _commit(source, head)
    check(previous == parent and source.tree(head, full=True) == expected,
          "Unexpected private changes.")
    source.verify(source.identity)
    check(source.head(base) == parent, "Private base advanced.")
    reply = source.api(url + "/merge", dict(sha=head, merge_method="squash"), method="PUT")
    check(reply["merged"] is True, "Private merge unconfirmed. Reconcile before retrying.")
    merge = oid(reply["sha"])
    check(_commit(source, merge) == (parent, tree) and source.head(base) == merge,
          "Inspect the private squash and base before proceeding.")
    return dict(verified=True, pr=number, head=head, merge=merge, parent=parent)
