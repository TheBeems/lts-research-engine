"""The private TOML document. Only run snapshots and generated-file hashes live in SQLite."""
from contextlib import closing, contextmanager, nullcontext
import json
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile
import tomllib

from . import config


def defaults():
    return dict(version=1, subject="all", advice="fixed", localOnly=False,
                officialMcp=False, managedMcp=False, selection=config.DEFAULTS.copy(),
                policy=config.PROJECT_DEFAULTS.copy(), methods=config.METHOD_DEFAULT.copy(),
                routes=config.DESK_WEIGHTS.copy(), profiles={}, teams={})


def validate(data):
    from .skills.subjects import SUBJECTS
    config.fields(data, defaults(), ("archive", "dotVault", "network", "delivery", "lean"))
    config.check(type(data["version"]) is int and data["version"] == 1, "Unknown config.toml version.")
    config.choice(data["subject"], ("all", *SUBJECTS), "subject")
    config.check(all(type(data[k]) is bool for k in ("localOnly", "officialMcp", "managedMcp")),
                 "Expected boolean connection settings.")
    config.check(not (data["localOnly"] and "archive" in data), "Choose one Vault mode.")
    data["selection"] = config.run_choices(data["selection"])
    data["policy"].setdefault("tokens", None)
    config.validate_policy(data["policy"])
    config.validate_method(data["methods"])
    config.validate_advice(data["advice"], config.validate_routes(data["routes"]))
    for kind, templates in config.TEMPLATES.items():
        entries = data[kind + "s"]
        config.check(isinstance(entries, dict), "Expected named settings.")
        names = {config.name_key(t["name"]) for t in templates.values()}
        for key, item in entries.items():
            config.fields(item, ("revision", "settings"), ("source",))
            config.check(key and key not in templates and type(item["revision"]) is int
                         and item["revision"] > 0 and ("source" not in item or item["source"] in templates),
                         "Invalid saved " + kind + ".")
            name = config.name_key(config.validated(kind, item["settings"])["name"])
            config.check(name not in names, "Display name already in use.")
            names.add(name)
        config.check(data["selection"][kind+"Id"] in templates.keys() | entries.keys(),
                     "Select a valid " + kind + " first.")
    if data["managedMcp"]:
        from .mcp_config import compatible
        key = data["selection"]["profileId"]
        profile = (data["profiles"][key]["settings"] if key in data["profiles"]
                   else config.TEMPLATES["profile"][key])
        config.check(compatible(config.resolve_profile(config.validated("profile", profile))),
                     "Disconnect MCP before changing access.")
    return data


def encode(data):
    """Project values are nested tables, scalars and lists of strings. No TOML null."""
    lines = ["# LTS Research. Omit policy.tokens to leave the aggregate token limit unset."]
    def table(row, prefix=""):
        if prefix:
            lines.extend(("", "[" + prefix + "]"))
        children = []
        for key, value in row.items():
            name = key if re.fullmatch(r"[\w-]+", key, re.ASCII) else json.dumps(key, ensure_ascii=False)
            if isinstance(value, dict):
                children.append((value, prefix + "." + name if prefix else name))
            elif value is not None:
                lines.append(name + " = " + json.dumps(value, ensure_ascii=False, allow_nan=False))
        for child, path in children:
            table(child, path)
    table(data)
    raw = "\n".join(lines) + "\n"
    config.check(validate(tomllib.loads(raw)) == data, "Settings cannot be represented in TOML.")
    return raw.encode()


def read(directory):
    path = directory / "config.toml"
    config.check(path.is_file(), "Missing config.toml. Migrate the project before use.")
    try:
        return validate(tomllib.loads(path.read_text("utf-8-sig")))
    except (tomllib.TOMLDecodeError, AttributeError, TypeError, KeyError) as exc:
        raise config.ConfigError("Invalid config.toml. Check the project settings.") from exc


def folder(root):
    from .project import local
    local(root, config.POLICY)
    local(root, ".lts/state.sqlite3")
    return root / ".lts"


def load(root):
    directory = folder(root)
    if not (directory/"config.toml").exists() and not (directory/"project.json").exists():
        return defaults()  # Uninitialized installation preview.
    return read(directory)


def replace(path, raw):
    output = NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(output.name)
    try:
        with output:
            output.write(raw)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def state(directory, readonly=False):
    path = directory / "state.sqlite3"
    db = sqlite3.connect(path.as_uri()+"?mode=ro" if readonly else path, uri=readonly, isolation_level=None)
    if not readonly:
        db.execute("CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, data BLOB)")
        db.execute("CREATE TABLE IF NOT EXISTS generated(path TEXT PRIMARY KEY, hash TEXT)")
    return db


@contextmanager
def edit(directory, db):
    """Serialize engine writers with session reservations. Publish one complete document."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        path = directory / "config.toml"
        original = path.read_bytes()
        data = read(directory)
        yield data
        raw = encode(data)
        config.check(path.read_bytes() == original, "Settings changed during edit.")
        generated = nullcontext()
        if directory.name == ".lts" and (directory.parent/".codex/config.toml").is_file():
            from .native import sync
            generated = sync(directory.parent, db, data)
        with generated:
            if raw != original:
                replace(path, raw)


def update(root, *, create=(), **changes):
    directory = folder(root)
    with closing(state(directory)) as db, edit(directory, db) as data:
        config.check(not data.keys() & set(create), "Connection already configured.")
        for key, value in changes.items():
            if value is None:
                data.pop(key, None)
            else:
                data[key] = value
