"""Private, single-writer archive. The optional search projection is disposable."""
from contextlib import closing, contextmanager
import os
import re
import sqlite3
from uuid import uuid4

from lts_research.config import check, choice, fields, fingerprint, parse
from lts_research.ledger import canonical, digest

FACTS = ("mechanism", "scope", "falsifier", "observedBreak", "survives", "nextTest",
         "evidence", "level", "brief")
PIN = ("id", "revision", "statement", "definitions", "snapshot", "assumptions")
ACTOR = ("worker", "role", "teamDigest", "model", "effort", "task")
SCHEMA = """
PRAGMA application_id=1280594742;
PRAGMA user_version=1;
CREATE TABLE records(seq INTEGER PRIMARY KEY, ref TEXT UNIQUE NOT NULL, data BLOB NOT NULL);
CREATE TABLE blobs(ref TEXT PRIMARY KEY, data BLOB NOT NULL);
CREATE TABLE leases(task TEXT PRIMARY KEY, generation TEXT NOT NULL);
"""


def strings(data, keys, extra=()):
    fields(data, keys, extra)
    check(all(isinstance(data[k], str) and data[k].strip() for k in keys), "Expected nonempty text.")


def validate(item):
    fields(item, ("v", "target", "actor", "facts", "artifact", "usage"), ("observation",))
    if "observation" in item:
        from lts_research.evaluation.decisions import validate_decision
        obs = item["observation"]
        fields(obs, ("v", "decision", "cohort", "profile", "revision", "choice"))
        check(obs["v"] == 1, "Unsupported observation.")
        validate_decision(obs["decision"])
    check(type(item["v"]) is int and item["v"] == 1, "Unsupported attempt.")
    strings(item["target"], PIN)
    strings(item["actor"], ACTOR, ("teamRevision",))
    revision = item["actor"].get("teamRevision")
    check(type(revision) is int and revision >= 1, "Missing team revision.")
    for value in (item["artifact"], item["target"]["snapshot"], item["actor"]["teamDigest"]):
        check(isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value), "Expected SHA-256.")
    facts = item["facts"]
    strings(facts, FACTS, ("unresolved",))
    dependencies = facts.get("unresolved")
    check(isinstance(dependencies, list) and all(isinstance(d, str) and d.strip()
          for d in dependencies), "Expected unresolved dependencies in order.")
    choice(facts["level"], ("none", "primary_only", "sampled", "inputs_and_algorithm",
                            "independent_full", "official_lts"), "recorded evidence level")
    usage = item["usage"]
    fields(usage, ("input", "output", "cached"))
    check(all(n is None or type(n) is int and n >= 0 for n in usage.values()), "Invalid usage.")
    return item


def actor(run, worker, role, task):
    spec = run["team"]["workers"][role]
    check(spec["status"] == "eligible", "Unavailable role.")
    return dict(worker=worker, role=role, task=task, teamDigest=run["teamDigest"],
                teamRevision=run["teamRevision"], model=spec["model"], effort=spec["reasoningEffort"])


def target(row, snapshot, assumptions):
    result = dict(id=row["id"], revision=row["revision"], statement=row["statement"],
                  definitions=row["definitions"], snapshot=snapshot, assumptions=assumptions)
    strings(result, PIN)
    return result


def handoff(current, recipient, previous=None):
    """Previous must be the acknowledged record in the same live context."""
    if recipient["role"] == "proof_reviewer":
        check(recipient["worker"] != current["actor"]["worker"], "Use a fresh reviewer.")
        return dict(kind="requirements", original=current["target"])
    facts = current["facts"]
    base = dict(attempt=fingerprint(current), artifact=current["artifact"])
    if (previous and previous["actor"] == recipient == current["actor"]
            and previous["target"] == current["target"]):
        delta = {k: v for k, v in facts.items() if previous["facts"].get(k) != v}
        return dict(base, kind="delta", previous=fingerprint(previous), changes=delta)
    return dict(base, kind="full", target=current["target"], facts=facts)


def access(mode, write=False):
    check(mode == "vault" or mode == "vault-read" and not write, "Vault access denied.")


@contextmanager
def archive(directory, mode, *, write=False, create=False):
    access(mode, write or create)
    path = directory / "history.sqlite"
    if create:
        directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        path.touch(mode=0o600, exist_ok=False)
    check(not path.is_symlink(), "Invalid archive path.")
    uri = path.resolve().as_uri() + ("?mode=rw" if write or create else "?mode=ro")
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if create:
            db.executescript(SCHEMA)
        check(db.execute("PRAGMA application_id").fetchone()[0] == 1280594742
              and db.execute("PRAGMA user_version").fetchone()[0] == 1, "Unsupported archive.")
        with db:
            db.execute("BEGIN IMMEDIATE" if write or create else "BEGIN")
            yield Vault(directory, db, write or create)


