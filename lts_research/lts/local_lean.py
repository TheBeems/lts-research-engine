"""Explicit, offline local Lean diagnostics. Never an official LTS verdict.

A dedicated, trusted installation of public dependencies is bound by the host;
normal installation, profile previews and disabled projects never probe it.
"""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
from time import monotonic, sleep
import sys

from lts_research import project
from lts_research.config import ConfigError, check, parse
from lts_research.ledger import canonical
from lts_research.store import Store
from lts_research.lts.verification import valid_path

CONFIG = ".lts/local-lean.json"
LOCK = ".lts/local-lean.lock"
SHA = re.compile(r"[0-9a-f]{40}")
TOOLCHAIN = re.compile(r"leanprover/lean4:v(\d+\.\d+\.\d+(?:-rc\d+)?)")
MAX_FILE = 524288
MAX_LOG = 32768
MAX_SECONDS = 3600


def granted(root, role):
    with Store(project.settings(root), readonly=True) as db:
        run = db.bind({})
    lean = run["permissions"]["localLean"]
    if not lean["enabled"]:
        return "off"
    if os.environ.get("OMA_NO_LOCAL_CHECKS", "0") != "0":
        return "blocked by host"
    if lean["backend"] != "lean-cli" or role not in lean["roles"]:
        return "role or backend unavailable"
    return "requested"


