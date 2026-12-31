"""Private installation and versioned, non-secret project preferences."""
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile

from lts_research import native, project
from lts_research.memory import shared
from lts_research.lts.catalogue import SQLite, build
from lts_research.skills.skill_files import installed as skills
from .config import check, fields, parse
from .ledger import canonical, digest
from .store import Store
from .private_path import outside_git

from .config import POLICY, PROJECT_DEFAULTS as DEFAULT, validate_policy as validate, policy, save_policy as save, token_limit

from functools import lru_cache


@lru_cache(maxsize=1)
def managed_files():
    """Only exact historical template bytes may be replaced during upgrade."""
    return parse((Path(__file__).with_name("templates") / "managed_files.json").read_bytes())


def interpreter(root):
    # A hint for the lead, never an executable command or a source of authority.
    project.local(root, ".lts/interpreter.txt").write_text(sys.executable+"\n", encoding="utf-8")


def last(root):
    path = project.local(root, "vault/sessions.sqlite")
    if not path.exists():
        return None
    if path.stat().st_size == 0:
        # A first failed opening can roll back the initial ledger schema.
        return None
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        row = db.execute("SELECT data FROM research_sessions ORDER BY rowid DESC LIMIT 1").fetchone()
        return parse(row[0]) if row else None


def handoff(root):
    """Local reservations only. Host activity and official ownership require live evidence."""
    from time import monotonic, time
    from lts_research.research import dot_mode
    pending = []
    now, tick = time(), monotonic()
    stop = project.local(root, ".lts/STOP").exists()
    for host, state in (("dot-private", dot_mode.last(root)), ("managed", last(root))):
        if not state or state["closed"]:
            continue
        if host == "dot-private":
            expired = dot_mode.expired(state, now, tick)
        else:
            expired = not state["start"] <= now < state["deadline"]
        stop = stop or expired
        workers = state.get("workers", state.get("tasks", {}))
        unresolved = [key for key, task in workers.items() if
                      (task.get("status") in ("reserved", "running") if "status" in task else task["outcome"] is None)]
        pending.append(dict(host=host, session=state.get("session", state.get("id")),
                            target=state.get("target"), deadline=state["deadline"], unresolved=unresolved))
    if stop:
        action = "stop-and-reconcile"
    elif len(pending) > 1:
        action = "reconcile-sessions"
    elif pending and pending[0]["unresolved"]:
        action = "reconcile-workers"
    elif pending:
        action = "verify-existing-assignment"
    else:
        action = "check-host-state"
    return dict(openSessions=pending, ownership="unknown", stop=stop, nextAction=action)


def require_closed(root):
    sessions = handoff(root)["openSessions"]
    check(not sessions, "Close or reconcile the open Dot trial first." if sessions and sessions[0]["host"] == "dot-private"
          else "Close or reconcile the existing session first.")


def check_install(root):
    data = project.doctor(root)
    with Store(project.settings(root)) as db:
        team = db.get("team", data["team"])["settings"]
    native.inspect(root, native.files_for(team))
    for name, content in skills().items():
        check(project.local(root, name).read_bytes() == content, "Skill changed. Preview a staged upgrade.")
    return data


def smoke(path):
    source = SQLite(path)
    hit = source.search("a", 0, 1)
    return dict(revision=source.revision, pin=source.pin, querySucceeded=True, matches=hit["total"])


def outside_project(root):
    return outside_git(root) and not any((d/".lts/project.json").exists() for d in root.parents)


