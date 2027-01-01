"""Atomic personal settings and pinned previews, separate from research history."""
import os
from pathlib import Path
from uuid import uuid4

from . import document as settings

from .config import (HOST_LIMIT, TEMPLATES, check, choice, fields, fingerprint,
                     parse, resolve_run, run_choices, validated)
from .ledger import canonical


def config_home():
    base = os.getenv("LOCALAPPDATA") if os.name == "nt" else os.getenv("XDG_CONFIG_HOME")
    return Path(base or Path.home() / ".config") / "lts-research"


def record(kind, key, revision, value, source):
    return {"id": key, "revision": revision, "kind": kind, "source": source,
            "schemaVersion": 2 if kind == "profile" else 1,
            "digest": fingerprint(value), "settings": value}


class Store:
    def __init__(self, directory, *, readonly=False):
        if not readonly:
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.directory = directory.resolve()
        if self.directory.name == ".lts":
            settings.folder(self.directory.parent)
        path = self.directory / "config.toml"
        if not path.exists():
            check(not readonly and not any((self.directory / name).exists()
                                           for name in ("project.json", "settings.sqlite3", "state.sqlite3")),
                  "Missing config.toml. Restore it or explicitly migrate the old settings first.")
            with path.open("xb") as out:
                out.write(settings.encode(settings.defaults()))
        self.db = settings.state(self.directory, readonly)  # Shared with session admission.

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    @staticmethod
    def lookup(data, kind, key):
        check(isinstance(key, str), "Expected an ID.")
        if key in TEMPLATES[kind]:
            return record(kind, key, 1, validated(kind, TEMPLATES[kind][key]), key)
        entry = data[kind+"s"].get(key)
        check(entry, "Unknown or deleted " + kind + ". Use list to find its ID.")
        return record(kind, key, entry["revision"], validated(kind, entry["settings"]), entry.get("source"))

    def get(self, kind, key):
        return self.lookup(settings.read(self.directory), kind, key)

    def listing(self, kind):
        items = [{"id": key, "name": obj["name"], "revision": 1, "template": True}
                 for key, obj in TEMPLATES[kind].items()]
        for key, item in settings.read(self.directory)[kind+"s"].items():
            items.append(dict(id=key, revision=item["revision"], template=False, name=item["settings"]["name"]))
        return items

    def _insert(self, data, kind, value, source, key=None, expected=None):
        value = validated(kind, value)
        if key is None:
            key, revision = uuid4().hex, 1
        else:
            check(key not in TEMPLATES[kind], "Template is immutable. Use save-as.")
            item = self.lookup(data, kind, key)
            check(type(expected) is int and expected == item["revision"], "Stale edit. Reopen the current revision.")
            revision, source = expected + 1, item["source"]
        entry = dict(revision=revision, settings=value)
        if source is not None:
            entry["source"] = source
        data[kind+"s"][key] = entry
        return record(kind, key, revision, value, source)

    def save(self, kind, value, *, source=None, key=None, expected=None):
        with settings.edit(self.directory, self.db) as data:
            return self._insert(data, kind, value, source, key, expected)

    def delete(self, kind, key, expected, confirm):
        check(confirm is True, "Deletion requires --confirm.")
        check(key not in TEMPLATES[kind], "Template is immutable. Use save-as.")
        with settings.edit(self.directory, self.db) as data:
            check(self.lookup(data, kind, key)["revision"] == expected, "Stale edit. Reopen the current revision.")
            check(data["selection"][kind+"Id"] != key, "Select a replacement first.")
            del data[kind+"s"][key]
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
        with settings.edit(self.directory, self.db) as doc:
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
                imported.append(self._insert(doc, kind, value, None))
        return imported

    def bind(self, changes, *, action="preview", document=None, unavailable=(), models=(), limit=HOST_LIMIT, expected=None):
        choice(action, ("preview", "select", "bind"), "run action")
        if action == "preview":
            return self.bound(changes, document=document, unavailable=unavailable, models=models, limit=limit)
        with settings.edit(self.directory, self.db) as data:
            result = self.bound(changes, data=data, document=document, unavailable=unavailable, models=models, limit=limit)
            check(expected is None or expected == result["digest"], "Settings changed. Preview the selection again.")
            data["selection"] = {key: result[key] for key in data["selection"]}
            if action == "bind":
                result["runId"] = uuid4().hex
                self.db.execute("INSERT INTO runs VALUES(?,?)", (result["runId"], canonical(result)))
            return result

    def bound(self, changes, *, data=None, document=None, unavailable=(), models=(), limit=HOST_LIMIT):
        data = data or settings.read(self.directory)
        current = run_choices(document if document is not None else data["selection"])
        selected = run_choices(current | changes)
        profile = self.lookup(data, "profile", selected["profileId"])
        team = self.lookup(data, "team", selected["teamId"])
        return resolve_run(selected, profile, team, unavailable=unavailable, models=models, limit=limit)

    def historical(self, key):
        row = self.db.execute("SELECT data FROM runs WHERE id=?", (key,)).fetchone()
        check(row, "Unknown run ID.")
        return parse(row[0])
