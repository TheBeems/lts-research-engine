"""Versioned, private status updates. Never publish an imported instruction."""
from contextlib import closing
from datetime import datetime, timezone
import re
import subprocess

from lts_research.memory import dossier, shared, problems
from lts_research.memory.archive_remote import MAIN, LEAN, oid, blob_id
from lts_research.config import check, parse
from lts_research.ledger import canonical, digest
from lts_research.lts.network import github_cli
from lts_research.project import local
from lts_research.memory.vault_publish import publish
from lts_research.lts.verification import UPSTREAM


def github(pr):
    check(type(pr) is int and pr > 0, "Invalid upstream PR.")
    def get(suffix):
        try:
            result = github_cli(["gh", "api", "--hostname", "github.com",
                                     f"repos/{UPSTREAM}/pulls/{pr}"+suffix],
                                    invoke=subprocess.run,capture_output=True, check=True, timeout=35)
        except subprocess.SubprocessError as exc:
            from lts_research.config import ConfigError
            raise ConfigError("Public PR unavailable. Reconcile before retrying.") from exc
        return parse(result.stdout)
    info = get("")
    paths = get("/files?per_page=2")
    check(info["number"] == pr and info["base"]["repo"]["full_name"] == UPSTREAM
          and info["changed_files"] == len(paths) == 1 and paths[0]["status"] in ("added", "modified")
          and LEAN.fullmatch(paths[0]["filename"]), "Ambiguous public file.")
    check(get("")["head"]["sha"] == info["head"]["sha"], "PR changed while reading.")
    return dict(pr=pr, path=paths[0]["filename"], blob=oid(paths[0]["sha"]), head=oid(info["head"]["sha"]),
                github="merged" if info["merged"] else info["state"],
                merge=oid(info["merge_commit_sha"]) if info["merged"] else None)


def attachment(key, path, data):
    from lts_research.research.research_notes import safe
    check(re.fullmatch("[a-f0-9]{24}", key) and re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*\.(?:md|mjs|js|py|lean|json)", path)
          and len(data) <= 240000, "Expected a bounded project note or script.")
    safe(data.decode())
    check(not re.search(rb"(?i)\b[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\b", data),
          "Remove local identifiers.")
    return path


def record(source, row, previous, folders=None):
    """Avoid duplicate events after retries. Never change a historical object."""
    current = {k: v for k, v in row.items() if k != "at"}
    if previous:
        old = {k: v for k, v in previous.items() if k != "at"}
        if folders:
            old["source"] = problems.resolve(old["source"],folders)
        if current == old:
            return {}
    now = datetime.now(timezone.utc).isoformat()
    check(not previous or previous["at"] < now, "Check clock and outcome order.")
    raw = canonical(dossier.validate_event(dict(current, at=now))) + b"\n"
    return {problems.timeline(row, folders): raw}


def events(db):
    rows = []
    for sha, raw in db.execute("SELECT sha,data FROM supplements"):
        check(blob_id(raw) == sha, "Corrupt outcome.")
        rows.append(dossier.validate_event(parse(raw)))
    return {e["pr"]:e for e in sorted(problems.status(rows), key=lambda e:e["at"])}


def tracker(handle):
    from lts_research.lts.public_evidence import desk_get
    check(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}", handle), "Expected a public handle.")
    data = parse(desk_get("/api/pending?handle="+handle))
    result = {}
    for row in data["submissions"]:
        pr = row["pr"]
        if row.get("url") == f"https://github.com/{UPSTREAM}/pull/{pr}" and row.get("state") in (
                "sent", "verdict", "accepted", "rejected"):
            check(type(pr) is int and pr not in result, "Ambiguous tracker entry.")
            result[pr] = row
    return result


