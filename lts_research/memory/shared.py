"""Opt-in shared history. Treat all imported records as untrusted discovery hints."""
from contextlib import closing
from datetime import datetime, timezone
import re
import sqlite3

from lts_research.memory.archive_remote import HISTORY, MAIN, Remote, blob_id, name
from lts_research.config import ConfigError, check, fields, parse
from lts_research.ledger import canonical, digest
from lts_research.project import local

RECORD = re.compile(r"rounds/([A-Za-z0-9_-]+)/record\.json")
ENTRY = re.compile(r"evidence/((?:proofs|reductions|statements)/[A-Za-z0-9_.-]+)/archive\.json")
HINTS = ("method", "outcome", "failure", "next", "lemmas")
SAFE = (ConfigError, OSError, sqlite3.Error, KeyError, ValueError, TypeError, IndexError)


def config(root):
    path = local(root, ".lts/shared.json")
    if not path.exists():
        return None
    data = parse(path.read_bytes())
    fields(data, ("repo", "id", "autoPR"), ("autoMerge", "researchNotes"))
    check(type(data.get("researchNotes", False)) is bool, "Invalid research note permission.")
    name(data["repo"])
    check(type(data["id"]) is int and type(data["autoPR"]) is bool, "Invalid archive binding.")
    check(type(data.get("autoMerge", False)) is bool and (not data.get("autoMerge") or data["autoPR"]),
          "Automatic merging requires automatic private PRs.")
    return data


def network(permissions):
    check(permissions["storage"] == "vault" and permissions["network"]
          and permissions["providers"].get("github-evidence") == "eligible",
          "The archive requires writable history, network and GitHub evidence.")


def remote(cfg, permissions):
    network(permissions)
    return Remote(cfg["repo"], cfg["id"])


def problem(target):
    return identity(target)[0]


def identity(target):
    """Canonical whole problem and ordered reduction path across Vault/LTS IDs."""
    parts = target.removesuffix(".lean").split("/")
    if parts[0] == "contributions" and len(parts) > 2:
        parts = parts[1:]
    prefixed = parts[0] in ("extra", "catalogue", "proofs", "reductions", "statements") and len(parts)>1
    if prefixed:
        parts = parts[1:]
    step = lambda p: re.fullmatch(r"[RH]\d+(?:\.[RH]\d+)*",p,re.I)
    if len(parts)==1 or all(step(p) for p in parts[1:]):
        name, tail = ".".join(parts), ()
    elif prefixed:
        # Historical non-reduction subpaths still share the parent root, but
        # remain distinct exact identities rather than fabricated R/H steps.
        name, tail = parts[0], tuple(parts[1:])
    else:
        name, tail = parts[-1], ()
    pieces = re.split(r"\.(?=[RH]\d+(?:\.|$))", name, maxsplit=1, flags=re.I)
    root = re.sub(r"^(?:oeis-)?(a\d{6})$", r"oeis-\1", pieces[0], flags=re.I)
    leaf = tuple(p.upper() for p in pieces[1].split(".")) if len(pieces)>1 else ()
    return root.casefold(), leaf+tail


def within(candidate, target, scope="exact"):
    root, path = identity(target)
    other, branch = identity(candidate)
    return root == other and (scope == "family" or branch == path or
                              scope == "branch" and branch[:len(path)] == path)


def extract(path, raw):
    obj = parse(raw)
    match = RECORD.fullmatch(path)
    if match:
        check(obj["id"] == match[1], "Wrong archive round.")
        row = {k: obj.get(k) for k in (*HINTS, "target", "revision", "tokens", "verification", "profile")}
        if obj.get("origin") == "dot-checkpoint-v1":
            row.update(origin=obj["origin"], checkpoint=obj["checkpoint"]["path"])
        elif obj.get("origin") == "dot-observer-v1":
            row["origin"] = obj["origin"]
    else:
        stem = ENTRY.fullmatch(path)[1]
        check(obj["path"] == stem + ".lean" and re.fullmatch("[0-9a-f]{64}", obj["sha256"]),
              "Invalid contribution record.")
        row = dict(target=stem, revision=obj.get("revision"), verification=obj.get("official"),
                   outcome=obj["status"], method="contribution", tokens=None)
    check(isinstance(row["target"], str) and 0 < len(row["target"]) <= 2048, "Missing archive target.")
    check(all(v is None or isinstance(v, str) for k, v in row.items() if k not in ("lemmas", "tokens")),
          "Invalid research fields.")
    check(row["tokens"] is None or type(row["tokens"]) is int and row["tokens"] >= 0, "Invalid tokens.")
    check(row.get("lemmas") is None or isinstance(row["lemmas"], list)
          and all(isinstance(s, str) for s in row["lemmas"]), "Invalid lemma references.")
    if "," in row["target"]:
        row["verification"] = "mixed round; inspect the exact file"
    return row