class Vault:
    def __init__(self, directory, db, writable):
        self.index = directory / "search.sqlite"
        self.db = db
        self.writable = writable

    def assign(self, task):
        generation = uuid4().hex
        self.db.execute("INSERT OR REPLACE INTO leases VALUES(?,?)", (task, generation))
        return generation

    def append(self, item, data, *, generation=None):
        validate(item)
        check(digest(data) == item["artifact"], "Artifact digest mismatch.")
        task = item["actor"]["task"]
        lease = self.db.execute("SELECT generation FROM leases WHERE task=?", (task,)).fetchone()
        check((lease is None and generation is None) or lease == (generation,), "Stale worker reply.")
        ref = fingerprint(item)
        self.db.execute("INSERT OR IGNORE INTO blobs VALUES(?,?)", (item["artifact"], data))
        self.blob(item["artifact"])
        self.db.execute("INSERT INTO records(ref,data) VALUES(?,?)", (ref, canonical(item)))
        if generation is not None:
            self.db.execute("DELETE FROM leases WHERE task=?", (task,))
        return ref

    def blob(self, ref):
        row = self.db.execute("SELECT data FROM blobs WHERE ref=?", (ref,)).fetchone()
        check(row and digest(row[0]) == ref, "Missing or corrupt artifact. Revalidate.")
        return row[0]

    def read(self, ref):
        row = self.db.execute("SELECT data FROM records WHERE ref=?", (ref,)).fetchone()
        check(row and digest(row[0]) == ref, "Missing or corrupt attempt. Revalidate.")
        return validate(parse(row[0]))

    def resume(self, ref, pin):
        item = self.read(ref)
        original = item["target"]
        if original != pin:
            return dict(status="analogy" if original["id"] != pin["id"] else "revalidate",
                        changed=[k for k in PIN if original[k] != pin.get(k)])
        data = self.blob(item["artifact"])
        facts = item["facts"]
        return dict(status="matched", attempt=ref, artifact=item["artifact"], bytes=len(data),
                    target=pin["id"], revision=pin["revision"],
                    first=next(iter(facts["unresolved"]), None),
                    **{k: v for k, v in facts.items() if k != "brief"})

    def refs(self):
        for ref, in self.db.execute("SELECT ref FROM records ORDER BY seq"):
            yield ref

    def recent(self, key, limit=6):
        """Newest target references, including one lookahead. Does not require the FTS projection."""
        rows = self.db.execute("""SELECT ref FROM records
            WHERE json_extract(CAST(data AS TEXT), '$.target.id')=?
            ORDER BY seq DESC LIMIT ?""", (key, limit))
        return [r for r, in rows]

    def checkpoint(self):
        return self.db.execute("SELECT seq,ref FROM records ORDER BY seq DESC LIMIT 1").fetchone() or (0, "")

    def rebuild(self):
        check(self.writable, "Vault access denied.")
        if self.index.exists():
            check(not self.index.is_symlink(), "Invalid private index.")
            with closing(sqlite3.connect(self.index.resolve().as_uri() + "?mode=ro", uri=True)) as old:
                check(old.execute("PRAGMA application_id").fetchone()[0] == 1280594743,
                      "Unknown file at private index path.")
        temp = self.index.with_name(uuid4().hex + ".sqlite")
        try:
            with closing(sqlite3.connect(temp)) as index, index:
                index.execute("PRAGMA application_id=1280594743")
                index.execute("CREATE TABLE state(n INTEGER, ref TEXT)")
                index.execute("INSERT INTO state VALUES(?,?)", self.checkpoint())
                index.execute("CREATE VIRTUAL TABLE docs USING fts5(ref UNINDEXED, body)")
                for ref in self.refs():
                    item = self.read(ref)
                    text = " ".join([item["target"]["id"], *[item["facts"][k] for k in FACTS]])
                    index.execute("INSERT INTO docs VALUES(?,?)", (ref, text))
            os.replace(temp, self.index)
        finally:
            temp.unlink(missing_ok=True)
        return self.checkpoint()[0]

    def search(self, phrase, limit=5):
        check(phrase.strip() and 1 <= limit <= 100, "Specify a search phrase and bounded limit.")
        check(self.index.is_file() and not self.index.is_symlink(), "Rebuild the private index.")
        with closing(sqlite3.connect(self.index.resolve().as_uri() + "?mode=ro", uri=True)) as index:
            index.execute("PRAGMA trusted_schema=OFF")
            check(index.execute("SELECT * FROM state").fetchone() == self.checkpoint(),
                  "Stale private index. Rebuild before searching.")
            query = '"' + phrase.replace('"', '""') + '"'
            rows = index.execute("SELECT ref FROM docs WHERE docs MATCH ? ORDER BY rank,rowid LIMIT ?",
                                 (query, limit))
            return [dict(attempt=ref, target=self.read(ref)["target"]["id"], status="analogy")
                    for ref, in rows]


def transfer(source, destination, mode, dry_run):
    access(mode, not dry_run)
    check(not destination.exists() and not destination.resolve().is_relative_to(source.resolve()),
          "Choose a new workspace outside the source.")
    with archive(source, mode) as old:
        refs = list(old.refs())
        for ref in refs:
            old.blob(old.read(ref)["artifact"])
        if not dry_run:
            with archive(destination, mode, create=True) as new:
                for ref in refs:
                    item = old.read(ref)
                    check(new.append(item, old.blob(item["artifact"])) == ref, "Copy mismatch.")
                check(list(new.refs()) == refs, "Incomplete import.")
        return dict(attempts=len(refs), manifest=fingerprint(refs), dryRun=dry_run)
