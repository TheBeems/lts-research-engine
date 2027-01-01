"""Policy checks shared by settings changes and native MCP registration."""
from pathlib import Path
import os
import tomllib

from lts_research.lts import mcp_catalog as catalog


MARKER = "# LTS Research Engine managed MCP"
REQUIRED = {
    "hawktalk": ("problem.search",),
    "wiki-mcp": ("problem.brief", "problem.failures", "lemma.search", "lemma.read", "atlas.target"),
}


def official(root, access):
    """Inspect the user registration only for an opted-in online project."""
    from .document import load
    status = dict(server=catalog.OFFICIAL, registration="unchecked", reads=False,
                  visible=None, reachable=None, actions=False)
    if not access["network"]:
        return dict(status, reason="offline")
    try:
        if not load(root)["officialMcp"]:
            return dict(status, reason="disabled")
        home = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")
        if not home.is_absolute():
            return dict(status, reason="unknown-home")
        with (home/"config.toml").open("rb") as stream:
            servers = tomllib.load(stream).get("mcp_servers", {})
        entry = servers.get(catalog.OFFICIAL)
        if entry is None:
            return dict(status, registration="missing")
        if (entry.get("url") != catalog.URL or "command" in entry or
                sum(s.get("url") == catalog.URL for s in servers.values()) != 1):
            return dict(status, registration="conflict")
        if entry.get("enabled", True) is not True:
            return dict(status, registration="disabled")
        reads = catalog.tools(catalog.OFFICIAL)
        allowed = entry.get("enabled_tools", sorted(reads))
        blocked = entry.get("disabled_tools", [])
        if not all(isinstance(v, list) and all(isinstance(t, str) for t in v) for v in (allowed, blocked)):
            return dict(status, registration="invalid")
        eligible = sorted(reads.intersection(allowed).difference(blocked))
        return dict(status, registration="configured", reads=bool(eligible),
                    excluded=sorted(reads.difference(eligible)))
    except (OSError, ValueError, AttributeError, TypeError):
        return dict(status, registration="unavailable")


def compatible(access):
    roles = access["roles"].values()
    for provider, operations in REQUIRED.items():
        if access["providers"].get(provider) != "eligible":
            return False
        for op in operations:
            routes = (role["operations"].get(op, {}) for role in roles)
            if not any(provider in [route.get("primary"), *route.get("fallbacks", [])] for route in routes):
                return False
    return True