def cache(root, cfg, write=False):
    path = local(root, f"vault/shared-{cfg['id']}.sqlite")
    for suffix in ("-journal", "-wal", "-shm"):
        local(root, "vault/" + path.name + suffix)
    if not write:
        return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    return sqlite3.connect(path)


def sync(root, cfg, source):
    """Both refs advance together. Reuse an unchanged tree or a validated row by Git blob."""
    changed = removed = 0
    with closing(cache(root, cfg, True)) as db, db:
        # Keep the previous committed snapshot readable during long network reads.
        check(db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",),
              "Shared Vault cache requires a local filesystem with SQLite WAL support.")
        db.execute("BEGIN IMMEDIATE")
        heads = {b: source.head(b) for b in (HISTORY, MAIN)}
        db.execute("CREATE TABLE IF NOT EXISTS refs(branch TEXT PRIMARY KEY, sha TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS records(path TEXT PRIMARY KEY, sha TEXT, branch TEXT, data BLOB)")
        db.execute("CREATE TABLE IF NOT EXISTS targets(root TEXT, path TEXT, PRIMARY KEY(root,path))")
        from lts_research.memory import dossier
        identity_ready = db.execute("SELECT 1 FROM sqlite_master WHERE name='canonical_target_v1'").fetchone()
        if not identity_ready:
            db.execute("DELETE FROM targets")
            for path, raw in db.execute("SELECT path,data FROM records"):
                for target in extract(path, raw)["target"].split(","):
                    db.execute("INSERT OR IGNORE INTO targets VALUES(?,?)", (problem(target.strip()), path))
            db.execute("CREATE TABLE canonical_target_v1(version INTEGER PRIMARY KEY)")
            db.execute("INSERT INTO canonical_target_v1 VALUES(1)")
        old = dict(db.execute("SELECT branch,sha FROM refs"))
        indexed = (db.execute("SELECT 1 FROM sqlite_master WHERE name='dossier_schema'").fetchone()
                   and db.execute("SELECT 1 FROM dossier_schema WHERE version=5").fetchone())
        dot_ready = db.execute("SELECT 1 FROM sqlite_master WHERE name='pending_dot'").fetchone()
        manifest = db.execute("SELECT 1 FROM sqlite_master WHERE name='annotations'").fetchone()
        history_tree = None
        for branch, head in heads.items():
            initialized = db.execute("SELECT 1 FROM sqlite_master WHERE name='research'").fetchone()
            if old.get(branch) == head and (branch != HISTORY or initialized and indexed and dot_ready and manifest):
                continue
            tree = source.tree(head)
            if branch == HISTORY:
                from lts_research.memory import dot_vault
                from lts_research.research import research_notes
            pattern = RECORD if branch == HISTORY else ENTRY
            wanted = {k: v for k, v in tree.items() if pattern.fullmatch(k)}
            prior = dict(db.execute("SELECT path,sha FROM records WHERE branch=?", (branch,)))
            for path in prior.keys() - wanted.keys():
                db.execute("DELETE FROM records WHERE path=?", (path,))
                db.execute("DELETE FROM targets WHERE path=?", (path,))
                removed += 1
            for path, sha in wanted.items():
                if prior.get(path) == sha:
                    continue
                raw = source.blob(sha)
                row = extract(path, raw)
                if branch == HISTORY and "checkpoint" in row:
                    dot_vault.projection_paths(tree, path, row["checkpoint"])
                db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?)", (path, sha, branch, raw))
                db.execute("DELETE FROM targets WHERE path=?", (path,))
                for target in row["target"].split(","):
                    db.execute("INSERT OR IGNORE INTO targets VALUES(?,?)", (problem(target.strip()), path))
                changed += 1
            if branch == HISTORY:
                history_tree = tree
                projected = dot_vault.sync_rounds(db, source, tree, cfg)
                research_notes.sync(db, source, tree, projected)
                dossier.sync_files(db, source, tree)
            db.execute("INSERT OR REPLACE INTO refs VALUES(?,?)", (branch, head))
        if not indexed or heads != old or not dot_ready:
            dossier.build(db)
        # Rebuild only derived local structural rows whose admitted blobs
        # changed, including an old cache on its next ordinary sync.
        from lts_research.research import structural_recall
        try:
            structural_recall.sync_cached(db)
        except structural_recall.SAFE:
            pass  # Optional metadata cannot block the normal archive sync.
        from lts_research.memory import reviews
        pulled = reviews.receive(root, db, source, history_tree)
        stale = None
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='generations'").fetchone():
            stale = sum(e["state"] == "stale" for e in reviews.latest(root, db))
        count = db.execute("SELECT count(*) FROM records").fetchone()[0]
        total, pending = db.execute("SELECT count(*), count(card) FROM pending_dot").fetchone()
        coverage = dict(projected=db.execute("SELECT count(*) FROM dot_rounds").fetchone()[0], pending=pending)
        if total > pending:
            coverage["invalid"] = total - pending
    return dict(heads=heads, dot=coverage, fetched=changed, removed=removed, records=count, annotationsFetched=pulled, staleReviews=stale)