def git(directory, *args):
    env = dict(PATH="/usr/bin:/bin", HOME="/nonexistent", GIT_CONFIG_GLOBAL="/dev/null",
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1",
               GIT_OPTIONAL_LOCKS="0")
    try:
        result = subprocess.run(["/usr/bin/git", "--no-replace-objects", "-c", "core.fsmonitor=false",
                             "-c", "core.hooksPath=/dev/null", "-C", str(directory), *args],
                            env=env, capture_output=True, timeout=60, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ConfigError("Pinned public checkout unavailable.") from exc
    check(result.returncode == 0, "Pinned public checkout unavailable.")
    return result.stdout


def clean_checkout(directory, expected):
    check(directory.is_dir() and SHA.fullmatch(expected), "Require an exact public checkout revision.")
    check(git(directory, "rev-parse", "HEAD").decode().strip() == expected,
          "Public checkout revision differs.")
    check(not git(directory, "status", "--porcelain", "--untracked-files=normal"),
          "Public checkout has changes; use a dedicated clean checkout.")


def bundle(root, config):
    check(set(config) == {"version", "lts", "fc", "toolchain", "revision", "fcRevision", "leanVersion",
                          "checkerSha256", "compilerSha256", "manifestSha256", "projectBinding"} and config["version"] == 1,
          "Invalid local installation receipt.")
    check(config["projectBinding"] == hashlib.sha256(str(root).encode()).hexdigest(), "Reauthorize local Lean for this project.")
    paths = [project.project_root(Path(config[k])) for k in ("lts", "fc", "toolchain")]
    lts, fc, tool = paths
    check(all(root not in (p, *p.parents) and p not in root.parents for p in paths),
          "Public dependencies must be outside the private research project.")
    check(len(set(paths)) == 3 and all(p not in q.parents for p in paths for q in paths if p != q),
          "Use separate public dependency directories.")
    clean_checkout(lts, config["revision"])
    clean_checkout(fc, config["fcRevision"])
    cat = parse((lts/"data/catalog.json").read_bytes())
    check(cat["meta"]["upstreamCommit"] == config["fcRevision"], "Formal Conjectures pin differs.")
    check((fc/"lean-toolchain").read_text().strip() == "leanprover/lean4:v"+config["leanVersion"],
          "Lean toolchain pin differs.")
    for path, key in ((lts/"tools/check.sh", "checkerSha256"), (tool/"bin/lean", "compilerSha256"),
                      (fc/"lake-manifest.json", "manifestSha256")):
        check(path.is_file() and sha256(path) == config[key], "Toolchain or checker files changed.")
    check((tool/"bin/lake").is_file(), "Lake unavailable.")
    manifest = parse((fc/"lake-manifest.json").read_bytes())
    for package in manifest["packages"]:
        name = package["name"]
        check(re.fullmatch(r"[A-Za-z0-9_-]+", name), "Invalid pinned dependency name.")
        clean_checkout(fc/".lake/packages"/name, package["rev"])
    check((fc/".lake/packages/mathlib/.lake/build/lib/lean/Mathlib.olean").is_file(),
          "Pinned Mathlib cache incomplete; finish explicit setup.")
    return lts, fc, tool


def public_tree(lts, revision, candidate):
    """Check mounted source files match the pinned tree; close sparse import chains."""
    index = {}
    for record in git(lts, "ls-tree", "-r", "-z", revision, "tools", "data", "statements", "reductions").split(b"\0"):
        if not record:
            continue
        meta, path = record.split(b"\t", 1)
        mode, kind, oid = meta.decode("ascii").split()
        name = path.decode("utf-8")
        index[name] = (mode, kind, oid)
    selected = set()
    modules = {}
    for name in index:
        if name.startswith(("reductions/", "statements/")) and name.endswith(".lean"):
            group, filename = name.split("/", 1)
            if "/" in filename:
                continue
            module = ("OMAReductions.R_" if group == "reductions" else "OMAStatements.S_")+re.sub(r"[^A-Za-z0-9]", "_", filename[:-5])
            modules.setdefault(module, []).append(name)
    for group in ("tools", "data", "reductions", "statements"):
        folder = lts/group
        if not folder.is_dir():
            continue
        check(not folder.is_symlink(), "Redirected public source directory.")
        for path in folder.rglob("*"):
            check(not path.is_symlink(), "Redirected public source file.")
            if path.is_dir():
                continue
            name = path.relative_to(lts).as_posix()
            check(path.is_file() and name in index, "Untracked public source file.")
            mode, kind, oid = index[name]
            check(mode in ("100644", "100755") and kind == "blob", "Unsupported public source mode.")
            data = path.read_bytes()
            digest = hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
            check(digest == oid, "Public source bytes changed.")
            selected.add(name)
    check(all(name in selected for name in index if name.startswith(("tools/", "data/"))),
          "Pinned checker or catalogue files missing from the checkout.")
    queue, checked = [candidate.decode("utf-8")], set()
    while queue:
        text = queue.pop()
        for module in re.findall(r"(?m)^\s*import\s+((?:OMAReductions|OMAStatements)\.[A-Za-z0-9_]+)", text):
            if module in checked:
                continue
            checked.add(module)
            paths = modules.get(module, [])
            check(paths and all(name in selected for name in paths),
                  "Sparse checkout lacks one or more exact merged imports (or a module-name collision).")
            queue.extend((lts/name).read_text("utf-8") for name in paths)
    return sorted(checked)


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


@contextmanager
def lock(root):
    check(sys.platform.startswith("linux"), "Isolated Linux Lean backend unavailable.")
    import fcntl  # Linux only; no import/probe in normal installation.
    path = project.local(root, LOCK)
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            check(False, "A local Lean check is already running for this project.")
        yield


@contextmanager
def socket_filter():
    """No sockets (including Unix sockets) or network via io_uring.
    Use libseccomp with Bubblewrap's mount/PID isolation; no unconfined fallback.
    """
    import ctypes as c
    import errno
    sec = c.CDLL("libseccomp.so.2")
    sec.seccomp_init.argtypes = [c.c_uint32]
    sec.seccomp_init.restype = c.c_void_p
    sec.seccomp_syscall_resolve_name.argtypes = [c.c_char_p]
    sec.seccomp_rule_add.argtypes = [c.c_void_p, c.c_uint32, c.c_int, c.c_uint]
    sec.seccomp_export_bpf.argtypes = [c.c_void_p, c.c_int]
    sec.seccomp_release.argtypes = [c.c_void_p]
    ctx = sec.seccomp_init(0x7fff0000)  # SCMP_ACT_ALLOW
    check(ctx, "Could not establish network filter.")
    try:
        # Some names don't exist on a particular native architecture. libseccomp
        # resolves these as pseudo-syscalls; ordinary unknown names fail closed.
        for name in ("socket", "socketpair", "connect", "bind", "listen", "accept", "accept4",
                     "sendto", "sendmsg", "sendmmsg", "recvmsg", "recvmmsg", "io_uring_setup",
                     "io_uring_enter", "io_uring_register", "pidfd_getfd", "ptrace",
                     "process_vm_readv", "process_vm_writev", "bpf", "setns", "unshare"):
            syscall = sec.seccomp_syscall_resolve_name(name.encode())
            check(syscall >= 0 and sec.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, syscall, 0) == 0,
                  "Could not establish network/process filter.")
        with tempfile.TemporaryFile() as filt:
            check(sec.seccomp_export_bpf(ctx, filt.fileno()) == 0, "Could not export network filter.")
            filt.seek(0)
            yield filt.fileno()
    finally:
        sec.seccomp_release(ctx)


