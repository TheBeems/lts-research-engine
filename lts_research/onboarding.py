"""Private installation and versioned, non-secret project preferences."""
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile

from . import native, project
from .catalogue import SQLite, build
from .skill_files import installed as skills
from .config import check, fields, parse
from .ledger import canonical, digest
from .store import Store

POLICY = ".lts/policy.json"
DEFAULT = dict(version=1, reserve=30, seconds=3600, tokens=None, publicSubmission=True)
# Projects made with the low-level editor have no spending or publication preferences.
LEGACY = dict(DEFAULT, publicSubmission=False)
PREVIOUS = {
    ".agents/skills/lts-research/SKILL.md": "c1a60a398dae4c208265b61830fa53a3a51da2106fbebaecdbad068a80c13774",
    ".agents/skills/lts-install/SKILL.md": "3e05a9daf08d695ec660d4c98e7eb0edc4503a357f33113b65eb27bafcf9b890",
}
OLD = {
    "AGENTS.md": "1eb565cc9710f9bc37e9d88b4aa6e431f5e9395da98a67237cc8d5ad5ac00076",
    ".agents/skills/lts-research/SKILL.md": "ad8991364f6f44c106eeb851a813f9f9c9d0ed85a70858f88c0bedcbebd53f5b",
    native.GUIDE: "47da1ddb1a37b665a9a530dd179fd6fd23ce235daf65fc0b238f2344f3160e5c",
}


def validate(p):
    fields(p, DEFAULT)
    check(type(p["version"]) is int and p["version"] == 1 and type(p["publicSubmission"]) is bool,
          "Unknown project policy.")
    check(type(p["reserve"]) in (int, float) and 0 <= p["reserve"] < 100
          and type(p["seconds"]) is int and 0 < p["seconds"] <= 3600, "Invalid project limits.")
    n = p["tokens"]
    check(n is None or (type(n) is int and 10 <= n < 2**53), "Invalid token budget.")
    return p


def policy(root):
    path = project.local(root, POLICY)
    return validate(parse(path.read_bytes())) if path.exists() else LEGACY.copy()


def save(root, prefs):
    path = project.local(root, POLICY)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(canonical(validate(prefs)))
    Path(out.name).replace(path)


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


def require_closed(root):
    state = last(root)
    check(not state or state["closed"], "Close or reconcile the existing session first.")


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


def install(root, changes, pages=None, preview=False):
    root = project.project_root(root)
    prefs = validate(DEFAULT | changes)
    if root.exists():
        check(project.local(root, POLICY).is_file(), "Choose a new directory or use upgrade for an older project.")
        current = policy(root)
        check(all(current[k] == v for k, v in changes.items()), "Settings differ. Use configure explicitly.")
        return dict(created=False, project=str(root), checks=check_install(root), policy=current)
    check(root.parent.is_dir() and not any((d/".git").exists() or (d/".lts/project.json").exists()
                                         for d in root.parents), "Choose a private parent outside existing projects.")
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
            from .public import listing
            dest = stage/"workspace/discovery.sqlite"
            build(dest, listing(pages))
            result["catalogue"] = smoke(dest)
        else:
            # Exercise the actual SQLite adapter without leaving demo inputs in the workspace.
            from .catalogue import Catalogue
            path = Path(tmp)/"probe.sqlite"
            build(path, Catalogue("probe", [dict(id="a", decl="a", source="probe", status="test", text="a")]))
            check(smoke(path)["matches"] == 1, "SQLite lookup failed.")
        result.update(created=True, checks=check_install(stage))
        check(not root.exists(), "Destination changed during installation.")
        stage.rename(root)
    return result


def upgrade(source, destination, changes, apply):
    """Side-by-side migration. Source is the closed, immediately reusable rollback copy."""
    source = project.project_root(source)
    dest = project.project_root(destination)
    check(not dest.exists() and dest.parent.is_dir() and source not in dest.parents
          and not any((d/".git").exists() or (d/".lts/project.json").exists() for d in dest.parents),
          "Choose an unused private destination outside the source.")
    marker = parse(project.local(source, ".lts/project.json").read_bytes())
    check(marker["version"] == 1 and marker["guide"] == digest(project.local(source, "AGENTS.md").read_bytes()),
          "Source guide and project marker disagree.")
    require_closed(source)
    prefs = policy(source) if project.local(source, POLICY).exists() else DEFAULT
    prefs = validate(prefs | changes)
    files = skills() | {"AGENTS.md": project.GUIDE.read_text("utf8").encode()}
    conflicts = []
    for name, content in files.items():
        path = project.local(source, name)
        if path.exists() and digest(path.read_bytes()) not in (digest(content), OLD.get(name), PREVIOUS.get(name)):
            conflicts.append(name)
    result = dict(applied=False, destination=str(dest), policy=prefs, conflicts=conflicts,
                  rollback=str(source), managed=sorted(files))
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
        for name, content in files.items():
            path = project.local(stage, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        marker["guide"] = digest(files["AGENTS.md"])
        (stage/".lts/project.json").write_bytes(canonical(marker))
        save(stage, prefs)
        interpreter(stage)
        require_closed(stage)
        result["checks"] = check_install(stage)
        require_closed(source)
        check(not dest.exists(), "Destination already exists.")
        stage.rename(dest)
    return dict(result, applied=True)
