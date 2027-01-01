"""Project-local, bare Git copy of the official public source repository."""
from pathlib import Path
import os
import subprocess

from lts_research import project
from lts_research.config import ConfigError, check
from lts_research.lts.github_backoff import refusal
from lts_research.lts.network import attempt, cache_hit
from lts_research.lts.screen import sha
from lts_research.lts.verification import UPSTREAM

DIRECTORY = "workspace/lts-upstream.git"
REF = "refs/lts-cache/main"
COMPARISON_REF = "refs/lts-cache/comparison"
ORIGIN = f"https://github.com/{UPSTREAM}.git"


class SourceCache:
    def __init__(self, path):
        self.path = path

    def _run(self, *arguments, directory=True, fetching=False, offline=False):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
        if offline:
            env["GIT_ALLOW_PROTOCOL"]=""
        args = ["git", "--no-replace-objects", "-c", "protocol.allow=never", "-c", "protocol.https.allow="+("never" if offline else "always"),
                "-c", "http.followRedirects=false", "-c", "credential.helper=",
                "-c", "maintenance.auto=false", "-c", "fetch.fsckObjects=true"]
        if directory:
            args += ["--git-dir", str(self.path)]
        try:
            if fetching:
                with attempt("github","fetch",75) as measured:
                    r = subprocess.run([*args,*arguments],capture_output=True,env=env,timeout=75,cwd=self.path.parent)
                    measured.result(r)
            else:
                r = subprocess.run([*args,*arguments],capture_output=True,env=env,timeout=15,cwd=self.path.parent)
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
        else:
            cache_hit("github")
        return dict(status="cached", revision=expected)

    def ref(self):
        if not self.present():
            return None
        result = self._run("rev-parse", "--verify", REF+"^{commit}")
        return sha(result.stdout.strip().decode("ascii")) if not result.returncode else None

    def pinned(self, revision):
        return self.ref() == sha(revision)

    def comparison_ref(self):
        if not self.present():
            return None
        result = self._run("rev-parse", "--verify", COMPARISON_REF+"^{commit}")
        return sha(result.stdout.strip().decode("ascii")) if not result.returncode else None

    def sync_comparison(self, expected):
        """Fetch a comparison-authenticated SHA without moving the active pin."""
        expected = sha(expected)
        check(self.present(), "Missing initialized public source cache.")
        if expected not in (self.ref(), self.comparison_ref()):
            result = self._run("fetch", "--depth=1", "--no-tags", "--no-recurse-submodules",
                               "--filter=blob:none", ORIGIN, expected, fetching=True)
            check(result.returncode == 0, "Could not synchronize exact comparison revision. No alternate route tried.")
            fetched = self._run("rev-parse", "--verify", "FETCH_HEAD^{commit}")
            check(fetched.returncode == 0 and fetched.stdout.strip().decode("ascii") == expected,
                  "Fetched comparison revision differs. Do not use the snapshot.")
            check(self._run("update-ref", COMPARISON_REF, expected).returncode == 0,
                  "Cannot record pinned comparison revision.")
        return dict(status="cached", revision=expected)

    def comparison_tree(self, revision):
        """Complete mode-aware tree for a freshly authenticated comparison."""
        revision = sha(revision)
        check(revision in (self.ref(), self.comparison_ref()), "Comparison revision is not pinned.")
        result = self._run("ls-tree", "-r", "-z", revision)
        raw = result.stdout
        check(result.returncode == 0 and len(raw) <= 64_000_000
              and (not raw or raw.endswith(b"\0")), "Incomplete cached comparison tree.")
        rows = {}
        for entry in raw.split(b"\0")[:-1]:
            parts = entry.split(b"\t", 1)
            check(len(parts) == 2, "Invalid cached comparison entry.")
            try:
                fields = parts[0].decode("ascii").split()
                path = parts[1].decode("utf-8")
            except UnicodeError as exc:
                raise ConfigError("Invalid cached comparison encoding.") from exc
            check(len(fields) == 3, "Invalid cached comparison metadata.")
            mode, kind, oid = fields
            check(path and path not in rows and (mode, kind) in (
                ("100644", "blob"), ("100755", "blob"), ("120000", "blob"), ("160000", "commit")),
                "Duplicate or invalid cached comparison path.")
            rows[path] = (mode, kind, sha(oid))
        return rows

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

    def flat_tree_object(self, tree, max_bytes):
        """Read a present local Git tree only. Never fetch a missing object."""
        tree = sha(tree)
        if not self.present():
            return None
        kind = self._run("cat-file", "-t", tree, offline=True)
        if kind.returncode:
            return None
        check(kind.stdout.strip() == b"tree", "Wrong cached registry Git object type.")
        size = self._run("cat-file", "-s", tree, offline=True)
        check(not size.returncode and size.stdout.strip().isdigit()
              and int(size.stdout) <= max_bytes, "Oversized cached registry Git object.")
        result = self._run("cat-file", "tree", tree, offline=True)
        check(not result.returncode and len(result.stdout) == int(size.stdout),
              "Incomplete cached registry Git object.")
        return result.stdout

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
    from lts_research.lts.public_github import PublicGitHub
    from lts_research.store import Store
    from lts_research.lts.github_evidence import authorize_read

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
