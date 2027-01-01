"""One local decision for a new conversation. No host starts or remote writes."""
from pathlib import Path
from tempfile import NamedTemporaryFile

from lts_research import onboarding, project
from lts_research.memory import shared
from .config import check, parse
from .ledger import canonical

TRIAL = "vault/first-trial.json"

OFFER = "Would you like your own private research Vault on GitHub, or local storage only?"


def vault(root, settings=None):
    from .document import load
    settings = settings or load(root)
    cfg = shared.config(root, settings)
    if cfg:
        return dict(choice="connected", repository=cfg["repo"], autoPR=cfg["autoPR"],
                    autoMerge=cfg.get("autoMerge", False))
    return dict(choice="local") if settings["localOnly"] else dict(choice="ask", question=OFFER)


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


def pending(root, trial):
    state = onboarding.last(root)
    if trial and trial.get("previousSession") == (state or {}).get("id"):
        return trial["target"]
    return None


def route(root, target=None, *, in_campaign=False):
    check(target is None or target.strip(), "Supply an exact target or omit it.")
    state = onboarding.handoff(root, in_campaign=in_campaign)
    if state["nextAction"] != "check-host-state":
        active = state["openSessions"]
        return dict(action="stop-and-reconcile" if state["stop"] else "resume-required",
                    target=target, sessionTarget=active[0]["target"] if len(active) == 1 else None,
                    campaign=(state["campaign"] or {}).get("request"), handoff=state, periodic=False,
                    projectApproved=False, publicAuthorized=False, delivery="research-only")
    previous = receipt(root)
    from .preferences import approval
    from .store import Store
    with Store(project.settings(root)) as db:
        mode, periodic = approval(root, db.bind({}), previous)
    action = "research" if mode else "settings" if previous else "trial"
    return dict(action=action, handoff=state, periodic=periodic, target=target or pending(root, previous),
                vault=vault(root), delivery=mode or "research-only", projectApproved=mode == "autonomous",
                publicAuthorized=False)


def local_only(root):
    onboarding.require_closed(root)
    onboarding.check_install(root)
    check(not shared.config(root), "Reconcile and disconnect the existing archive first.")
    from .document import update
    update(root, localOnly=True)
    return vault(root)
