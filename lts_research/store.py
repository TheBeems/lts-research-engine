"""Atomic personal settings and pinned previews, separate from research history."""
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from .config import (MODES, STRATEGIES, TEMPLATES, WORKERS, ConfigError, check, choice,
                     fields, fingerprint, name_key, parse, requirements, resolve_profile,
                     resolve_team, validated)
from .ledger import canonical
from .mcp_config import guard

DEFAULTS = dict(schemaVersion=2, profileId="quick-research", teamId="balanced",
                researchMode="focused", searchStrategy="one-proof-away")


def config_home():
    base = os.getenv("LOCALAPPDATA") if os.name == "nt" else os.getenv("XDG_CONFIG_HOME")
    return Path(base or Path.home() / ".config") / "lts-research"


def run_choices(data):
    fields(data, ("schemaVersion", "profileId", "researchMode", "searchStrategy"), ("teamId",))
    version = data["schemaVersion"]
    check(type(version) is int and version in (1, 2), "Unknown run schema.")
    if version == 1:
        check("teamId" not in data, "A v1 run cannot select a team.")
        data = dict(data, schemaVersion=2, teamId="solo")
    check(all(isinstance(data.get(key), str) and data[key] for key in ("profileId", "teamId")),
          "Select a profile and team.")
    choice(data["researchMode"], MODES, "research mode")
    choice(data["searchStrategy"], STRATEGIES, "search strategy")
    return data


def team_access(team, access, *, models=(), limit=5):
    roster = resolve_team(team, unavailable=models, limit=limit)
    for name, worker in roster["workers"].items():
        role = "lead" if name == "lead" else WORKERS[name]
        worker["moduleRole"] = role if role in access["roles"] else None
    return roster


def record(kind, key, revision, value, source):
    return {"id": key, "revision": revision, "kind": kind, "source": source,
            "schemaVersion": 2 if kind == "profile" else 1,
            "digest": fingerprint(value), "settings": value}


