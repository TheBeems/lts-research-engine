"""One local decision for a new conversation. No host starts or remote writes."""
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import onboarding, project, shared
from .config import check, parse
from .ledger import canonical

TRIAL = "vault/first-trial.json"

OFFER = "Would you like your own private research Vault on GitHub, or local storage only?"


def vault(root):
    cfg = shared.config(root)
    if cfg:
        return dict(choice="connected", repository=cfg["repo"], autoPR=cfg["autoPR"])
    path = project.local(root, ".lts/local-only")
    return dict(choice="local") if path.is_file() else dict(choice="ask", question=OFFER)


def write(root, name, data):
    path = project.local(root, name)
    with NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(canonical(data))
    Path(out.name).replace(path)


def receipt(root):
    path = project.local(root, TRIAL)
    if not path.is_file():
        return None
    data = parse(path.read_bytes())
    check(data["version"] == 1 and data["status"] == "local-pass" and data["simulated"] is True
          and data["simulation"]["passed"] is True, "Repeat the local trial.")
    return data


def route(root, target=None):
    state = onboarding.last(root)
    check(target is None or target.strip(), "Supply an exact target or omit it.")
    if state and not state["closed"]:
        return dict(action="resume-required", target=target, sessionTarget=state.get("target"))
    onboarding.check_install(root)
    previous = receipt(root)
    return dict(action="settings" if previous else "trial", target=target or (previous or {}).get("target"),
                vault=vault(root), publicAuthorized=False)


def local_only(root):
    onboarding.require_closed(root)
    onboarding.check_install(root)
    check(not shared.config(root), "Reconcile and disconnect the existing archive first.")
    project.local(root, ".lts/local-only").touch()
    return vault(root)
