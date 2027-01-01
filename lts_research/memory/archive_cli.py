"""CLI for the opt-in private research archive."""
from contextlib import closing, contextmanager, nullcontext
from pathlib import Path
import sqlite3

from lts_research.memory import shared, problems
from lts_research.memory.archive_remote import LEAN, MAIN, Remote, blob_id, oid
from lts_research.config import ConfigError, check, fields, parse
from lts_research.ledger import canonical, digest
from lts_research.project import local
from lts_research.store import Store


def commands(groups):
    group = groups.add_parser("archive", help="optional private GitHub archive")
    actions = group.add_subparsers(dest="action", required=True)
    link = actions.add_parser("connect")
    link.add_argument("repo", help="OWNER/lts-research-vault")
    link.add_argument("--auto-pr", action="store_true", help="allow private round PRs at close")
    link.add_argument("--auto-merge", action="store_true", help="verify and squash private round PRs at close")
    actions.add_parser("auto-merge", help="change future automatic round merges").add_argument(
        "policy", choices=("on", "off"))
    actions.add_parser("research-notes", help="opt into detailed private reports").add_argument(
        "policy", choices=("on", "off"))
    for action in ("disconnect", "sync", "observe", "pending"):
        actions.add_parser(action)
    actions.add_parser("status").add_argument("--online", action="store_true")
    fill = actions.add_parser("backfill")
    fill.add_argument("--apply", action="store_true")
    fill.add_argument("--batch", type=int, default=100)
    exchange = actions.add_parser("review-transfer")
    exchange.add_argument("direction", choices=("pull", "push"))
    exchange.add_argument("head")
    exchange.add_argument("ids", nargs="+")
    review = actions.add_parser("review-link")
    review.add_argument("pair", nargs="*")
    review.add_argument("--kind")
    review.add_argument("--reason")
    review.add_argument("--share", action="store_true", help="Queue this decision for private archive")
    review.add_argument("--state", choices=("proposed", "confirmed", "rejected", "withdrawn"), default="proposed")
    context = actions.add_parser("context")
    context.add_argument("target")
    context.add_argument("--page", type=int, default=0)
    mode = context.add_mutually_exclusive_group()
    mode.add_argument("--lines", action="store_true")
    mode.add_argument("--summary", action="store_true", help="Read scoped conclusions with source pins")
    lookup = actions.add_parser("lookup")
    lookup.add_argument("target")
    lookup.add_argument("--page", type=int, default=0)
    lookup.add_argument("--scope", choices=("exact", "branch", "family"), default="exact")
    options = lookup.add_mutually_exclusive_group()
    options.add_argument("--query", help="one literal phrase in the optional note index")
    options.add_argument("--full", action="store_true", help="include unverified private research text")
    search = actions.add_parser("find", help="offline IDs, PRs, phrases, history and skips")
    search.add_argument("target")
    search.add_argument("--all", action="store_true")
    reconcile = actions.add_parser("reconcile", help="refresh explicitly selected private outcomes")
    reconcile.add_argument("numbers", type=int, nargs="+")
    reconcile.add_argument("--handle", help="also read official outcomes for this public handle")
    actions.add_parser("catalog", help="publish verified private navigation")
    actions.add_parser("overview", help="compact problem overview from existing private dossier cache").add_argument("target")
    supplement = actions.add_parser("supplement")
    supplement.add_argument("record")
    supplement.add_argument("files", nargs="+")
    seal = actions.add_parser("seal", help="reviewed contribution to private main only")
    seal.add_argument("path")
    seal.add_argument("file")
    seal.add_argument("evidence")
    follow = actions.add_parser("followups")
    follow.add_argument("snapshot", type=Path)
    follow.add_argument("evidence", type=Path)
    follow.add_argument("--owner", required=True)
    flush = actions.add_parser("flush")
    flush.add_argument("key")
    flush.add_argument("--merge", action="store_true", help="verify and squash this exact round under auto-merge")
    flush.add_argument("--refresh-index", action="store_true", help="include earlier verified round merges")
    for action in ("stage", "gate"):
        cmd = actions.add_parser(action)
        cmd.add_argument("path", help="upstream path, e.g. reductions/example.R1.lean")
        cmd.add_argument("file", type=Path)
        if action == "stage":
            cmd.add_argument("evidence", type=Path)
        else:
            cmd.add_argument("pr", type=int)