def install(root, changes, pages=None, preview=False):
    root = project.project_root(root)
    prefs = validate(DEFAULT | changes)
    check(outside_project(root), "Choose a private parent outside existing projects.")
    if root.exists():
        check(project.local(root, POLICY).is_file(), "Choose a new directory or use upgrade for an older project.")
        current = policy(root)
        check(all(current[k] == v for k, v in changes.items()), "Settings differ. Use configure explicitly.")
        return dict(created=False, project=str(root), checks=check_install(root), policy=current)
    check(root.parent.is_dir(), "Choose a private parent outside existing projects.")
    default_team = native.research_team()
    result = dict(project=str(root), policy=prefs, created=False, setup="codex", team=default_team["name"],
                  profile="Research", catalogue="import pages" if pages else "authorized Wiki atlas")
    if preview:
        return result
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        stage = Path(tmp)/"project"
        project.initialize(stage, True)
        with Store(project.settings(stage)) as db:
            profile = db.get("profile", "deep-research")["settings"]
            profile["name"] = "Research"
            profile["routes"]["problem.search"] = ["sqlite", "snapshot", "hawktalk"]
            saved = db.save("profile", profile, source="deep-research")
            team = db.save("team", default_team)
            run = db.bind(dict(profileId=saved["id"], teamId=team["id"]), action="select")
            native.install(stage, db.get("team", run["teamId"])["settings"])
        save(stage, prefs)
        interpreter(stage)
        if pages:
            from lts_research.lts.public import listing
            dest = stage/"workspace/discovery.sqlite"
            build(dest, listing(pages))
            result["catalogue"] = smoke(dest)
        else:
            # Exercise the actual SQLite adapter without leaving demo inputs in the workspace.
            from lts_research.lts.catalogue import Catalogue
            path = Path(tmp)/"probe.sqlite"
            build(path, Catalogue("probe", [dict(id="a", decl="a", source="probe", status="test", text="a")]))
            check(smoke(path)["matches"] == 1, "SQLite lookup failed.")
        result.update(created=True, checks=check_install(stage))
        check(not root.exists() and outside_project(root), "Destination changed during installation.")
        stage.rename(root)
    return result


def migration_plan(source, changes):
    """Resolve the saved selection without running the old interpreter or migrating its DB."""
    project.local(source, ".lts/settings/settings.sqlite3")
    with Store(source/".lts/settings", readonly=True) as db:
        check(db.db.execute("SELECT 1 FROM selection WHERE id=1").fetchone(), "Missing project selection.")
        run = db.bind({})
        team = db.get("team", run["teamId"])
        profile = db.get("profile", run["profileId"])
    from .config import project_values, validate_method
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
    previous = native.files_for(team["settings"], previous=True)[native.CONFIG].encode()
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
                 methods=values["methods"], routes=values["routes"],
                 mode=run["researchMode"], strategy=run["searchStrategy"],
                 archive=shared.config(source), mcpRegistered=connected)
    preview = dict(before=dict(saved, policy=current, interpreter=old),
                   after=dict(saved, policy=proposed, interpreter=sys.executable),
                   policySource="saved" if project.local(source, POLICY).exists() else "legacy",
                   generated=generated, excluded=[".venv"])
    return files, conflicts, preview


def upgrade(source, destination, changes, apply):
    """Side-by-side migration. Source is the closed, immediately reusable rollback copy."""
    source = project.project_root(source)
    dest = project.project_root(destination)
    check(not dest.exists() and dest.parent.is_dir() and source not in dest.parents
          and outside_project(dest),
          "Choose an unused private destination outside the source.")
    marker = parse(project.local(source, ".lts/project.json").read_bytes())
    check(marker["version"] == 1, "Unsupported project marker.")
    require_closed(source)
    files, conflicts, preview = migration_plan(source, changes)
    if marker["guide"] != preview["generated"]["AGENTS.md"]["before"] and "AGENTS.md" not in conflicts:
        conflicts.append("AGENTS.md")
    prefs = preview["after"]["policy"]
    result = dict(applied=False, destination=str(dest), policy=prefs, conflicts=conflicts,
                  rollback=str(source), managed=sorted(files), preview=preview)
    if not apply or conflicts:
        return result
    # Reject redirected descendants before copying any private material.
    def ignore(folder, names):
        omitted = {".venv"} if Path(folder) == source else set()
        for name in set(names)-omitted:
            project.local(Path(folder), name)
        return omitted
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)/"upgrade"
        shutil.copytree(source, stage, ignore=ignore)
        check(migration_plan(stage, changes)[2] == preview, "Project changed during copy.")
        for name, content in files.items():
            path = project.local(stage, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        marker["guide"] = digest(files["AGENTS.md"])
        (stage/".lts/project.json").write_bytes(canonical(marker))
        # Convert the previous standalone strategy file only on the new copy.
        old_methods = project.local(stage, ".lts/method-strategy.json")
        save(stage, prefs, methods=preview["after"]["methods"], routes=preview["after"]["routes"])
        if old_methods.is_file():
            old_methods.unlink()
        interpreter(stage)
        require_closed(stage)
        result["checks"] = check_install(stage)
        require_closed(source)
        check(not dest.exists() and outside_project(dest), "Destination changed during upgrade.")
        stage.rename(dest)
    return dict(result, applied=True)
