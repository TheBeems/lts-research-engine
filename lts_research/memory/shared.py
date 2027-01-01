"""Opt-in shared history. Treat all imported records as untrusted discovery hints."""
from contextlib import closing
from datetime import datetime, timezone
import re
import sqlite3

from lts_research.memory.archive_remote import MAIN, Remote, blob_id, name
from lts_research.config import ConfigError, check, fields, parse
from lts_research.ledger import canonical, digest
from lts_research.project import local

from .problems import NOTE as RECORD, REVIEW as ENTRY, SESSION
HINTS = ("method", "outcome", "failure", "next", "lemmas")
# Reported observations only. Never interpret evidence text as a receipt or a path.
OBSERVATIONS = ("assumptions", "extent", "failed", "survives", "evidence", "proofStatus")
SAFE = (ConfigError, OSError, sqlite3.Error, KeyError, ValueError, TypeError, IndexError)


def config(root, settings=None):
    from lts_research.document import load
    data = (settings or load(root)).get("archive")
    if data is None:
        return None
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
    match = RECORD.fullmatch(path) or SESSION.fullmatch(path)
    if match:
        check(obj["id"] == match[1], "Wrong archive round.")
        row = {k: obj.get(k) for k in (*HINTS, "target", "revision", "tokens", "verification", "profile")}
        if obj.get("origin") == "dot-checkpoint-v1":
            from . import problems
            row.update(origin=obj["origin"], checkpoint=problems.resolve(
                obj["checkpoint"]["path"],problems.location(path)))
        elif obj.get("origin") == "dot-observer-v1":
            row["origin"] = obj["origin"]
    else:
        stem = obj["path"].removesuffix(".lean")
        check(ENTRY.fullmatch(path) and re.fullmatch("[0-9a-f]{64}", obj["sha256"]),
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
    path = local(root, f"vault/problems-{cfg['id']}.sqlite")
    for suffix in ("-journal", "-wal", "-shm"):
        local(root, "vault/" + path.name + suffix)
    if not write:
        return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    return sqlite3.connect(path)


def sync(root, cfg, source):
    from .snapshot import sync as index
    return index(root, cfg, source)


def history(root, cfg, target):
    from . import problems
    with closing(cache(root, cfg)) as db:
        hits = []
        families = problems.members(db,target)
        params = ",".join("?" for _ in families)
        for path, sha, raw in db.execute(
                f"SELECT path,sha,data FROM targets JOIN records USING(path) WHERE root IN ({params}) "
                "ORDER BY root=? DESC,records.rowid DESC LIMIT 4", (*families,problem(target))):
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
        for path, sha, raw in db.execute("SELECT path,sha,data FROM records WHERE branch=? ORDER BY path", (MAIN,)):
            check(blob_id(raw) == sha, "Corrupt cache.")
            if ENTRY.fullmatch(path):
                continue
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
    if target:
        from lts_research.research.context import brief as reading
        result = reading(root, permissions, target, summary=True)
        if "synthesis" in result:
            prior.update(synthesis=result["synthesis"], sourceRefs=result["refs"])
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


def round_files(row, folders=None):
    from .problems import files
    from lts_research.research.research_notes import validate
    for entry in (row,*row.get("attempts",())):
        if "research" in entry:
            record = {k:v for k,v in entry.items() if k not in ("research","attempts","observerDiary")}
            validate(entry["research"],entry["target"],blob_id(canonical(record)+b"\n"))
    return files(row, folders)


def indexed_files(source, row, tree):
    from .problems import changes, layout
    return changes(tree, round_files(row, layout(tree)))


def submit_round(source, row):
    head = source.head(MAIN)
    tree = source.tree(head)
    patch = indexed_files(source, row, tree)
    if not patch:
        return dict(status="archived", head=head)
    return source.proposal(MAIN, head, "round/" + row["id"], "docs(vault): save attempt", patch)