def history(root, cfg, target):
    with closing(cache(root, cfg)) as db:
        hits = []
        for path, sha, raw in db.execute(
                "SELECT path,sha,data FROM targets JOIN records USING(path) WHERE root=? "
                "ORDER BY records.rowid DESC LIMIT 4", (problem(target),)):
            check(blob_id(raw) == sha, "Corrupt cached record. Rebuild the archive cache.")
            row = extract(path, raw)
            short = {k: v[:150] for k, v in row.items() if isinstance(v, str) and v}
            short["lemmas"] = [s[:80] for s in (row.get("lemmas") or [])[:3]]
            hits.append(dict(short, path=path, blob=sha, status="revalidate"))
        return dict(matches=hits[:3], more=len(hits) > 3, verified=False)


def insights(root, cfg):
    """Describe historical methods without training, ranking or imputing outcomes."""
    with closing(cache(root, cfg)) as db:
        result, checkpoints, dot_observations = [], [], []
        for path, sha, raw in db.execute("SELECT path,sha,data FROM records WHERE branch=? ORDER BY path", (HISTORY,)):
            check(blob_id(raw) == sha, "Corrupt cache.")
            row = extract(path, raw)
            item = dict(path=path, **{k: row[k] for k in ("method", "profile", "tokens",
                        "failure", "outcome", "verification")})
            if row.get("origin") == "dot-checkpoint-v1":
                checkpoints.append(dict(item, origin=row["origin"], checkpoint=row["checkpoint"]))
            elif row.get("origin") == "dot-observer-v1":
                dot_observations.append(dict(item, origin=row["origin"]))
            else:
                result.append(item)
        groups = {}
        for item in result:
            k = (item["profile"], item["method"])
            g = groups.setdefault(k, dict(strategy=k[0], method=k[1], rounds=0, measured=0,
                                          measuredTokens=0, totalTokens=None))
            g["rounds"] += 1
            if item["tokens"] is not None:
                g["measured"] += 1
                g["measuredTokens"] += item["tokens"]
        for group in groups.values():
            if group["measured"] == group["rounds"]:
                group["totalTokens"] = group["measuredTokens"]
        return dict(observations=result, checkpointObservations=checkpoints,
                    byMethod=list(groups.values()), policyChanged=False,
                    **({"dotRoundObservations": dot_observations} if dot_observations else {}))


def brief(root, permissions, target, refresh=True):
    if permissions["storage"] == "none":
        return None
    cfg = config(root)
    if not cfg:
        return None
    status = "cached"
    if refresh:
        try:
            sync(root, cfg, remote(cfg, permissions))
            status = "current"
        except SAFE:
            status = "stale"
    try:
        prior = history(root, cfg, target) if target else {}
    except SAFE:
        return dict(status="unavailable", verified=False)
    return dict(prior, status=status)


def redact(summary):
    fields(summary, HINTS)
    check(isinstance(summary["lemmas"], list) and len(summary["lemmas"]) <= 6, "Invalid lemma list.")
    for value in [summary[k] for k in HINTS[:-1]] + summary["lemmas"]:
        check(isinstance(value, str) and 0 < len(value) <= 500 and value.isprintable()
              and not re.search(r"(?i)(?:gh[pousr]_|github[-_ ]pat|bearer |lease[=:]|[A-Z]:[\\/]|/users/|/home/|token=)",
                                value), "Provide only sanitized research notes.")
    return summary


def checkpoint(state, summary, tokens):
    def utc(t):
        return datetime.fromtimestamp(t, timezone.utc).isoformat()
    target = state["target"] or state.get("exploration", {}).get("key", "discovery")
    row = dict(id=digest(state["id"].encode())[:24], target=target,
               revision=state["revision"], mode=state["mode"], profile=state["strategy"],
               started=utc(state["start"]), ended=utc(state["end"]), tokens=tokens,
               verification="unconfirmed")
    if tokens is None and "tasks" in state:
        from lts_research.research.sessions import coverage
        row["coverage"] = coverage(state)
    if summary is not None:
        row.update(redact(summary))
    else:
        row.update(method=state["strategy"], outcome="Closed without research notes", lemmas=[])
    if len(row["target"]) > 2048:
        row["target"] = "sha256-" + digest(row["target"].encode())
    check(re.fullmatch(r"[a-zA-Z0-9_./-]+", row["target"]), "Unsupported target.")
    return row


