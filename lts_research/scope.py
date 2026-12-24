"""Refresh a pinned mathematical scope, never infer compatibility from time or distance."""
import re

from .config import ConfigError, check
from .screen import sha


class Refresh(ConfigError):
    """Discard a stale capture, without discarding the research budget."""


def root_of(path):
    node = path.split("/", 1)[1].removesuffix(".lean")
    return re.split(r"\.R[1-9][0-9]*(?=\.|$)", node)[0]


def related(path, root):
    node = path.split("/", 1)[1].removesuffix(".lean")
    return node == root or node.startswith(root+".") or root.startswith(node+".")


def dependencies(public):
    paths = set(public.get("declarationBinding", {}).get("dependencies", {}))
    for item in public.get("lemmas", []):
        row = item["declaration"]
        paths.add(row.get("decl", row)["file"])
    return paths


def validate(github, pinned, current, root, paths=(), source=""):
    if sha(pinned) == sha(current):
        return
    if not hasattr(github, "problem_changes"):
        raise Refresh("Public evidence changed during capture. Refresh the pinned revision.")
    try:
        changed = github.problem_changes(pinned, current)
    except ConfigError as exc:
        raise Refresh("Cannot verify changed upstream scope. "+str(exc)) from exc
    for path in changed:
        node = root_of(path)
        referenced = any(re.search(r"(?<![\w-])"+re.escape(alias)+r"(?![\w-])", source)
                         for alias in (node, node.replace(".", "_"), "R_"+node.replace(".", "_")))
        if related(path, root) or path in paths or referenced:
            raise Refresh("Recheck changed problem or dependency at "+current+".")
