"""Project-local, bare Git copy of the official public source repository."""
from pathlib import Path
import os
import subprocess

from . import project
from .config import ConfigError, check
from .github_backoff import refusal
from .screen import sha
from .verification import UPSTREAM

DIRECTORY = "workspace/lts-upstream.git"
REF = "refs/lts-cache/main"
ORIGIN = f"https://github.com/{UPSTREAM}.git"


class SourceCache:
    def __init__(self, path):
        self.path = path

    def _run(self, *arguments, directory=True, fetching=False):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
        args = ["git", "--no-replace-objects", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
                "-c", "http.followRedirects=false", "-c", "credential.helper=",
                "-c", "maintenance.auto=false", "-c", "fetch.fsckObjects=true"]
        if directory:
            args += ["--git-dir", str(self.path)]
        try:
            r = subprocess.run([*args, *arguments], capture_output=True, env=env,
                               timeout=75 if fetching else 15, cwd=self.path.parent)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ConfigError("Public source cache unavailable.") from exc
        if fetching and r.returncode:
            from time import time
            rate = refusal(r.stderr, {}, time())
            if rate:
                raise rate
        return r

    def present(self):
        if not self.path.exists():
            return False
        check(self.path.is_dir() and not self.path.is_symlink()
              and self._run("rev-parse", "--is-bare-repository").stdout.strip() == b"true",
              "The project source cache is not a bare repository.")
        return True

    def sync(self, expected, *, exact=False, tree_only=False):
        expected = sha(expected)
        check(not tree_only or exact, "A tree-only fetch requires an exact revision.")
        if not self.present():
            check(self._run("init", "--bare", "--template=", str(self.path), directory=False).returncode == 0,
                  "Cannot initialize the project source cache.")
        check(self.present(), "Missing initialized source cache.")
        if self.ref() != expected:
            filter_args = ("--filter=blob:none",) if tree_only else ()
            result = self._run("fetch", "--depth=1", "--no-tags", "--no-recurse-submodules",
                               *filter_args, ORIGIN, expected if exact else "refs/heads/main", fetching=True)
            check(result.returncode == 0, "Could not synchronize public main. No alternate route tried.")
            fetched = self._run("rev-parse", "--verify", "FETCH_HEAD^{commit}")
            check(fetched.returncode == 0 and fetched.stdout.strip().decode("ascii") == expected,
                  "Public main moved during sync or fetched revision differs. Do not use the snapshot.")
            check(self._run("update-ref", REF, expected).returncode == 0, "Cannot record pinned cache revision.")
        return dict(status="cached", revision=expected)

    def ref(self):
        if not self.present():
            return None
        result = self._run("rev-parse", "--verify", REF+"^{commit}")
        return sha(result.stdout.strip().decode("ascii")) if not result.returncode else None

    def pinned(self, revision):
        return self.ref() == sha(revision)

    def tree(self, revision):
        result = self._run("ls-tree", "-r", "-z", sha(revision))
        check(result.returncode == 0 and len(result.stdout) <= 64_000_000, "Incomplete cached source tree.")
        rows = {}
        for entry in result.stdout.split(b"\0")[:-1]:
            meta, name = entry.split(b"\t", 1)
            mode, kind, blob = meta.decode("ascii").split()
            path = name.decode("utf-8")
            check(path not in rows, "Duplicate cached source path.")
            if kind == "blob" and mode in ("100644", "100755"):
                rows[path] = sha(blob)
        return rows

    def has_blob(self, blob):
        return self._run("cat-file", "-e", sha(blob)+"^{blob}").returncode == 0

    def source(self, blob):
        blob = sha(blob)
        size = self._run("cat-file", "-s", blob)
        check(not size.returncode and size.stdout.strip().isdigit()
              and int(size.stdout) <= 8_388_608, "Missing or oversized cached source.")
        result = self._run("cat-file", "blob", blob)
        check(not result.returncode and len(result.stdout) == int(size.stdout), "Incomplete cached source.")
        return result.stdout.decode("utf-8")


def commands(groups):
    p = groups.add_parser("source-cache", help="maintain a project-local copy of official public GitHub source")
    p.add_argument("action", choices=("status", "sync"))


def execute(args):
    from .public_github import PublicGitHub
    from .store import Store
    from .github_evidence import authorize_read

    check(args.project is not None and args.config_dir is None, "Select a private project with --project.")
    root = project.project_root(Path(args.project))
    mirror = SourceCache(project.local(root, DIRECTORY))
    if args.action == "status":
        return dict(revision=mirror.ref(), liveVerified=False)
    with Store(project.settings(root)) as db:
        permissions = db.bind({})["permissions"]
    authorize_read(permissions)
    api = PublicGitHub.for_project(permissions, root)
    expected = api.revision()
    return api.remote(mirror.sync, expected) | dict(liveVerified=True)