def queue(db, cfg, state, summary, tokens, *, root=None):
    row = shared.checkpoint(state, summary, tokens)
    if root and cfg.get("researchNotes") and row["target"] != "discovery":
        from lts_research.research.research_notes import collect
        try:
            note = collect(root, state["id"], row, state.get("lesson"),
                           tasks=state.get("tasks", {}).values())
            if note:
                row["research"] = note
        except (*shared.SAFE, AttributeError, RecursionError):
            row["researchOmitted"] = True  # A malformed supplement must not lose the checkpoint.
    db.execute("CREATE TABLE IF NOT EXISTS archive_queue(id TEXT PRIMARY KEY, repo INTEGER, "
               "record BLOB, receipt BLOB)")
    db.execute("INSERT INTO archive_queue VALUES(?,?,?,NULL)", (row["id"], cfg["id"], canonical(row)))
    return row["id"]


@contextmanager
def archive_lock(root):
    """Serialize private publication and replay independently of campaign records."""
    path = local(root, "vault/archive-lock.sqlite")
    local(root, "vault/archive-lock.sqlite-journal")
    with closing(sqlite3.connect(path, timeout=0)) as db:
        try:
            db.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            raise ConfigError("Archive busy. Check archive pending and retry after the current operation.") from exc
        yield


def pending(root, cfg, source=None, key=None, *, merge=False, refresh=False):
    with archive_lock(root) if key is not None else nullcontext():
        return flush_locked(root, cfg, source, key, merge=merge, refresh=refresh)


def flush_locked(root, cfg, source, key, *, merge=False, refresh=False):
    check(not refresh or merge, "Index refresh requires an explicit round merge.")
    path = local(root, "vault/sessions.sqlite")
    if not path.exists():
        check(key is None, "Missing checkpoint.")
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='archive_queue'").fetchone():
            check(key is None, "Missing checkpoint.")
            return []
        if key is None:
            rows = db.execute("SELECT id,receipt FROM archive_queue WHERE repo=?", (cfg["id"],))
            return [dict(key=k, receipt=parse(r) if r else None) for k, r in rows]
        row = db.execute("SELECT record,receipt FROM archive_queue WHERE id=? AND repo=?", (key, cfg["id"])).fetchone()
        check(row is not None, "No checkpoint for this repository.")
        checkpoint = parse(row[0])
        check(key == checkpoint["id"], "Wrong queued round.")
        if ("observerDiary" in checkpoint or "research" in checkpoint
                or any("research" in r for r in checkpoint.get("attempts", []))):
            check(cfg.get("researchNotes") and shared.config(root) == cfg, "Research notes disabled.")

        def save(receipt):
            with db:
                db.execute("UPDATE archive_queue SET receipt=? WHERE id=? AND repo=?",
                           (canonical(receipt), key, cfg["id"]))

        receipt = parse(row[1]) if row[1] else None
        if merge:
            check(cfg.get("autoMerge") is True and shared.config(root) == cfg,
                  "Enable automatic private merges before using --merge.")
        if receipt and receipt["status"] == "merged" and not merge:
            return receipt
        if not merge or not receipt:
            if receipt and receipt.get("verified"):
                return receipt
            receipt = shared.submit_round(source, checkpoint)
            save(receipt)
        if merge:
            from lts_research.memory.archive_merge import finish
            if refresh and receipt["status"] == "proposed":
                from lts_research.memory.archive_merge import refresh_index
                receipt = refresh_index(db, root, cfg, source, checkpoint, receipt, save)
            receipt = finish(root, cfg, source, checkpoint, receipt, save)
            save(receipt)
            if receipt.get("verified") and cfg.get("researchNotes") and refresh:
                # The authoritative receipt is durable before optional page work.
                from . import vault_catalog
                affected = {shared.problem(r["target"]) for r in
                            [checkpoint,*checkpoint.get("attempts",[]),*checkpoint.get("selection",[])]
                            if r.get("target")}
                try:
                    receipt = dict(receipt,navigation=vault_catalog.refresh(root,cfg,source,selected=affected))
                except shared.SAFE:
                    receipt = dict(receipt,navigation=dict(verified=False,nextAction="refresh-index-only"))
        return receipt


def contribution_files(source, tree, path, body, metadata):
    problems.changes(tree, {})
    folders = problems.layout(tree)
    code, record = problems.contribution(path, digest(body), folders)
    files = {code: body, record: canonical(metadata) + b"\n"}
    info = problems.folder(path, folders)+"/problem.json"
    if info not in tree:
        files[info] = problems.descriptor(path)
    return files