def sandbox(tool, work, fd, memory, seconds):
    check(os.name == "posix" and Path("/usr/bin/bwrap").is_file()
          and Path("/usr/bin/prlimit").is_file(), "Isolated Linux Lean backend unavailable.")
    args = ["/usr/bin/prlimit", f"--as={memory*4*1024*1024}", f"--cpu={seconds+1}",
            "--fsize=16777216", "--core=0", "--", "/usr/bin/bwrap", "--unshare-user",
            "--unshare-pid", "--unshare-ipc", "--unshare-uts", "--disable-userns", "--die-with-parent",
            "--new-session", "--cap-drop", "ALL", "--clearenv", "--seccomp", str(fd)]
    for path in ("/usr", "/lib", "/lib64"):
        if Path(path).exists():
            args += ["--ro-bind", path, path]
    return args + ["--symlink", "usr/bin", "/bin", "--proc", "/proc", "--dev", "/dev",
                   "--tmpfs", "/tmp", "--dir", "/home", "--dir", "/home/lean",
                   "--ro-bind", str(tool), "/lean", "--bind", str(work), "/work",
                   "--setenv", "HOME", "/home/lean", "--setenv", "PATH", "/lean/bin:/usr/bin:/bin",
                   "--setenv", "LC_ALL", "C.UTF-8", "--setenv", "GIT_CONFIG_NOSYSTEM", "1",
                   "--setenv", "GIT_CONFIG_GLOBAL", "/dev/null", "--setenv", "GIT_TERMINAL_PROMPT", "0",
                   "--setenv", "GIT_NO_LAZY_FETCH", "1", "--setenv", "LEAN_NUM_THREADS", "1"]


