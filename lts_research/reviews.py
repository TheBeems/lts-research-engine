"""Private review events scoped to exact source fingerprints."""
from contextlib import closing
from datetime import datetime, timezone
from . import shared
from .config import check, parse
from .ledger import canonical, digest
from .project import local

KINDS = ("uses_method", "uses_lemma", "blocked_by", "refutes", "supersedes", "related_to")


def transfer(root, cfg, remote, args):
    """Transfer only selected event digests. Never glob private data for upload."""
    import re
    from .archive_remote import HISTORY, blob_id
    from .vault_publish import publish
    head = remote.head(HISTORY)
    check(args.head == head, "Refresh review base.")
    tree = remote.tree(head)
    changes = {}
    for key in args.ids:
        check(re.fullmatch("[0-9a-f]{64}", key), "Invalid review ID.")
        name = "annotations/v1/"+key+".json"
        path = local(root, "vault/reviews/"+key+".json")
        if args.direction == "push":
            raw = path.read_bytes()
        else:
            check(name in tree, "Missing event.")
            raw = remote.blob(tree[name], limit=16384)
        check(len(raw) <= 16384 and digest(raw) == key, "Changed event.")
        event = parse(raw)
        check(set(event) == {"pair", "pins", "kind", "state", "reason", "at"}
              and event["kind"] in KINDS and event["state"] in ("confirmed", "withdrawn", "rejected")
              and len(event["pair"]) == len(event["pins"]) == 2
              and all(re.fullmatch("[0-9a-f]{64}", v) for v in event["pair"]+event["pins"])
              and event["reason"].isprintable() and len(event["reason"]) <= 1500
              and datetime.fromisoformat(event["at"]).tzinfo, "Invalid review.")
        check(tree.get(name, blob_id(raw)) == blob_id(raw), "Review conflict.")
        if args.direction == "pull":
            folder(root).mkdir(exist_ok=True)
            if not path.exists():
                with path.open("xb") as stream:
                    stream.write(raw)
            check(path.read_bytes() == raw, "Local review conflict.")
        elif name not in tree:
            changes[name] = raw
    check(remote.head(HISTORY) == head, "Review base changed.")
    if changes:
        check(cfg.get("autoMerge") and cfg.get("researchNotes"), "Private merge disabled.")
        result = publish(remote, HISTORY, head, changes, "docs(vault): add selected research annotations")
        current = remote.tree(result["merge"])
        check(all(current.get(n) == blob_id(b) for n, b in changes.items()), "Reconcile annotations.")
        return result
    return dict(checked=len(args.ids), published=False)


def fingerprints(db, pair):
    ids = dict(db.execute("SELECT id,fingerprint FROM facts WHERE id IN (?,?)", pair))
    check(len(ids) == 2, "Select two distinct indexed records.")
    return [ids[i] for i in pair]


def folder(root):
    return local(root, "vault/reviews")


def latest(root, db):
    result = {}
    if folder(root).exists():
        for path in folder(root).glob("*.json"):
            raw = local(root, "vault/reviews/"+path.name).read_bytes()
            check(path.stem == digest(raw), "Changed review.")
            event = parse(raw)
            pair = event["pair"]
            key = (*pair, event["kind"])
            if key not in result or result[key]["at"] < event["at"]:
                result[key] = event
    for event in result.values():
        try:
            valid = fingerprints(db, event["pair"]) == event["pins"]
        except ValueError:
            valid = False
        if not valid:
            event["state"] = "stale"
    return list(result.values())


def review(root, cfg, args):
    from .backfill import snapshot
    from .knowledge import VERSION
    with closing(shared.cache(root, cfg)) as db:
        db.execute("BEGIN")
        check(db.execute("SELECT refs FROM generations WHERE version=?", (VERSION,)).fetchone()
              == (snapshot(db),), "Refresh knowledge first.")
        if not args.pair:
            return dict(reviews=latest(root, db))
        check(len(args.pair) == 2 and args.kind in KINDS and args.reason and
              args.reason.isprintable() and len(args.reason) <= 1500, "Supply pair, relation and source rationale.")
        event = dict(pair=args.pair, pins=fingerprints(db, args.pair), kind=args.kind,
                     state=args.state, reason=args.reason, at=datetime.now(timezone.utc).isoformat())
        raw = canonical(event)
        folder(root).mkdir(exist_ok=True)
        with (folder(root)/(digest(raw)+".json")).open("xb") as stream:
            stream.write(raw)
        return dict(event, eventId=digest(raw))
