"""Offline release-only conversion. Open work can only enter a stopped rehearsal."""
from contextlib import closing, contextmanager
import os
import shutil
import sqlite3
import sys
from pathlib import Path
from uuid import uuid4

from lts_research import native, project
from lts_research.config import ConfigError, POLICY, check, parse, save_policy as save, validate_policy as validate
from lts_research.ledger import canonical, digest
from lts_research.onboarding import check_install, handoff, interpreter, outside_project, require_closed
from lts_research.skills.skill_files import installed as skills
from lts_research.store import Store
from functools import lru_cache


@lru_cache(maxsize=1)
def managed_files():
    """Only exact historical template bytes may be replaced during upgrade."""
    return parse((Path(__file__).with_name("managed_files.json")).read_bytes())


def previous_config(team):
    return ('developer_instructions = "For LTS delegation first read '
                     '.agents/skills/lts-delegation/SKILL.md. Only the lead may reserve work. '
                     'Never launch a specialist without an engine reservation."\n' + native.generate(team)[native.CONFIG])

CONNECTIONS = {".lts/shared.json", ".lts/dot-vault.json", ".lts/network-v1.json", ".lts/delivery-routing-v1.json"}
DATA = CONNECTIONS | {
    ".lts/settings/settings.sqlite3", ".lts/local-only", ".lts/STOP",
    "vault/history/history.sqlite", "vault/sessions.sqlite", "vault/campaigns.sqlite",
    "vault/observer.sqlite", "vault/delivery.sqlite", "vault/dot-trials.sqlite", "vault/proof-maps.sqlite",
    "vault/first-trial.json",
}
REGENERATE = {".gitignore", ".lts/project.json", ".lts/interpreter.txt", ".lts/method-strategy.json", POLICY}


@contextmanager
def private_stage(parent):
    """Inherit the chosen private Windows directory's ACL before writing any data.

    Python's Windows 0700 policy (also used by mkdtemp) grants Administrators
    access even under a more restrictive parent. POSIX still needs owner-only mode.
    """
    path = project.local(parent, ".migrate-" + uuid4().hex)
    path.mkdir(mode=0o777 if os.name == "nt" else 0o700)
    try:
        yield path
    finally:
        if path.exists():
            shutil.rmtree(project.local(parent, path.name))


def inventory(root):
    """Never execute a source interpreter or recursively copy a project."""
    data, excluded = {}, set()
    for folder, dirs, names in os.walk(root, onerror=raise_error):
        for name in dirs + names:
            project.local(Path(folder), name)
        for name in list(dirs):
            if name.startswith(".") and name not in (".lts", ".codex", ".agents"):
                excluded.add((Path(folder)/name).relative_to(root).as_posix()+"/")
                dirs.remove(name)
        for name in names:
            path = Path(folder)/name
            rel = path.relative_to(root)
            key = rel.as_posix()
            check(path.is_file() and not key.endswith(("-wal", "-shm", "-journal")), "Close SQLite writers first.")
            if key in REGENERATE:
                continue
            allowed = {"vault": (".json", ".md", ".jsonl", ".lean"), "reports": (".json", ".md", ".txt"),
                       "proofs": (".lean",), "experiments": (".json", ".lean")}.get(rel.parts[0], ())
            if key in DATA or (path.suffix in allowed and name.lower() not in
                               ("agents.md", "agents.override.md", "skill.md", "evolve.md", "installation.md")
                               and not any(p.startswith(".") for p in rel.parts)):
                data[key] = digest(path.read_bytes())
            else:
                excluded.add(key)
    return data, excluded


def raise_error(error):
    raise error