def resident_kib(pid):
    """Conservatively sum RSS of current descendants (shared pages may repeat)."""
    seen, queue, total = set(), [pid], 0
    while queue:
        current = queue.pop()
        if current in seen:
            continue
        seen.add(current)
        try:
            for line in Path(f"/proc/{current}/status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    total += int(line.split()[1])
                    break
            for child_file in Path(f"/proc/{current}/task").glob("*/children"):
                queue.extend(map(int, child_file.read_text().split()))
        except (FileNotFoundError, ProcessLookupError):
            pass
    return total


def launch(argv, fd, timeout, allowed, memory_mib=None):
    start = monotonic()
    with tempfile.TemporaryFile() as log:
        with subprocess.Popen(argv, env={"PATH": "/usr/bin:/bin"}, stdin=subprocess.DEVNULL,
                              stdout=log, stderr=subprocess.STDOUT, pass_fds=(fd,),
                              start_new_session=True) as child:
            try:
                while child.poll() is None:
                    if monotonic() - start >= timeout:
                        return stop(child, "timed_out", start, log)
                    if not allowed():
                        return stop(child, "cancelled", start, log)
                    if memory_mib and resident_kib(child.pid) > memory_mib*1024:
                        return stop(child, "memory_limit", start, log)
                    sleep(.2)
            except BaseException:
                stop(child, "cancelled", start, log)
                raise
            return result(child.returncode, "completed", start, log)


def result(rc, status, start, log):
    log.seek(max(0, log.seek(0, os.SEEK_END)-MAX_LOG))
    return dict(exitCode=rc, status=status, seconds=round(monotonic()-start, 3),
                messages=log.read().decode("utf-8", "replace"))


def stop(child, status, start, log):
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait()
    return result(child.returncode, status, start, log)


def probe(tool, work, version):
    # Test that both the credentials/filesystem boundary and actual socket filter
    # hold before launching any private candidate. No dependency on network I/O.
    code = ("import os,socket,errno; assert not os.path.exists('/workspace'); "
            "assert not os.path.exists('/root'); assert not os.getenv('GH_TOKEN'); "
            "assert not os.getenv('GITHUB_TOKEN');\n"
            "for family in (socket.AF_INET,socket.AF_INET6,socket.AF_UNIX):\n"
            " try: socket.socket(family,socket.SOCK_STREAM)\n"
            " except OSError as e: assert e.errno == errno.EPERM\n"
            " else: raise RuntimeError('socket permitted')\n")
    with socket_filter() as fd:
        args = sandbox(tool, work, fd, 4096, 30)
        verified = launch(args+["--chdir", "/work", "/usr/bin/python3", "-I", "-c", code], fd, 30, lambda: True)
        check(verified["status"] == "completed" and verified["exitCode"] == 0,
              "Local Lean isolation probe failed; no private proof executed.")
        # The first child consumed a separate file description; rewind for the next.
    with socket_filter() as fd:
        run = launch(sandbox(tool, work, fd, 4096, 30)+["--chdir", "/work", "/lean/bin/lean", "--version"],
                     fd, 30, lambda: True)
        check(run["exitCode"] == 0 and re.search(r"version " + re.escape(version) + r"(?:,|\s|$)", run["messages"]),
              "Installed Lean version does not match the pinned toolchain.")


def configure(root, args):
    check(args.authorize, "Explicit local installation authorization is required.")
    check(granted(root, args.role) == "requested", "Enable the CLI backend and grant the selected role first.")
    from lts_research.onboarding import require_closed
    require_closed(root)
    lts, fc, tool = [project.project_root(p) for p in (args.lts, args.fc, args.toolchain)]
    # Paths are explicitly chosen by the operator, not by an input proof or profile import.
    version = TOOLCHAIN.fullmatch((fc/"lean-toolchain").read_text().strip())
    check(version is not None, "Require the pinned Lean release toolchain.")
    config = dict(version=1, projectBinding=hashlib.sha256(str(root).encode()).hexdigest(),
                  lts=str(lts), fc=str(fc), toolchain=str(tool), revision=args.revision,
                  fcRevision=parse((lts/"data/catalog.json").read_bytes())["meta"]["upstreamCommit"],
                  leanVersion=version.group(1),
                  checkerSha256=sha256(lts/"tools/check.sh"), compilerSha256=sha256(tool/"bin/lean"),
                  manifestSha256=sha256(fc/"lake-manifest.json"))
    with lock(root):
        bundle(root, config)
        with tempfile.TemporaryDirectory(dir=project.local(root, "workspace")) as temporary:
            probe(tool, Path(temporary), config["leanVersion"])
        path = project.local(root, CONFIG)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            out.write(canonical(config))
        Path(out.name).replace(path)
    return dict(status="ready", revision=config["revision"], fcRevision=config["fcRevision"],
                toolchain=config["leanVersion"], officialLean=False)


def allowed(root, role):
    if granted(root, role) != "requested" or project.local(root, ".lts/STOP").exists():
        return False
    from lts_research.research import dot_mode
    from lts_research import onboarding
    from contextlib import closing
    import sqlite3
    from time import time
    path = project.local(root, dot_mode.LEDGER)
    if path.is_file():
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
            state = dot_mode.current(db)
        if state and not state["closed"] and dot_mode.expired(state, time(), monotonic()):
            return False
    native = onboarding.last(root)
    if native and not native["closed"] and time() >= native["deadline"]:
        return False
    return True


def read_receipt(root, role):
    status = granted(root, role)
    if status != "requested":
        return status, None
    if not project.local(root, CONFIG).is_file():
        return "setup required", None
    config = parse(project.local(root, CONFIG).read_bytes())
    if config.get("projectBinding") != hashlib.sha256(str(root).encode()).hexdigest():
        return "setup required", None
    return "configured", config


def run_check(root, args, config):
    check(allowed(root, args.role), "Local Lean denied.")
    check(args.revision == config["revision"], "Current source revision differs; refresh explicit setup.")
    check(1 <= args.seconds <= MAX_SECONDS and 1024 <= args.memory_mib <= 16384,
          "Invalid local diagnostic limit.")
    candidate = project.local(root, args.file)
    check(candidate.is_file() and candidate.suffix == ".lean" and candidate.stat().st_size <= MAX_FILE,
          "Expected a bounded private Lean file.")
    check(Path(args.file).parts[0] in ("proofs", "experiments"), "Use a private proof or experiment.")
    body = candidate.read_bytes()
    official = args.action == "check"
    if official:
        check(valid_path(args.submission_path), "Expected the exact LTS contribution path.")
    with lock(root):
        lts, fc, tool = bundle(root, config)
        merged_modules = public_tree(lts, config["revision"], body)
        with tempfile.TemporaryDirectory(dir=project.local(root, "workspace"), prefix="lean-") as temp:
            work = Path(temp)
            probe(tool, work, config["leanVersion"])
            f = work/"fc"
            f.mkdir()
            # Root files are public; the checker can edit the isolated lakefile.
            # Source and dependency cache directories are read-only mounts.
            names = ("FormalConjectures", "FormalConjecturesForMathlib", "FormalConjecturesUtil",
                     "FormalConjecturesTest", ".git")
            mounts = []
            for name in names:
                src = fc/name
                if src.is_dir():
                    (f/name).mkdir()
                    mounts += ["--ro-bind", str(src), "/work/fc/"+name]
            for name in ("lakefile.toml", "lake-manifest.json", "lean-toolchain",
                         "FormalConjectures.lean", "FormalConjecturesForMathlib.lean",
                         "FormalConjecturesUtil.lean"):
                if (fc/name).is_file():
                    shutil.copyfile(fc/name, f/name)
            (f/".lake/packages").mkdir(parents=True)
            # Lake updates dependency trace hashes even when all oleans are cached.
            # A copy-on-write overlay isolates those writes without copying gigabytes
            # or exposing the shared public cache to candidate execution.
            for folder in ("cache-upper", "cache-work"):
                (work/folder).mkdir()
            mounts += ["--overlay-src", str(fc/".lake/packages"), "--overlay",
                       str(work/"cache-upper"), str(work/"cache-work"), "/work/fc/.lake/packages"]
            if (fc/".lake/build").is_dir():
                shutil.copytree(fc/".lake/build", f/".lake/build")
            # Wrapper applies a bounded thread/heap budget without modifying the
            # trusted checker source. Lake's env command is explicitly routed
            # through the same compiler wrapper.
            (work/"bin").mkdir()
            (work/"bin/lean").write_text(f'#!/bin/sh\nexec /lean/bin/lean -j1 -M{args.memory_mib*2} "$@"\n')
            (work/"bin/lake").write_text('#!/bin/sh\nif [ "$1" = env ] && [ "$2" = lean ]; then shift 2; exec /lean/bin/lake env /work/bin/lean "$@"; fi\nexec /lean/bin/lake --no-cache "$@"\n')
            for wrapper in (work/"bin").iterdir():
                wrapper.chmod(0o700)
            mounts += ["--ro-bind", str(work/"bin"), "/work/bin",
                       "--setenv", "PATH", "/work/bin:/lean/bin:/usr/bin:/bin"]
            candidate_dir = work/"candidate"
            candidate_dir.mkdir()
            if official:
                # lint resolves the ancestor files relative to its working
                # directory. Stage a private copy of public prerequisites there.
                for folder in ("reductions", "statements"):
                    if (lts/folder).is_dir():
                        shutil.copytree(lts/folder, candidate_dir/folder)
            submission = args.submission_path if official else "Draft.lean"
            dest = candidate_dir/submission
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(body)
            mounts += ["--ro-bind", str(candidate_dir), "/work/candidate"]
            if official or merged_modules:
                mounts += ["--dir", "/base"]
                for name in ("tools", "data", "reductions", "statements"):
                    if (lts/name).is_dir():
                        mounts += ["--ro-bind", str(lts/name), "/base/"+name]
            if official:
                (work/"base-paths").write_bytes(git(lts, "ls-tree", "-r", "--name-only", config["revision"]))
                command = ["--chdir", "/work/candidate", "--setenv", "OMA_FC", "/work/fc",
                           "--setenv", "OMA_LINT_MERGED", "1", "--setenv", "OMA_LINT_BASE_FILES", "/work/base-paths",
                           "/bin/bash", "/base/tools/check.sh", "/work/candidate/"+submission, "/work/verdict.json"]
            else:
                imports = re.findall(r"(?m)^\s*import\s+((?:OMAReductions|OMAStatements|FormalConjectures|FormalConjecturesForMathlib|FormalConjecturesUtil)\.[A-Za-z0-9_.]+)",
                                     body.decode("utf-8"))
                if imports:
                    with (f/"lakefile.toml").open("a", encoding="utf-8") as lakefile:
                        for library in ("OMAReductions", "OMAStatements"):
                            (f/library).mkdir()
                            lakefile.write(f'\n[[lean_lib]]\nname = "{library}"\nglobs = ["{library}.+"]\nleanOptions = {{ autoImplicit = true, relaxedAutoImplicit = true }}\n')
                    script = 'set -eu\nfor module in "$@"; do\n  case "$module" in\n    OMA*) lean --run /base/tools/oma_stage.lean /base "$module"; python3 -I /base/tools/lint.py --merged /work/fc "$module" >/dev/null ;;\n  esac\n  lake build "$module"\ndone\nexec lake env lean --json /work/candidate/Draft.lean\n'
                    command = ["--chdir", "/work/fc", "/bin/bash", "-c", script, "draft", *imports]
                else:
                    command = ["--chdir", "/work/fc", "/work/bin/lake", "env", "lean", "--json",
                               "/work/candidate/Draft.lean"]
            with socket_filter() as fd:
                run = launch(sandbox(tool, work, fd, args.memory_mib, args.seconds)+mounts+command,
                             fd, args.seconds, lambda: allowed(root, args.role) and read_receipt(root, args.role)[1] == config,
                             args.memory_mib)
            verdict = None
            if official and not (work/"verdict.json").is_symlink() and (work/"verdict.json").is_file() and (work/"verdict.json").stat().st_size <= 1024*1024:
                verdict = parse((work/"verdict.json").read_bytes())
            passed = run["status"] == "completed" and run["exitCode"] == 0 and (
                not official or isinstance(verdict, dict) and verdict.get("verdict") == "accepted")
            return dict(**run, kind="local-lts-check" if official else "local-diagnostic",
                        revision=config["revision"], fcRevision=config["fcRevision"], toolchain=config["leanVersion"],
                        checkerSha256=config["checkerSha256"], digest=hashlib.sha256(body).hexdigest(),
                        localVerdict=verdict, passed=passed, officialLean=False, officialVerdict=None)


def commands(groups):
    tasks = groups.add_parser("lean", help="explicit optional offline Lean diagnostics").add_subparsers(dest="action", required=True)
    for action in ("status", "setup", "install", "compile", "check"):
        cmd = tasks.add_parser(action)
        cmd.add_argument("--role", default="formalizer")
        if action == "status":
            cmd.add_argument("--probe", action="store_true")
        if action in ("install", "setup"):
            for key in (("lts", "directory") if action == "install" else ("lts", "fc", "toolchain")):
                cmd.add_argument("--"+key, type=Path, required=True)
            cmd.add_argument("--revision", required=True)
            cmd.add_argument("--authorize", action="store_true")
            if action == "install":
                cmd.add_argument("--release-sha256", required=True)
        if action in ("compile", "check"):
            cmd.add_argument("file")
            cmd.add_argument("--revision", required=True)
            cmd.add_argument("--receipt", help="new project-relative JSON in reports/")
            cmd.add_argument("--seconds", type=int, default=300 if action == "compile" else 1200)
            cmd.add_argument("--memory-mib", type=int, default=8192)
        if action == "check":
            cmd.add_argument("--submission-path", required=True)


def execute(args):
    root = project.project_root(args.project) if args.project else None
    check(root is not None, "Select a specific private research project.")
    if args.action == "setup":
        return configure(root, args)
    if args.action == "install":
        from lts_research.lts.lean_install import install
        return install(root, args)
    status, config = read_receipt(root, args.role)
    if args.action == "status":
        if config and args.probe:
            with lock(root):
                _, _, tool = bundle(root, config)
                with tempfile.TemporaryDirectory(dir=project.local(root, "workspace")) as tmp:
                    probe(tool, Path(tmp), config["leanVersion"])
            status = "ready"
        return dict(status=status, configured=config is not None, officialLean=False,
                    revision=config["revision"] if config else None)
    check(config is not None, "Local Lean is off, denied or not configured.")
    receipt = None
    if args.receipt:
        check(Path(args.receipt).parts[0] == "reports" and Path(args.receipt).suffix == ".json",
              "Use a new private reports/*.json receipt.")
        receipt = project.local(root, args.receipt)
        check(not receipt.exists() and receipt.parent.is_dir(), "Choose an unused local receipt path.")
    output = run_check(root, args, config)
    if receipt:
        with receipt.open("xb") as out:
            out.write(canonical(output))
    return output