def round_files(row):
    key = row["id"]
    check(re.fullmatch("[0-9a-f]{24}", key), "Invalid checkpoint.")
    path = f"rounds/{key}/record.json"
    row = dict(row)
    note = row.pop("research", None)
    attempts = row.pop("attempts", [])
    diary = row.pop("observerDiary", None)
    raw = canonical(row) + b"\n"
    if row.get("origin") == "dot-checkpoint-v1":
        p = row["checkpoint"]
        report = (f"# Dot checkpoint {key}\n\nTarget: `{row['target']}`\n\n"
                  "Unverified research checkpoint; no native session, token or Evolve metrics are asserted.\n\n"
                  f"Claim (unverified):\n\n    {row['outcome']}\n\n"
                  f"Exact artifact: [immutable checkpoint](../../{p['path']})\n\n"
                  "See [record](record.json) for scope.\n").encode()
    elif row.get("origin") == "dot-observer-v1":
        report = (f"# Dot observed round {key}\n\nTarget: `{row['target']}`\n\n"
                  "External coordinator observations only; no native session or inferred official verdict.\n\n"
                  f"See [record](record.json) for exact scope and [immutable outcome evidence](../../supplements/{key}/).\n").encode()
    else:
        report = f"# {key}\n\n{row['target']}\n\n{row['outcome']}\n\nSee [record](record.json) for scope.\n".encode()
    extra = {}
    if note:
        from lts_research.research.research_notes import files
        extra = files(row, note)
        report += b"\n[Research notes and next test](results.md)\n"
    if diary:
        extra[f"rounds/{key}/observer.md"] = diary.encode()
        report += b"\n[Private diary](observer.md)\n"
    if "selection" in row:
        report += b"\n## Desk assignments\n"
        for index, item in enumerate(row["selection"], 1):
            line = f"\n    {index}. {item['route']} {item['target']} {item['stage']} | {item['reason']}\n"
            report += line.encode()
            if "record" in item:
                report += f"\n[Attempt {index}](../{item['record']}/report.md)\n".encode()
    for child in attempts:
        check("attempts" not in child and child["id"] != key, "Invalid nested checkpoint.")
        files = round_files(child)
        check(extra.keys().isdisjoint(files), "Duplicate attempt.")
        extra.update(files)
    return {path: raw, f"rounds/{key}/report.md": report, **extra}


def index_line(row):
    key = row["id"]
    tokens = row["tokens"] if row["tokens"] is not None else "unknown"
    date = (row.get("started") or row.get("ended") or "unknown")[:10]
    label = "Dot "+key if row.get("origin") in ("dot-checkpoint-v1", "dot-observer-v1") else key
    return (f"| [{label}](rounds/{key}/) | {date} | {row['target']} | "
            f"[Report](rounds/{key}/report.md) | — | [Record](rounds/{key}/record.json) | {tokens} |")


def indexed_files(source, row, tree, *, navigation=True):
    key = row["id"]
    files = round_files(row)
    prefixes = tuple(f"rounds/{r['id']}/" for r in (row, *row.get("attempts", [])))
    check(not any(p.startswith(prefixes) for p in tree), "Existing archive directory.")
    if "README.md" in tree:
        index = source.blob(tree["README.md"]).decode()
        from lts_research.memory.round_index import update
        pages = update(index, [(key, index_line(row))],
                       lambda p: source.blob(tree[p]).decode() if p in tree else None)
        files.update({p: text.encode() for p, text in pages.items()})
    if navigation:
        # Derived navigation is optional, never a publication/recovery gate.
        from lts_research.memory import problem_navigation
        try:
            plan = problem_navigation.incremental(tree, lambda branch, p: source.blob(tree[p], limit=problem_navigation.MAX_SOURCE),
                                                  source.repo, files)
            files.update(plan["files"])
        except (*SAFE, AttributeError, RecursionError):
            pass
    return files


def submit_round(source, row):
    key = row["id"]
    files = round_files(row)
    head = source.head(HISTORY)
    tree = source.tree(head)
    if f"rounds/{key}/record.json" in tree:
        check(all(tree.get(k) == blob_id(data) for k, data in files.items()), "Conflicting round.")
        return dict(status="archived", head=head)
    files = indexed_files(source, row, tree)
    return source.proposal(HISTORY, head, "round/" + key, "docs(round): record " + key, files)
