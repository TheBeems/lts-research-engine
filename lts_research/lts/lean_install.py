"""Explicit installer for the optional Linux CLI backend; no import-time work."""
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from lts_research import project
from lts_research.config import check, parse
from lts_research.lts.local_lean import TOOLCHAIN, clean_checkout, configure, granted, sha256

FC_URL = "https://github.com/google-deepmind/formal-conjectures.git"


def network_env():
    env = dict(PATH="/usr/bin:/bin", HOME="/nonexistent", GIT_CONFIG_GLOBAL="/dev/null",
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        value = os.environ.get(key)
        if value:
            parsed = urlsplit(value)
            check(parsed.scheme in ("http", "https", "socks5", "socks5h")
                  and not parsed.username and not parsed.password, "Credentialed proxies are not forwarded.")
            env[key] = value
    return env


def call(argv, env, timeout):
    try:
        run = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, timeout=timeout,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.SubprocessError):
        check(False, "Optional installation failed or timed out; no local check enabled.")
    check(run.returncode == 0, "Optional installation failed; inspect the trusted source and network.")


def install(root, args):
    check(args.authorize and granted(root, args.role) == "requested",
          "Explicit setup authorization and a CLI role grant are required.")
    from lts_research.onboarding import require_closed
    require_closed(root)
    import platform
    check(platform.system() == "Linux" and platform.machine() == "x86_64",
          "Automatic setup currently supports Linux x86_64; use operator-provided dependencies elsewhere.")
    lts = project.project_root(args.lts)
    dest = project.project_root(args.directory)
    check(root not in (dest, *dest.parents) and dest not in root.parents and not dest.exists()
          and dest.parent.is_dir() and lts not in (dest, *dest.parents) and dest not in lts.parents and root not in (lts, *lts.parents) and lts not in root.parents,
          "Choose a new, separate public dependency directory outside the private project.")
    check(re.fullmatch("[0-9a-f]{64}", args.release_sha256), "Require the official Lean asset SHA-256.")
    clean_checkout(lts, args.revision)
    fc_rev = parse((lts/"data/catalog.json").read_bytes())["meta"]["upstreamCommit"]
    check(re.fullmatch("[0-9a-f]{40}", fc_rev), "Invalid upstream dependency pin.")
    dest.mkdir(mode=0o700)
    fc = dest/"formal-conjectures"
    fc.mkdir(mode=0o700)
    env = network_env()
    git = ["/usr/bin/git", "-C", str(fc), "-c", "credential.helper=",
           "-c", "protocol.allow=never", "-c", "protocol.https.allow=always", "-c", "fetch.fsckObjects=true"]
    call(git+["init", "--template="], env, 30)
    call(git+["fetch", "--depth=1", "--no-tags", "--no-recurse-submodules", FC_URL, fc_rev], env, 900)
    call(git+["checkout", "--detach", "FETCH_HEAD"], env, 180)
    clean_checkout(fc, fc_rev)
    version = TOOLCHAIN.fullmatch((fc/"lean-toolchain").read_text().strip())
    check(version is not None, "Require a pinned official release.")
    version = version.group(1)
    stem = f"lean-{version}-linux"
    archive = dest/(stem+".tar.zst")
    call(["/usr/bin/curl", "--fail", "--silent", "--show-error", "--location", "--proto", "=https",
          "--proto-redir", "=https", "--connect-timeout", "30", "--max-time", "900",
          "--output", str(archive), f"https://github.com/leanprover/lean4/releases/download/v{version}/{stem}.tar.zst"],
         env, 960)
    check(sha256(archive) == args.release_sha256, "Official Lean archive digest mismatch; do not extract.")
    call(["/usr/bin/tar", "--zstd", "--no-same-owner", "--no-same-permissions", "-xf", str(archive),
          "-C", str(dest)], env, 300)
    tool = dest/stem
    # Only public pinned dependencies, system certificates and DNS are mounted.
    # Network is necessary strictly for this installer; checks use the separate
    # socket-denying sandbox. Never mount a private project or credential home.
    cmd = ["/usr/bin/bwrap", "--unshare-user", "--unshare-pid", "--unshare-ipc", "--unshare-uts",
           "--disable-userns", "--die-with-parent", "--new-session", "--cap-drop", "ALL", "--clearenv"]
    for path in ("/usr", "/lib", "/lib64", "/etc/resolv.conf", "/etc/hosts", "/etc/nsswitch.conf", "/etc/ssl/certs"):
        if Path(path).exists():
            cmd += ["--ro-bind", path, path]
    for key, value in env.items():
        if key.lower().endswith("_proxy"):
            cmd += ["--setenv", key, value]
    cmd += ["--symlink", "usr/bin", "/bin", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--dir", "/home", "--dir", "/home/lean", "--ro-bind", str(tool), "/lean",
            "--bind", str(fc), "/fc", "--chdir", "/fc", "--setenv", "HOME", "/home/lean",
            "--setenv", "PATH", "/lean/bin:/usr/bin:/bin", "--setenv", "GIT_CONFIG_NOSYSTEM", "1",
            "--setenv", "GIT_CONFIG_GLOBAL", "/dev/null", "--setenv", "GIT_TERMINAL_PROMPT", "0",
            "--setenv", "SSL_CERT_FILE", "/etc/ssl/certs/ca-certificates.crt",
            "/usr/bin/timeout", "1800", "/lean/bin/lake", "exe", "cache", "get"]
    call(cmd, env, 1830)
    args.fc, args.toolchain = fc, tool
    return configure(root, args)
