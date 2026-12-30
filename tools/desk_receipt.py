"""Run in the dedicated Linux checkout. Never log a lease or replay next."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time

PENDING = Path(".oma/evolve-pending")
# Scope interception to the single public desk call in the official client.
CAPTURE = r"""
curl() {
    if [[ ${!#} == https://lefttosolve.com/api/desk/next\?* ]]; then
        (set -C; command curl "$@" > .oma/evolve-pending/response) || return $?
        cat .oma/evolve-pending/response
    else
        command curl "$@"
    fi
}
export -f curl
exec tools/oma.sh next --kind "$1"
"""


def receipt():
    try:
        obj = json.loads((PENDING/"response").read_bytes())
        target = obj["problem"]["id"]
        if (not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,199}", target)
                or not isinstance(obj["lease"], str) or obj["lease"] == "none"
                or not re.fullmatch(r"[A-Za-z0-9._~-]+", obj["lease"]) or obj.get("error")):
            return None
        return obj
    except (OSError, ValueError, TypeError, KeyError):
        return None


def saved(obj, account):
    lease = Path(".oma/leases")/obj["problem"]["id"]
    try:
        return (Path(".oma/me").read_text().strip() == account
                and not lease.parent.is_symlink() and not lease.is_symlink()
                and lease.is_file() and lease.read_text().strip() == obj["lease"])
    except (OSError, UnicodeError):
        return False


def clear():
    for name in ("response", "start", "account"):
        (PENDING/name).unlink(missing_ok=True)
    PENDING.rmdir()


def run(action, value, account):
    if action == "next":
        if value not in ("open", "formalize", "step") or PENDING.exists():
            raise SystemExit("Invalid route or unresolved claim. Reconcile before next.")
        if os.getenv("OMA_PREVIEW_KEY") or os.getenv("OMA_SITE") or os.getenv("OMA_BATCH") != "0":
            raise SystemExit("Use the standard public desk with OMA_BATCH=0")
        if 'R="$(curl -sS -m 30 "$SITE/api/desk/next?$Q")"' not in Path("tools/oma.sh").read_text():
            raise SystemExit("Unsupported official client. Check its next call before use.")
        PENDING.mkdir(mode=0o700)
        (PENDING/"account").write_text(account)
        (PENDING/"start").write_text(str(int(time.time())))
        result = subprocess.run(["bash", "-c", CAPTURE, "desk", value],
                                check=False)
        obj = receipt()
        if result.returncode == 0 and obj and saved(obj, account):
            clear()
            return
        try:
            obj = json.loads((PENDING/"response").read_bytes())
            if isinstance(obj, dict) and obj.get("error") and not obj.get("lease") and not obj.get("problem"):
                clear()
                raise SystemExit(result.returncode or 1)
        except (OSError, ValueError):
            pass
        raise SystemExit("Pending desk response. Inspect status. Do not retry next.")
    if not PENDING.exists() or (PENDING/"account").read_text() != account:
        raise SystemExit("No pending response for this account")
    obj = receipt()
    target = obj["problem"]["id"] if obj else None
    elapsed = int(time.time()) - int((PENDING/"start").read_text())
    if action == "status":
        print(json.dumps(dict(target=target, secondsSinceRequest=elapsed)))
    elif action == "restore":
        if not target or target != value or Path(".oma/me").read_text().strip() != account:
            raise SystemExit("Unverified response, account or ID")
        lease = Path(".oma/leases")/target
        if lease.parent.is_symlink() or lease.is_symlink() or (lease.exists() and not saved(obj, account)):
            raise SystemExit("Conflicting lease")
        if not lease.exists():
            subprocess.run(["python3", "-I", "-S", "tools/lease_files.py", "save"],
                           input=json.dumps(obj).encode(), stdout=subprocess.DEVNULL, check=True)
        if not saved(obj, account):
            raise SystemExit("Local lease not confirmed. Reconcile before next.")
        print("Local receipt only. Confirm with official beat and follow STOP.")
    elif action == "resolved" and value == (target or "unknown"):
        clear()
    else:
        raise SystemExit("Reconcile with official evidence first")


if __name__ == "__main__":
    import fcntl  # The live CLI requires the Linux checkout and its file lock.

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["next", "status", "restore", "resolved"])
    parser.add_argument("value", nargs="?")
    parser.add_argument("--account", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    if (not re.fullmatch(r"[A-Za-z0-9-]{1,39}", args.account)
            or not Path("tools/lease_files.py").is_file() or not Path("tools/oma.sh").is_file()
            or not Path(".oma").is_dir() or Path(".oma").is_symlink() or PENDING.is_symlink()):
        raise SystemExit("Wrong checkout")
    with os.fdopen(os.open(".oma/evolve.lock", os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args.action, args.value, args.account)
