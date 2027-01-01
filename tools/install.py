"""Install a trusted source checkout or pinned wheel in a new, isolated virtual environment."""
import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SKILL_DATA = "skill_data"
sys.path.insert(0, str(ROOT))
from lts_research.private_path import outside_git


def verify(wheel, expected=None):
    actual = sha256(wheel.read_bytes()).hexdigest()
    if expected and actual != expected.lower():
        raise SystemExit("Wheel SHA-256 mismatch.")
    with ZipFile(wheel) as z:
        if len(set(z.namelist())) != len(z.namelist()) or z.testzip():
            raise SystemExit("Invalid wheel.")
        for source in (ROOT/".agents/skills").glob("*/SKILL.md"):
            name = source.parent.name
            if z.read(f"lts_research/{SKILL_DATA}/{name}/SKILL.md") != source.read_bytes():
                raise SystemExit("Skill differs from the trusted checkout.")
    print("Verified wheel SHA-256",actual)


def install(args):
    if sys.version_info < (3,11):
        raise SystemExit("Install Python 3.11 or newer.")
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE t USING fts5(body, tokenize='trigram')")
    env = args.environment.absolute()
    project = args.directory.absolute()
    if env == project or env in project.parents or project in env.parents:
        raise SystemExit("Use separate environment and project directories.")
    if not env.parent.is_dir() or not project.parent.is_dir() or not all(
            outside_git(d) for d in (env, project)):
        raise SystemExit("Choose an existing private parent outside Git.")
    if bool(args.wheel) != bool(args.sha256):
        raise SystemExit("Supply both --wheel and --sha256 for offline installation.")
    python = env/("Scripts/python.exe" if sys.platform=="win32" else "bin/python")
    if args.wheel:
        verify(args.wheel,args.sha256)
    print("Reuse" if env.exists() else "Create", env, "and prepare", project, flush=True)
    if args.preview:
        return
    if not env.exists():
        with tempfile.TemporaryDirectory(dir=env.parent) as tmp:
            wheel = args.wheel
            if wheel is None:
                # A clean staging directory prevents stale build trees entering the distribution.
                src = Path(tmp)/"source"
                for folder in ("lts_research",".agents/skills","docs/certificates"):
                    shutil.copytree(ROOT/folder,src/folder,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
                shutil.copyfile(ROOT/"pyproject.toml",src/"pyproject.toml")
                shutil.copyfile(ROOT/"LICENSE",src/"LICENSE")
                shutil.copyfile(ROOT/"CREDITS.md",src/"CREDITS.md")
                shutil.copytree(ROOT/"licenses",src/"licenses")
                subprocess.run([sys.executable,"-I","-m","pip","wheel","--no-deps","-w",tmp,str(src)],check=True)
                wheel, = Path(tmp).glob("lts_research_engine-*.whl")
                verify(wheel)
            subprocess.run([sys.executable,"-I","-m","venv",str(env)],check=True)
            subprocess.run([str(python),"-I","-m","pip","install","--no-deps","--no-index",str(wheel)],check=True)
    if not python.is_file() or not (env/"pyvenv.cfg").is_file():
        raise SystemExit("Use an isolated engine environment or choose a new path.")
    run = [str(python),"-I","-B","-m","lts_research"]
    # Reuse only a matching installed package. A version string alone is insufficient.
    library = Path(subprocess.check_output([str(python),"-I","-B","-c",
        "import pathlib,lts_research; print(pathlib.Path(lts_research.__file__).parent)"],text=True).strip())
    if not library.resolve().is_relative_to(env.resolve()):
        raise SystemExit("The environment does not own this installation.")
    for base,dest in [(ROOT/"lts_research",library),(ROOT/".agents/skills",library/SKILL_DATA)]:
        for path in base.rglob("*"):
            if path.is_file() and path.suffix in (".py",".toml",".json",".md",".js",".css",".html"):
                copy = dest/path.relative_to(base)
                if not copy.is_file() or copy.read_bytes().replace(b"\r\n",b"\n") != path.read_bytes().replace(b"\r\n",b"\n"):
                    raise SystemExit("Installed files differ. Choose a new environment and preview upgrade.")
    cli = [*run,"install",str(project)]
    if args.tokens is not None:
        cli.extend(["--tokens",str(args.tokens)])
    if args.pages:
        cli.extend(["--pages",str(args.pages.absolute())])
    subprocess.run(cli,check=True)
    status = subprocess.run([*run,"--project",str(project),"ready","--text"])
    if status.returncode not in (0,2):
        raise SystemExit(status.returncode)
    print("Project",project,"\nInterpreter",python)
    if status.returncode:
        print("Installation completed with outstanding readiness checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--environment",required=True,type=Path)
    parser.add_argument("--tokens",type=int)
    parser.add_argument("--pages",type=Path)
    parser.add_argument("--wheel",type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--preview",action="store_true")
    install(parser.parse_args())