def review(data, path, body):
    fields(data, ("path", "sha256", "revision", "author", "reviewer", "review", "scope", "verification"))
    check(data["path"] == path and data["sha256"] == digest(body) and data["review"] == "approved",
          "Review does not approve these exact bytes.")
    oid(data["revision"])
    check(all(isinstance(v, str) and v.strip() and v.isprintable() and len(v) <= 1000 for v in data.values())
          and data["author"].strip().casefold() != data["reviewer"].strip().casefold(),
          "Record independent review, provenance, scope and verification.")


def contribution(source, args):
    path = args.path
    check(LEAN.fullmatch(path), "One upstream Lean path required.")
    body = args.file.read_bytes()
    check(0 < len(body) <= 524288, "Unsupported contribution size.")
    from lts_research.lts.preflight import require_path
    require_path(body, path)
    head = source.head(MAIN)
    tree = source.tree(head)
    folders = problems.layout(tree)
    code, record = problems.contribution(path, digest(body), folders)
    if args.action == "stage":
        meta = parse(args.evidence.read_bytes())
        review(meta, path, body)
        if record in tree:
            prev = parse(source.blob(tree[record]))
            check(prev["path"] == path and prev["sha256"] != digest(body), "Reconcile this existing review.")
        meta["status"] = "reviewed"
        files = contribution_files(source, tree, path, body, meta)
        return source.proposal(MAIN, head, "review/" + digest(path.encode() + body)[:24],
                               "docs(vault): archive " + path, files)
    check(args.pr > 0 and tree.get(code) == blob_id(body) and record in tree, "Exact archive required.")
    meta = parse(source.blob(tree[record]))
    check(meta.pop("status") == "reviewed", "Historical or already submitted. Reconcile separately.")
    meta.pop("supersedes", None)
    review(meta, path, body)
    pr = source.api(f"/pulls/{args.pr}")
    check(pr["merged"] is True and pr["base"]["ref"] == MAIN
          and pr["base"]["repo"]["full_name"] == source.repo, "Unmerged private review.")
    merge = oid(pr["merge_commit_sha"])
    commit = source.api("/git/commits/" + merge)
    check(len(commit["parents"]) == 1, "Require a squash merge.")
    after = source.tree(merge)
    before = source.tree(commit["parents"][0]["sha"])
    changed = {p for p in set(before) | set(after) if before.get(p) != after.get(p)}
    check({code, record} <= changed <= {code, record, problems.folder(path, folders)+"/problem.json"}
          and after.get(record) == tree[record] and after.get(code) == tree[code]
          and source.head(MAIN) == head, "Stale or mixed archive evidence.")
    return dict(archiveVerified=True, publicAuthorized=False, path=path, sha256=digest(body), merge=merge)


