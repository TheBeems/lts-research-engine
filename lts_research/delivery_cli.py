"""Private recovery journal for individual original math PRs. Never writes to GitHub."""
from contextlib import closing
from hashlib import sha1
from pathlib import Path
import re
import sqlite3
from time import time
from urllib.parse import quote

from .config import ConfigError, check, fields, fingerprint, parse
from .github_evidence import authorize_read, github
from .ledger import canonical
from .preflight import require
from .project import local
from .store import Store
from .verification import UPSTREAM, backoff, positive


def commands(groups):
    actions = groups.add_parser("delivery").add_subparsers(dest="action", required=True)
    actions.add_parser("track").add_argument("spec", type=Path)
    actions.add_parser("status")
    resume = actions.add_parser("resume")
    resume.add_argument("key")


def validate(spec):
    fields(spec, ("origin", "owner", "branch", "head", "path", "file", "sha256"))
    check(spec["origin"] == "original" and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}", spec["owner"])
          and spec["owner"].lower() != UPSTREAM.split("/")[0], "Expected an original contribution fork.")
    branch = spec["branch"]
    check(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_./-]{0,149}", branch)
          and all(x and not x.startswith(".") and not x.endswith(".lock") for x in branch.split("/"))
          and ".." not in branch and not branch.endswith(".") and branch not in ("main", "master"),
          "Expected an individual topic branch.")
    check(re.fullmatch(r"[a-f0-9]{40}", spec["head"]) and re.fullmatch(r"[a-f0-9]{64}", spec["sha256"])
          and re.fullmatch(r"(proofs|reductions)/[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*\.lean", spec["path"]),
          "Invalid delivery identity.")


def blob(root, spec):
    validate(spec)
    path = local(root, spec["file"])
    check(path.name == spec["path"].split("/")[-1] and path.is_file() and path.stat().st_size <= 524288,
          "Missing or mismatched local file.")
    raw = path.read_bytes()
    check(require(raw, spec["path"].startswith("reductions/")) == spec["sha256"], "Draft changed.")
    # Git blob identity for comparison with the PR files endpoint.
    return sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()


def inspect(spec, expected, prior, get):
    owner, branch, head = (spec[k] for k in ("owner", "branch", "head"))
    fork = owner + "/open-math-agents"
    url = f"pulls?state=all&head={quote(owner+':'+branch, safe='')}&per_page=2"
    hits = get(UPSTREAM, url)
    check(isinstance(hits, list), "Missing PR list.")
    if len(hits) > 1:
        return "conflict", prior["pr"]
    number = hits[0]["number"] if hits else None
    if hits:
        check(positive(number), "Invalid PR identity.")
    if prior["pr"] and number != prior["pr"]:
        return "conflict", prior["pr"]

    def remote():
        ref = get(fork, "git/ref/heads/" + branch)
        check(ref["ref"] == "refs/heads/" + branch, "Unexpected fork ref.")
        return ref["object"]["sha"]

    if not hits:
        return ("repeat-preflight" if remote() == head else "check-fork"), None
    prior["pr"] = number
    path = f"pulls/{number}"
    pr = get(UPSTREAM, path)
    if (pr["number"] != number or pr["head"]["repo"]["full_name"] != fork
            or pr["head"]["ref"] != branch or pr["base"]["repo"]["full_name"] != UPSTREAM
            or pr["base"]["ref"] != "main"):
        return "conflict", number
    check(pr["state"] in ("closed", "open"), "Unknown PR state.")
    if pr["state"] == "open" and remote() != head:
        return "check-fork", number
    if pr["head"]["sha"] != head:
        if pr["state"] == "closed":
            return "conflict", number
        return "await-sync", number
    files = get(UPSTREAM, path+"/files?per_page=2")
    if (not isinstance(files, list) or pr["changed_files"] != 1 or len(files) != 1 or files[0]["status"] != "added"
            or files[0]["filename"] != spec["path"] or files[0]["sha"] != expected):
        return "conflict", number
    again = get(UPSTREAM, path)
    if (any(again[k] != pr[k] for k in ("number", "state", "changed_files"))
            or again["head"]["sha"] != head or again["head"]["ref"] != branch
            or again["head"]["repo"]["full_name"] != fork or again["base"]["sha"] != pr["base"]["sha"]
            or again["base"]["ref"] != "main" or again["base"]["repo"]["full_name"] != UPSTREAM
            or (pr["state"] == "open" and remote() != head)):
        return "await-sync", number
    return ("monitor" if pr["state"] == "open" else "closed"), number


def journal(root, action, arg=None, *, get=None, clock=time):
    with closing(sqlite3.connect(local(root, "vault/delivery.sqlite"))) as db:
        db.execute("CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, spec BLOB, state BLOB)")
        if action == "status":
            return [parse(row[0]) for row in db.execute("SELECT state FROM jobs ORDER BY rowid")]
        if action == "track":
            blob(root, arg)
            key = fingerprint(arg)
            initial = dict(key=key, path=arg["path"], head=arg["head"], pr=None, stage="reconcile",
                           failures=0, nextRead=0, publicAuthorized=False)
            with db:
                db.execute("INSERT OR IGNORE INTO jobs VALUES(?,?,?)", (key, canonical(arg), canonical(initial)))
        else:
            check(action == "resume", "Unknown operation.")
            key = arg
        row = db.execute("SELECT spec,state FROM jobs WHERE id=?", (key,)).fetchone()
        check(row is not None, "Unknown delivery.")
        spec, state = map(parse, row)
        check(fingerprint(spec) == key, "Delivery identity changed.")
        if action == "track" or state["stage"] == "closed" or clock() < state["nextRead"]:
            return state
        expected = blob(root, spec)
        try:
            stage, number = inspect(spec, expected, state, get)
        except (ConfigError, OSError, KeyError, TypeError, IndexError, ValueError):
            stage, number = "unavailable", state["pr"]
        failures = state["failures"]+1 if stage in ("unavailable", "await-sync", "check-fork") else 0
        delay = backoff(failures-1) if failures else 0
        state.update(stage=stage, pr=number, failures=failures, nextRead=int(clock())+delay)
        with db:
            changed = db.execute("UPDATE jobs SET state=? WHERE id=? AND state=?",
                                 (canonical(state), key, row[1]))
            check(changed.rowcount == 1, "Concurrent recovery. Reload the journal.")
        return state


def execute(args):
    check(args.project, "Select a private project.")
    def permissions():
        with Store(args.config_dir) as db:
            access = db.bind({})["permissions"]
        check(access["storage"] == "vault", "Enable private storage.")
        return access
    def read(repo, url):
        authorize_read(permissions)
        return parse(github(url, repository=repo))
    access = permissions()
    if args.action == "resume":
        authorize_read(access)
    arg = parse(args.spec.read_bytes()) if args.action == "track" else getattr(args, "key", None)
    return journal(args.project, args.action, arg, get=read)
