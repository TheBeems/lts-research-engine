"""One local decision for a new conversation. No host starts or remote writes."""
from . import onboarding, project, shared
from .config import check

OFFER = "Would you like your own private research Vault on GitHub, or local storage only?"


def vault(root):
    cfg = shared.config(root)
    if cfg:
        return dict(choice="connected", repository=cfg["repo"], autoPR=cfg["autoPR"])
    path = project.local(root, ".lts/local-only")
    return dict(choice="local") if path.is_file() else dict(choice="ask", question=OFFER)


def route(root, target=None):
    state = onboarding.last(root)
    check(target is None or target.strip(), "Supply an exact target or omit it.")
    if state and not state["closed"]:
        return dict(action="resume-required", target=target, sessionTarget=state.get("target"))
    onboarding.check_install(root)
    return dict(action="trial", target=target, vault=vault(root), publicAuthorized=False)


def local_only(root):
    onboarding.require_closed(root)
    onboarding.check_install(root)
    check(not shared.config(root), "Reconcile and disconnect the existing archive first.")
    project.local(root, ".lts/local-only").touch()
    return vault(root)