def execute(args):
    root = args.project
    check(root, "Select a private project.")
    action = args.action
    from lts_research.document import update
    if action == "disconnect":
        update(root, archive=None)
        return dict(enabled=False)
    with Store(args.config_dir) as db:
        p = db.bind({})["permissions"]
    check(p["storage"] != "none", "History disabled.")
    if action == "connect":
        check(not shared.config(root), "Disconnect before changing repository or write policy.")
        shared.network(p)
        src = Remote(args.repo)
        cfg = dict(repo=src.repo, id=src.identity, autoPR=args.auto_pr)
        if args.auto_merge:
            cfg.update(autoPR=True, autoMerge=True)
        result = shared.sync(root, cfg, src)
        update(root, archive=cfg, localOnly=False, create=("archive",))
        return dict(result, **cfg)
    if action == "overview":
        from lts_research.research.context import brief
        return brief(root,p,args.target)
    cfg = shared.config(root)
    check(cfg, "Connect the private archive first.")
    if action == "context":
        from lts_research.research.context import brief
        check(args.page >= 0, "Use a non-negative page.")
        return brief(root, p, args.target, page=args.page, detail=args.lines,
                     summary=getattr(args, "summary", False))
    if action == "review-link":
        from lts_research.memory.reviews import review
        check(not args.pair or p["storage"] == "vault", "Writable history required.")
        return review(root, cfg, args)
    if action == "backfill":
        from lts_research.memory.backfill import run
        check(not args.apply or p["storage"] == "vault", "Writable history required.")
        return run(root, cfg, args.apply, args.batch)
    if action == "status":
        from lts_research.lts.coverage import status
        return status(root, cfg, shared.remote(cfg, p) if args.online else None)
    if action == "research-notes":
        from lts_research import onboarding
        onboarding.require_closed(root)
        if args.policy == "on":
            shared.remote(cfg, p)
            cfg["researchNotes"] = True
        else:
            cfg.pop("researchNotes", None)
        update(root, archive=cfg)
        return cfg
    if action == "auto-merge":
        from lts_research import onboarding
        onboarding.require_closed(root)
        check(cfg["autoPR"], "Automatic private PRs must be enabled first.")
        if args.policy == "on":
            shared.remote(cfg, p)
            cfg["autoMerge"] = True
        else:
            cfg.pop("autoMerge", None)
        update(root, archive=cfg)
        return cfg
    if action == "followups":
        from lts_research.research.continuations import followups
        from lts_research.lts.target_cli import read_snapshot, require_snapshot
        require_snapshot(p)
        graph, pin = read_snapshot(args.snapshot)
        return followups(root, cfg, graph, pin, parse(args.evidence.read_bytes()), args.owner)
    if action == "find":
        from lts_research.memory.dossier import find
        return find(root, p, args.target, expand=args.all)
    if action == "seal":
        from lts_research.memory.vault_seal import seal
        return seal(root, p, args.path, local(root, args.file).read_bytes(),
                    parse(local(root, args.evidence).read_bytes()))
    if action == "lookup":
        page = getattr(args, "page", 0)
        check(page >= 0, "Use a non-negative page.")
        if getattr(args, "query", None) is not None:
            from lts_research.memory.dossier import find
            result = find(root, p, args.query, expand=True)
            scope = getattr(args, "scope", "exact")
            targets = (args.target,)
            if scope == "family" and result.get("matches"):
                with closing(shared.cache(root,cfg)) as db:
                    targets = problems.members(db,args.target)
            scoped = [h for h in result.get("matches", []) if
                      any(shared.within(h["target"], target, scope) for target in targets)]
            if scoped:
                return dict(matches=scoped[page*3:page*3+3], more=len(scoped) > (page+1)*3, verified=False, status="cached")
            return dict(matches=[], more=False, status=result.get("status","unavailable"))
        from lts_research.research.research_notes import selected
        from lts_research.memory.dossier import find
        result = shared.history(root, cfg, args.target)
        result["dossier"] = find(root, p, args.target, expand=True)
        cards = result["dossier"].get("matches", [])
        result["dossier"].update(matches=cards[page*3:page*3+3], more=len(cards)>(page+1)*3)
        notes = selected(root, p, args.target, full=getattr(args, "full", False))
        if notes:
            result["research"] = notes
        return result
    if action == "observe":
        check(p["learning"] in ("observe", "evolve"), "Learning off.")
        return shared.insights(root, cfg)
    if action == "pending":
        check(p["storage"] == "vault", "Writable history required.")
        return pending(root, cfg)
    src = shared.remote(cfg, p)
    if action in ("reconcile", "catalog", "supplement"):
        from lts_research.memory import vault_catalog, vault_events
        if action == "reconcile":
            return vault_events.reconcile(root, cfg, src, args.numbers, args.handle)
        if action == "catalog":
            return vault_catalog.refresh(root, cfg, src)
        tree = src.tree(src.head(MAIN))
        matches = [k for k in tree if problems.NOTE.fullmatch(k) and problems.NOTE.fullmatch(k)[1]==args.record]
        check(len(matches)==1, "Select one exact research attempt.")
        target = problems.decode(src.blob(tree[matches[0]]))["target"]
        files = {}
        folders = problems.layout(tree)
        for filename in args.files:
            path = local(root, filename)
            check(Path(filename).parts[0] in ("reports", "proofs") and path.is_file()
                  and path.stat().st_size <= 240000, "Select a specific research file.")
            data = path.read_bytes()
            vault_events.attachment(args.record, path.name, data)
            name = problems.asset(target, args.record+"-"+path.name, digest(data), folders)
            check(name not in files, "Duplicate supplement name.")
            files[name] = data
        result = vault_events.apply(root, cfg, src, files)
        return dict(result, navigation=vault_catalog.refresh(root, cfg, src))
    if action == "review-transfer":
        from lts_research.memory.reviews import transfer
        return transfer(root, cfg, src, args)
    if action == "sync":
        return shared.sync(root, cfg, src)
    if action == "flush":
        return pending(root, cfg, src, args.key, merge=args.merge, refresh=args.refresh_index)
    return contribution(src, args)
