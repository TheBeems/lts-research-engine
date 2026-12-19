"""Policy checks shared by settings changes and native MCP registration."""
from pathlib import Path

from .config import check

MARKER = "# LTS Research Engine managed MCP"
REQUIRED = {
    "hawktalk": ("problem.search",),
    "wiki-mcp": ("problem.brief", "problem.failures", "lemma.search", "lemma.read", "atlas.target"),
}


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


def guard(directory: Path, access):
    """Run inside the settings write transaction. Plain editor stores have no host."""
    if directory.parts[-2:] != (".lts", "settings") or (access and compatible(access)):
        return
    from .project import local
    path = local(directory.parent.parent, ".codex/config.toml")
    if path.is_file():
        check(MARKER.encode() not in path.read_bytes(),
              "Disconnect the registered servers with setup codex --disconnect-mcp before changing access.")