def combine(event, listing):
    """A PR merge is not by itself a credit or file verdict."""
    pr = event["pr"]
    row = listing.get(pr)
    if not row or row.get("id") != event["path"].split("/")[-1][:-5]:
        return event
    observed = dict(event["observed"])
    if row["state"] == "accepted" and event["github"] == "merged":
        observed["verdict"] = "accepted"
        if row.get("meaning") == "Accepted: merged and credited":
            observed["credit"] = "awarded"
        if type(row.get("points")) is int and row["points"] >= 0:
            observed["points"] = row["points"]
    return dict(event, observed=observed, tracker=row["state"])


def differences(root, db, cfg):
    """Read the pinned Vault snapshot and local receipts. A cache entry never authorizes an action."""
    from lts_research.lts.mcp_outcomes import identity
    local_items, archived, contributions = {}, {}, {}
    def collect(items, key, target):
        for item in items:
            if item.get("stage") == "submitted" and item.get("receipt"):
                target[identity(item)] = key

    for f in local(root, "vault/chat").glob("????????-*.json"):
        diary = parse(local(root, "vault/chat/"+f.name).read_bytes())
        if diary.get("binding") == cfg:
            collect(diary["items"], f.stem, local_items)
    for path, branch, raw in db.execute("SELECT path,branch,data FROM records"):
        row = parse(raw)
        if shared.SESSION.fullmatch(path):
            collect(row.get("selection", ()), path, archived)
        elif branch == MAIN and shared.ENTRY.fullmatch(path):
            contributions[row["path"]] = row["sha256"]
    # Old compact selections omitted the revision. Only pair the same PR in
    # the same round. Never treat the missing field as a verified version.
    incomplete = []
    for key, session in list(local_items.items()):
        short = (*key[:3], None)
        parent = next((p for p in archived.values() if p.endswith("/"+digest(("chat/"+session).encode())[:24]+".json")), None)
        if (key[3] and key not in archived and archived.get(short) == parent
                and key[0].startswith(UPSTREAM.lower()+"#")
                and sum(k[:3] == key[:3] for k in local_items) == 1):
            incomplete.append(dict(source=parent, local=session, receipt=key[0], target=key[1], revision=key[3]))
            del local_items[key]
            del archived[short]
    latest = events(db)
    pending = []
    def missing(source, other):
        return sorted([dict(source=path, receipt=key[0], target=key[1], revision=key[3])
                       for key, path in source.items() if key not in other], key=canonical)
    return dict(archiveOnly=missing(archived, local_items), localOnly=missing(local_items, archived),
                missingRevision=sorted(incomplete, key=canonical),
                missingOrChangedFile=sorted(pr for pr, row in latest.items()
                                            if contributions.get(row["path"]) != row["sha256"]),
                withoutEvent=sorted(set(contributions)-{row["path"] for row in latest.values()}),
                pending=[p for p, invalid in pending if not invalid],
                invalid=[p for p, invalid in pending if invalid], authority=False)


