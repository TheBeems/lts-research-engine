"""Explicit, isolated local research workspaces. Never adopt an existing directory."""
from contextlib import closing
from pathlib import Path
import sqlite3
import stat

from .codex_preview import BASE
from .config import check, parse
from .ledger import canonical, digest
from .skill_files import installed
from .store import Store
from .vault import archive

FOLDERS = (".lts", ".lts/settings", ".agents/skills", "vault", "workspace",
           "experiments", "proofs", "reports")
GUIDE = BASE / "research" / "AGENTS.md"


def commands(root, groups):
    access = root.add_mutually_exclusive_group()
    access.add_argument("--config-dir", type=Path)
    access.add_argument("--project", type=Path, help="use only this research workspace")
    init = groups.add_parser("init", help="minimal local project without Codex setup. Use install for research")
    init.add_argument("directory", type=Path)
    init.add_argument("--pilot", action="store_true", help="select Deep research and initialize history")
    groups.add_parser("doctor", help="check the project locally without probing services")


def local(root, name):
    """Reject links, junctions and redirection at every project path component."""
    check(not Path(name).anchor, "Expected a project-relative path.")
    path = root
    for part in Path(name).parts:
        check(part not in ("..", ".") and Path(part).name == part, "Invalid project path.")
        path = path / part
        check(not path.is_symlink() and path.resolve() == path, "Project path redirected.")
    return path


def project_root(directory):
    # Inspect before resolving. On Windows a junction need not be a symlink.
    path = directory.absolute()
    for part in (path, *path.parents):
        if part.exists() or part.is_symlink():
            flags = getattr(part.lstat(), "st_file_attributes", 0)
            check(not part.is_symlink() and not flags & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                  "Project root redirected.")
    return path.resolve()


def initialize(directory, pilot=False):
    directory = project_root(directory)
    check(not directory.exists() and not directory.is_symlink(), "Choose a new project directory.")
    directory.mkdir(mode=0o700, exist_ok=False)
    root = directory.resolve()
    for name in FOLDERS:
        (root/name).mkdir(mode=0o700, parents=True, exist_ok=False)
    content = GUIDE.read_text(encoding="utf-8").encode()
    (root/"AGENTS.md").write_bytes(content)
    for name, markdown in installed().items():
        if name == ".agents/skills/lts-delegation/SKILL.md":
            continue  # Installed with the Codex reservation workflow.
        path = root / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(markdown)
    (root/".gitignore").write_bytes(b"*\n")
    with Store(root/".lts/settings") as db:
        run = db.bind({"profileId": "deep-research"} if pilot else {}, action="select")
    if pilot:
        with archive(root/"vault/history", run["permissions"]["storage"], create=True):
            pass
    # Write the marker last. A partial workspace is never a valid project.
    (root/".lts/project.json").write_bytes(canonical(dict(version=1, guide=digest(content))))
    return doctor(root)


def settings(directory):
    check(directory is not None, "Select a workspace with --project DIRECTORY.")
    root = project_root(directory)
    marker = parse(local(root, ".lts/project.json").read_bytes())
    check(isinstance(marker, dict) and marker.get("version") == 1, "Unknown workspace format.")
    guide = local(root, "AGENTS.md").read_bytes()
    check(digest(guide) == marker.get("guide") == digest(GUIDE.read_text("utf-8").encode()),
          "Research guide changed. Inspect it and use a matching installation.")
    for name in FOLDERS:
        check(local(root, name).is_dir(), "Incomplete research workspace.")
    path = local(root, ".lts/settings/settings.sqlite3")
    check(path.is_file() and path.stat().st_size > 0, "Missing project settings.")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        check(db.execute("PRAGMA user_version").fetchone() == (1,)
              and db.execute("SELECT id FROM selection WHERE id=1").fetchone(),
              "Incomplete project settings.")
    return path.parent


def doctor(directory):
    from .onboarding import policy
    folder = settings(directory)
    prefs = policy(directory.resolve())
    with Store(folder) as db:
        check(db.db.execute("PRAGMA quick_check").fetchone() == ("ok",), "Damaged settings.")
        run = db.bind({})
    access = run["permissions"]
    history = "disabled" if access["storage"] == "none" else "absent"
    if history != "disabled":
        path = local(directory.resolve(), "vault/history")
        if path.exists():
            with archive(path, access["storage"]) as vault:
                vault.checkpoint()
            history = "ready"
    with closing(sqlite3.connect(":memory:")) as probe:
        probe.execute("CREATE VIRTUAL TABLE docs USING fts5(body, tokenize='trigram')")
    return dict(version=1, settings="project", guide="matched", sqlite=sqlite3.sqlite_version,
                history=history, profile=run["profileId"], team=run["teamId"],
                mode=run["researchMode"], strategy=run["searchStrategy"],
                localLean=access["localLean"]["effective"], localLeanRequested=access["localLean"]["enabled"], learning=access["learning"],
                limitMinutes=prefs["seconds"]/60, paidCredits=False, publication=prefs["publicSubmission"],
                reserve=prefs["reserve"], tokenCap=prefs["tokens"], providers="unprobed",
                dispatch=False)