class Store:
    def __init__(self, directory, *, readonly=False):
        if not readonly:
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.directory = directory.resolve()
        path = self.directory / "settings.sqlite3"
        self.db = sqlite3.connect(path.as_uri()+"?mode=ro" if readonly else path,
                                  uri=readonly, isolation_level=None)
        try:
            version = self.db.execute("PRAGMA user_version").fetchone()[0]
            check(not readonly or version == 1, "Missing saved settings.")
            check(version in (0, 1), "Unsupported settings database version.")
            if not version:
                self.db.executescript("""
                    BEGIN IMMEDIATE;
                    CREATE TABLE IF NOT EXISTS items(
                        kind TEXT, id TEXT PRIMARY KEY, label TEXT, head INTEGER, source TEXT,
                        UNIQUE(kind, label));
                    CREATE TABLE IF NOT EXISTS revisions(
                        id TEXT, revision INTEGER, data BLOB, PRIMARY KEY(id,revision));
                    CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, data BLOB);
                    CREATE TABLE IF NOT EXISTS selection(id INTEGER PRIMARY KEY, data BLOB);
                    PRAGMA user_version=1;
                    COMMIT;
                """)
        except Exception:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def get(self, kind, key):
        check(isinstance(key, str), "Expected an ID.")
        if key in TEMPLATES[kind]:
            return record(kind, key, 1, validated(kind, TEMPLATES[kind][key]), key)
        row = self.db.execute("""
            SELECT head, source, data FROM items JOIN revisions USING(id)
            WHERE kind=? AND id=? AND head=revision AND label IS NOT NULL
        """, (kind, key)).fetchone()
        check(row, "Unknown or deleted " + kind + ". Use list to find its ID.")
        return record(kind, key, row[0], validated(kind, parse(row[2])), row[1])

    def listing(self, kind):
        items = [{"id": key, "name": obj["name"], "revision": 1, "template": True}
                 for key, obj in TEMPLATES[kind].items()]
        for key, head, data in self.db.execute("""
            SELECT id, head, data FROM items JOIN revisions USING(id)
            WHERE kind=? AND head=revision AND label IS NOT NULL ORDER BY label
        """, (kind,)):
            items.append({"id": key, "revision": head, "template": False, "name": parse(data)["name"]})
        return items

    def _guard_profile(self, kind, key, value=None):
        if kind == "profile":
            row = self.db.execute("SELECT data FROM selection WHERE id=1").fetchone()
            if row and parse(row[0])["profileId"] == key:
                guard(self.directory, resolve_profile(value) if value else None)

    def _insert(self, kind, value, source, key=None, expected=None):
        value = validated(kind, value)
        label = name_key(value["name"])
        check(all(name_key(t["name"]) != label for t in TEMPLATES[kind].values()),
              "Display name conflicts with a template.")
        if key is None:
            key, revision = uuid4().hex, 1
            self.db.execute("INSERT INTO items VALUES(?,?,?,?,?)",
                            (kind, key, label, revision, source))
        else:
            check(key not in TEMPLATES[kind], "Template is immutable. Use save-as.")
            check(type(expected) is int and expected > 0, "Provide the current revision.")
            self._guard_profile(kind, key, value)
            revision = expected + 1
            changed = self.db.execute("""
                UPDATE items SET label=?,head=?
                WHERE kind=? AND id=? AND head=? AND label IS NOT NULL
            """, (label, revision, kind, key, expected))
            check(changed.rowcount == 1, "Stale edit. Reopen the current revision.")
        self.db.execute("INSERT INTO revisions VALUES(?,?,?)", (key, revision, canonical(value)))
        return record(kind, key, revision, value, source)

    def save(self, kind, value, *, source=None, key=None, expected=None):
        if key is not None:
            source = self.get(kind, key)["source"]
        check(source is None or source in TEMPLATES[kind], "Unknown template.")
        try:
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                return self._insert(kind, value, source, key, expected)
        except sqlite3.IntegrityError as exc:
            raise ConfigError("Display name already in use.") from exc

    def delete(self, kind, key, expected, confirm):
        check(confirm is True, "Deletion requires --confirm.")
        check(key not in TEMPLATES[kind], "Template is immutable.")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._guard_profile(kind, key)
            changed = self.db.execute("""
                UPDATE items SET label=NULL WHERE kind=? AND id=? AND head=? AND label IS NOT NULL
            """, (kind, key, expected))
            check(changed.rowcount == 1, "Unknown ID or stale revision.")
            return {"removed": key}

    def import_data(self, kind, data, name=None):
        version = data.get("schemaVersion") if isinstance(data, dict) else None
        check(type(version) is int and version in (1, 2), "Unsupported import version.")
        if kind == "profile":
            fields(data, ("schemaVersion", "profiles"))
            items = data["profiles"]
            check(isinstance(items, dict) and items, "Missing profile entries.")
            check(not name or len(items) == 1, "Rename imports individually.")
        else:
            check(version == 1, "Unsupported team version.")
            items = {"team": {k: v for k, v in data.items() if k not in ("id", "schemaVersion")}}
        imported = []
        try:
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                for key, value in items.items():
                    check(isinstance(value, dict), "Invalid import entry.")
                    value = dict(value)
                    if version == 1 and kind == "profile":
                        value.setdefault("name", key)
                    if name is not None:
                        value["name"] = name
                    value = validated(kind, value)
                    if kind == "profile":
                        value["localLean"]["enabled"] = False
                    imported.append(self._insert(kind, value, None))
        except sqlite3.IntegrityError as exc:
            raise ConfigError("Import name collision. No changes saved.") from exc
        return imported

    def bind(self, changes, *, action="preview", document=None, unavailable=(), models=(), limit=5, expected=None):
        """Read both revisions in one snapshot. Bind explicitly to preserve the preview."""
        choice(action, ("preview", "select", "bind"), "run action")
        with self.db:
            self.db.execute("BEGIN" if action == "preview" else "BEGIN IMMEDIATE")
            return self.bound(changes, action=action, document=document, unavailable=unavailable,
                              models=models, limit=limit, expected=expected)

    def bound(self, changes, *, action="preview", document=None, unavailable=(), models=(), limit=5, expected=None):
        """Resolve under the caller's transaction, including during atomic session reservations."""
        check(self.db.in_transaction, "Open a settings transaction first.")
        previous = self.db.execute("SELECT data FROM selection WHERE id=1").fetchone()
        default = parse(previous[0]) if previous else DEFAULTS
        current = run_choices(document) if document is not None else default
        selected = run_choices(current | changes)
        profile = self.get("profile", selected["profileId"])
        team = self.get("team", selected["teamId"])
        access = resolve_profile(profile["settings"], unavailable=unavailable)
        roster = team_access(team["settings"], access, models=models, limit=limit)
        result = dict(selected, profileRevision=profile["revision"], teamRevision=team["revision"],
                      profileDigest=profile["digest"], teamDigest=team["digest"],
                      moduleDigest=fingerprint(access), team=roster, permissions=access,
                      missingInputs=requirements(selected["searchStrategy"], access),
                      adapter="offline-preview-v1", execution=False)
        result["digest"] = fingerprint(result)
        check(expected is None or expected == result["digest"], "Settings changed. Preview the selection again.")
        if action != "preview":
            guard(self.directory, access)
            self.db.execute("INSERT OR REPLACE INTO selection VALUES(1,?)", (canonical(selected),))
        if action == "bind":
            result["runId"] = uuid4().hex
            self.db.execute("INSERT INTO runs VALUES(?,?)", (result["runId"], canonical(result)))
        return result

    def historical(self, key):
        row = self.db.execute("SELECT data FROM runs WHERE id=?", (key,)).fetchone()
        check(row, "Unknown run ID.")
        return parse(row[0])