def current_settings(raw):
    """Convert the obsolete passive learning label in a private copy only."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(raw)
        db.execute("PRAGMA trusted_schema=OFF")
        check(not db.execute("SELECT 1 FROM sqlite_schema WHERE type IN ('trigger','view')").fetchone(),
              "Unexpected settings schema.")
        for key, revision, data in db.execute("SELECT id,revision,data FROM revisions").fetchall():
            settings = parse(data)
            if settings.get("learning") == "advise":
                settings["learning"] = "observe"
                db.execute("UPDATE revisions SET data=? WHERE id=? AND revision=?", (canonical(settings), key, revision))
        if not db.total_changes:
            return raw
        db.commit()
        return db.serialize()


def open_teams(source, sessions):
    """Recover existing role ceilings only for unfinished chat work on the copy."""
    path = project.local(source, "workspace/specialist-choices.sqlite3")
    if not path.is_file():
        return {}
    result = {}
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        for row in sessions:
            if row["host"] != "chat":
                continue
            key = row["session"]
            size = db.execute("SELECT team_size FROM round_limits WHERE round_id=?", (key,)).fetchone()
            used = {}
            for target, role in db.execute("SELECT target,role FROM selected WHERE round_id=? ORDER BY role", (key,)):
                used.setdefault(target, []).append(role)
            if size or used:
                check(size and type(size[0]) is int and size[0] > max(map(len, used.values()), default=0),
                      "Reconcile the original team limit.")
                result[f"vault/chat/{key}.json"] = dict(size=size[0], used=used)
    return result


def convert(name, raw, *, rehearsal=False, team=None):
    if name == ".lts/settings/settings.sqlite3":
        return current_settings(raw)
    if not name.startswith("vault/chat/") or not name.endswith(".json"):
        return raw
    diary = parse(raw)
    check(diary["closed"] is True or (rehearsal and diary["closed"] is False), "Unclosed chat round.")
    if team:
        check(diary.setdefault("specialists", team) == team, "Conflicting round role history.")
    from lts_research.research.agent_models import status
    for item in diary["items"]:
        obs = item.get("observation", {})
        obs.pop("trial", None)
        roles = obs.get("roles", {})
        for turn in roles.values():
            if "skill" in turn or "value" in turn:
                check("skills" not in turn and "skill" in turn and "value" in turn, "Ambiguous skill observation.")
                turn["skills"] = [dict(name=turn.pop("skill"), value=turn.pop("value"))]
        runtime = roles.get("lead", {}).get("runtime")
        if runtime:
            runtime["status"] = status(runtime["expected"], runtime["actual"], lead=True)
    for group in (diary, diary.get("snapshot", {})):
        for fact in group.get("outcomes", {}).values():
            if fact.get("verdict") == "merged":
                fact.pop("verdict")
                fact["merge"] = "merged"
    return canonical(diary)


def migration_plan(source, changes, *, parent=None):
    """Resolve the saved selection without running the old interpreter or migrating its DB."""
    path = project.local(source, ".lts/settings/settings.sqlite3")
    with private_stage(parent or source.parent) as temp:
        (temp/path.name).write_bytes(current_settings(path.read_bytes()))
        run, team, profile = selected(temp)
    return plan(source, changes, run, team, profile)


def selected(folder):
    with Store(folder, readonly=True) as db:
        check(db.db.execute("SELECT 1 FROM selection WHERE id=1").fetchone(), "Missing project selection.")
        run = db.bind({})
        team = db.get("team", run["teamId"])
        profile = db.get("profile", run["profileId"])
    return run, team, profile


def plan(source, changes, run, team, profile):
    from lts_research.config import connections, project_values, validate_method
    values = project_values(source)
    current = values["policy"]
    old_methods = project.local(source, ".lts/method-strategy.json")
    if old_methods.is_file():
        saved = project.local(source, POLICY)
        check(not saved.exists() or "methods" not in parse(saved.read_bytes()), "Conflicting method settings.")
        values["methods"] = validate_method(parse(old_methods.read_bytes()))
    proposed = validate(current | changes)
    hint = project.local(source, ".lts/interpreter.txt")
    old = hint.read_text("utf8").strip() if hint.is_file() else None
    files = {k: v.encode() for k, v in native.files_for(team["settings"]).items()}
    config = project.local(source, native.CONFIG)
    previous = previous_config(team["settings"]).encode()
    before_config = config.read_bytes() if config.is_file() else None
    block = native.server_config(old)
    direct = block.replace('"lts_research.desk_mcp"', '"lts_mcp.server"')
    full = direct.replace('"--packs", "core"', '"--role", "full"')
    restricted = full.replace('"full"]', '"solver"]\nenabled_tools = ["lts_find_problems"]')
    connected = bool(old and before_config in (files[native.CONFIG] + block.encode(),
                                               files[native.CONFIG] + direct.encode(),
                                               files[native.CONFIG] + full.encode(), previous + restricted.encode()))
    if connected:
        check(native.compatible(run["permissions"]), "Incompatible MCP grants.")
        files[native.CONFIG] += native.server_config().encode()
    files.update(skills())
    files["AGENTS.md"] = project.GUIDE.read_text("utf8").encode()
    conflicts, generated = [], {}
    for name, content in files.items():
        path = project.local(source, name)
        before = digest(path.read_bytes()) if path.is_file() else None
        after = digest(content)
        previous_lean_agent = (name == ".codex/agents/lts_lean_formalizer.toml" and
                               before == digest(content.replace(b"Return a draft or a precise blocker with evidence. If the explicitly enabled isolated local Lean CLI is ready, request a lead-run check and use its private diagnostics. Never run raw Lean, Lake, Elan or setup tools.", b"Return a static draft or a precise blocker with evidence. Never run Lean, Lake, Elan or setup tools.")))
        recognized = before == after or previous_lean_agent or (name == native.CONFIG and (connected or before_config == previous)) or before in managed_files().get(name, ())
        if path.exists() and not recognized:
            conflicts.append(name)
        generated[name] = dict(before=before, after=after, changed=before != after)
    for path in project.local(source, ".codex/agents").glob("*.toml"):
        if path.relative_to(source).as_posix() not in files:
            conflicts.append(path.relative_to(source).as_posix())
    saved = dict(profile=profile, team=team, permissions=run["permissions"],
                 methods=values["methods"], routes=values["routes"], advice=values["advice"],
                 mode=run["researchMode"], strategy=run["searchStrategy"],
                 **connections(source), mcpRegistered=connected)
    preview = dict(before=dict(saved, policy=current, interpreter=old),
                   after=dict(saved, policy=proposed, interpreter=sys.executable),
                   policySource="saved" if project.local(source, POLICY).exists() else "legacy",
                   generated=generated, excluded=[".venv"])
    return files, conflicts, preview


def inspect_source(source, changes, *, parent=None, rehearsal=False, advice=None):
    marker = parse(project.local(source, ".lts/project.json").read_bytes())
    check(marker["version"] == 1, "Unsupported project marker.")
    transfers, excluded = inventory(source)
    if not rehearsal:
        require_closed(source)
    files, conflicts, preview = migration_plan(source, changes, parent=parent)
    after = preview["after"]
    if advice is not None:
        from lts_research.config import validate_advice
        validate_advice(advice, after["routes"])
        after["advice"] = advice
    if rehearsal:
        preview["handoff"] = handoff(source)
        preview["openTeams"] = open_teams(source, preview["handoff"]["openSessions"])
        for key in CONNECTIONS & transfers.keys():
            excluded.add(key)
            del transfers[key]
        files[native.CONFIG] = native.files_for(after["team"]["settings"])[native.CONFIG].encode()
        info = preview["generated"][native.CONFIG]
        info.update(after=digest(files[native.CONFIG]), changed=info["before"] != digest(files[native.CONFIG]))
        after.update(policy=dict(after["policy"], publicSubmission=False), mcpRegistered=False,
                     vault=dict(choice="local"), dotVault=None, networkMode="off", stop=True)
        from lts_research.lts import delivery_route
        after["deliveryRoute"] = delivery_route.MODE[0]
    if marker["guide"] != preview["generated"]["AGENTS.md"]["before"] and "AGENTS.md" not in conflicts:
        conflicts.append("AGENTS.md")
    preview.update(excluded=sorted(excluded - files.keys()), transfer=transfers,
                   confirmationRequired=True)
    return marker, files, conflicts, preview


def upgrade(source, destination, changes, apply, *, rehearsal=False, advice=None):
    """Keep normal upgrades closed. A rehearsal keeps outstanding work under STOP."""
    source = project.project_root(source)
    dest = project.project_root(destination)
    check(not dest.exists() and dest.parent.is_dir() and source not in dest.parents
          and outside_project(dest),
          "Choose an unused private destination outside the source.")
    def inspect():
        return inspect_source(source, changes, parent=dest.parent, rehearsal=rehearsal, advice=advice)

    snapshot = inspect()
    _, files, conflicts, preview = snapshot
    prefs = preview["after"]["policy"]
    result = dict(applied=False, destination=str(dest), policy=prefs, conflicts=conflicts,
                  rollback=str(source), managed=sorted(files), preview=preview)
    if not apply or conflicts:
        return result
    with private_stage(dest.parent) as stage:
        for folder in project.FOLDERS:
            (stage/folder).mkdir(parents=True, exist_ok=True)
        (stage/".gitignore").write_bytes(b"*\n")
        if rehearsal:
            (stage/".lts/STOP").touch()
            (stage/".lts/local-only").touch()
        for name, checksum in preview["transfer"].items():
            raw = project.local(source, name).read_bytes()
            check(digest(raw) == checksum, "Source changed. Repeat the preview.")
            target = project.local(stage, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            team = preview.get("openTeams", {}).get(name)
            target.write_bytes(convert(name, raw, rehearsal=rehearsal, team=team))
        for name, content in files.items():
            path = project.local(stage, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        (stage/".lts/project.json").write_bytes(canonical(dict(version=1, guide=digest(files["AGENTS.md"]))))
        after = preview["after"]
        save(stage, prefs, methods=after["methods"], routes=after["routes"], advice=after["advice"])
        interpreter(stage)
        if rehearsal:
            check(handoff(stage) == dict(preview["handoff"], stop=True, nextAction="stop-and-reconcile"),
                  "Open obligations changed in the rehearsal.")
        else:
            require_closed(stage)
        result["checks"] = check_install(stage)
        from lts_research.config import project_settings
        with Store(project.settings(stage), readonly=True) as db:
            project_settings(stage, db)
        check(inspect() == snapshot, "Project changed during conversion.")
        check(not dest.exists() and outside_project(dest), "Destination changed during migration.")
        stage.rename(dest)
    return dict(result, applied=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        result = upgrade(args.source, args.destination, {}, args.apply)
    except (OSError, ValueError, KeyError, sqlite3.Error, ConfigError) as exc:
        parser.error(str(exc))
    print(canonical(result).decode())
    sys.exit(2 if result["conflicts"] else 0)
