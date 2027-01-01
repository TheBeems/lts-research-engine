"""Private review events scoped to exact source fingerprints."""
from contextlib import closing
from datetime import datetime, timezone
from lts_research.memory import shared
from lts_research.config import check, parse
from lts_research.ledger import canonical, digest
from lts_research.project import local

KINDS = ("uses_method", "uses_lemma", "blocked_by", "refutes", "supersedes", "related_to")


def validate(key, raw):
    import re
    check(len(raw) <= 16384 and digest(raw) == key, "Changed event.")
    event = parse(raw)
    check(set(event) == {"pair", "pins", "kind", "state", "reason", "at"}
          and event["kind"] in KINDS and event["state"] in ("confirmed", "withdrawn", "rejected")
          and len(event["pair"]) == len(event["pins"]) == 2
          and all(re.fullmatch("[0-9a-f]{64}", v) for v in event["pair"]+event["pins"])
          and event["reason"].isprintable() and len(event["reason"]) <= 1500
          and datetime.fromisoformat(event["at"]).tzinfo, "Invalid review.")
    check(canonical(event) == raw, "Noncanonical review.")
    check(event["pair"][0] != event["pair"][1] and event["reason"], "Incomplete review.")
    return event


def receive(root, db, source, tree):
    """Persist the remote manifest so missing local files heal even on unchanged refs."""
    from lts_research.memory.archive_remote import blob_id
    import re
    db.execute("CREATE TABLE IF NOT EXISTS annotations(id TEXT PRIMARY KEY, sha TEXT)")
    if tree is not None:
        found = {}
        for path, sha in tree.items():
            if path.startswith("annotations/v1/"):
                match = re.fullmatch(r"annotations/v1/([0-9a-f]{64})\.json", path)
                check(match, "Invalid annotation path.")
                found[match[1]] = sha
        check(all(found.get(k) == v for k, v in db.execute("SELECT * FROM annotations")),
              "Shared review removed or changed. Reconcile first.")
        db.executemany("INSERT OR IGNORE INTO annotations VALUES(?,?)", found.items())
    pending = []
    for key, sha in db.execute("SELECT * FROM annotations"):
        path = local(root, "vault/reviews/"+key+".json")
        exists = path.exists()
        raw = path.read_bytes() if exists else source.blob(sha, limit=16384)
        check(blob_id(raw) == sha, "Local review conflict.")
        validate(key, raw)
        if not exists:
            pending.append((path, raw))
    for path, raw in pending:
        folder(root).mkdir(exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    return len(pending)


def flush(root, cfg, source, head):
    from types import SimpleNamespace
    queue = local(root, "vault/share-"+str(cfg["id"]))
    if not queue.exists():
        return head
    with closing(shared.cache(root, cfg)) as db:
        current = {digest(canonical(e)) for e in latest(root, db) if e["state"] in
                   ("confirmed", "rejected", "withdrawn")}
        known = {k for k, in db.execute("SELECT id FROM annotations")}
        selected = {k for k in current-known if local(root, f"vault/{queue.name}/{k}").is_file()}
    if selected:
        check(shared.config(root) == cfg, "Archive permission changed.")
        transfer(root, cfg, source, SimpleNamespace(direction="push", head=head, ids=sorted(selected)))
        from lts_research.memory import vault_catalog
        vault_catalog.refresh(root, cfg, source)
        return source.head("research-vault")
    return head


def transfer(root, cfg, remote, args):
    """Transfer only selected event digests. Never glob private data for upload."""
    import re
    from lts_research.memory.archive_remote import HISTORY, blob_id
    from lts_research.memory.vault_publish import publish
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
        validate(key, raw)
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


def latest(root, db, selected=None):
    result = {}
    if folder(root).exists():
        for path in folder(root).glob("*.json"):
            if selected is not None and path.stem not in selected:
                continue
            raw = local(root, "vault/reviews/"+path.name).read_bytes()
            check(path.stem == digest(raw), "Changed review.")
            event = parse(raw)
            pair = event["pair"]
            key = (*pair, event["kind"])
            stamp = datetime.fromisoformat(event["at"])
            prior = datetime.fromisoformat(result[key]["at"]) if key in result else None
            check(prior != stamp or result[key] == event, "Conflicting review decisions.")
            if prior is None or prior < stamp:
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
    from lts_research.memory.backfill import snapshot
    from lts_research.memory.knowledge import VERSION
    with closing(shared.cache(root, cfg)) as db:
        db.execute("BEGIN")
        check(db.execute("SELECT refs FROM generations WHERE version=?", (VERSION,)).fetchone()
              == (snapshot(db),), "Refresh knowledge first.")
        share = getattr(args, "share", False)
        check(not share or (args.pair and args.state != "proposed" and cfg.get("autoMerge")
                            and cfg.get("researchNotes")), "Private decision sharing unavailable.")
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
        if share:
            queue = local(root, "vault/share-"+str(cfg["id"]))
            queue.mkdir(exist_ok=True)
            (queue/digest(raw)).touch(exist_ok=False)
        return dict(event, eventId=digest(raw))