def capture(root, cfg, source, numbers=None, read=github, listing=None):
    """Only the local lead's recorded upstream receipts supply a public PR number."""
    files = {}
    with closing(shared.cache(root, cfg)) as db:
        previous = events(db)
        records = dict(db.execute("SELECT path,data FROM records"))
    folder = local(root, "vault/chat")
    found = set()
    main = source.head(MAIN)
    tree = source.tree(main)
    folders = problems.layout(tree)
    for f in sorted(folder.glob("*.json")):
        diary = parse(local(root, "vault/chat/"+f.name).read_bytes())
        if not diary.get("closed") or diary.get("binding") != cfg:
            continue
        key = digest(("chat/"+f.stem).encode())[:24]
        parent = next((p for p in records if p.endswith("/"+key+".json")), None)
        if parent not in records:
            continue
        archived = parse(records[parent])
        for n, item in enumerate(diary["items"], 1):
            if item["stage"] != "submitted":
                continue
            m = re.search(r"https://github\.com/"+re.escape(UPSTREAM)+r"/pull/([1-9]\d*)\b", item["receipt"])
            if not m:
                continue
            pr = int(m[1])
            if numbers and pr not in numbers:
                continue
            saved = archived["selection"][n-1]
            check(saved["receipt"] == item["receipt"] and pr not in found, "Reconcile duplicate or changed receipt.")
            found.add(pr)
            live = read(pr)
            path = live["path"]
            _, review_path = problems.contribution(path, "0"*64, folders)
            meta = records.get(review_path)
            code = problems.contribution(path,parse(meta)["sha256"], folders)[0] if meta else None
            if not meta or tree.get(code) != live["blob"]:
                old = previous.get(pr)
                check(old and old["head"] == live["head"] and old["path"] == path
                      and old.get("blob") == live["blob"],
                      f"PR {pr} requires a fresh exact private review and file.")
                if meta:
                    check(code in tree and digest(source.blob(tree[code])) == parse(meta)["sha256"],
                          "Private file hash differs.")
                checksum = old["sha256"]
            else:
                checksum = parse(meta)["sha256"]
                check(digest(source.blob(tree[code])) == checksum, "Private file hash differs.")
            outcome = diary.get("outcomes", {}).get(str(n), {})
            observed = {}
            for field in ("verdict", "lean", "credit", "points"):
                reference = outcome.get(field+"Evidence", outcome.get("evidence", ""))
                if field in outcome and live["head"] in reference:
                    observed[field] = outcome[field]
            event = dict(live, source=next(p for p in records if p.endswith("-"+saved["record"]+".md")),
                         target=saved["target"], sha256=checksum, observed=observed)
            if previous.get(pr, {}).get("head") == live["head"]:
                prev = previous[pr]
                if "tracker" in prev:
                    event["tracker"] = prev["tracker"]
                event["observed"] = {**prev["observed"], **observed}
            files.update(record(source, combine(event, listing or {}), previous.get(pr), folders))
    check(not numbers or set(numbers) == found, "Missing archived chat receipt.")
    check(source.head(MAIN) == main, "Private main changed during refresh.")
    return files


def apply(root, cfg, source, files):
    check(cfg.get("autoPR") and cfg.get("autoMerge") and cfg.get("researchNotes")
          and cfg == shared.config(root), "Private updates require approved detailed archiving.")
    if not files:
        return dict(unchanged=True)
    base = source.head(MAIN)
    tree = source.tree(base)
    problems.changes(tree, {})
    folders = problems.layout(tree)
    for path, raw in files.items():
        if problems.EVENT.fullmatch(path):
            event = dossier.validate_event(parse(raw))
            check(problems.timeline(event, folders) == path, "Wrong timeline.")
            if path in tree:
                before = source.blob(tree[path])
                history = [dossier.validate_event(parse(line)) for line in before.splitlines()]
                check(history and event["at"] > history[-1]["at"], "Refresh newer evidence.")
                files[path] = before + raw
        else:
            check("/artifacts/" + digest(raw) + "/" in path and path not in tree, "Invalid attachment.")
    result = publish(source, MAIN, base, files, "docs(vault): record private follow-up evidence")
    try:
        shared.sync(root, cfg, source)
    except shared.SAFE:
        return dict(result, indexVerified=False, nextAction="refresh-index-only")
    return result

def reconcile(root, cfg, source, numbers, handle=None):
    from lts_research.memory.vault_catalog import refresh
    check(cfg.get("autoMerge") and cfg.get("researchNotes"), "Detailed automatic archiving disabled.")
    shared.sync(root, cfg, source)
    files = capture(root, cfg, source, numbers, listing=tracker(handle) if handle else None)
    result = apply(root, cfg, source, files)
    if result.get("indexVerified") is False:
        return dict(events=len(files), update=result, navigation=dict(verified=False, nextAction="refresh-index-only"))
    try:
        families = {shared.problem(parse(line)["target"]) for path,raw in files.items()
                    if path.endswith("/events.jsonl") for line in raw.splitlines()}
        navigation = refresh(root, cfg, source, selected=families or None)
    except shared.SAFE:
        navigation = dict(verified=False, nextAction="refresh-index-only")
    return dict(events=len(files), update=result, navigation=navigation)
