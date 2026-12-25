"""Explicit, preselected desk-only marker. No external I/O or publication grant."""
import re

from .config import check

# Canonical registered leaf paths only, not aliases, root IDs, statements or
# discovery. Every reduction/hypothesis pair must be identified explicitly.
TARGET = re.compile(r"(?:extra|catalogue)/[A-Za-z0-9_][A-Za-z0-9_.-]*(?:/R[1-9][0-9]*/H[1-4])+")


def target(value):
    check(isinstance(value, str) and len(value) <= 300 and ".." not in value
          and TARGET.fullmatch(value) and value.count("/") <= 25,
          "Desk-only requires one exact registered nonroot mathematics target.")
    return value


def selection(enabled, value, *, subject="math", origin="original", discovery=False):
    check(type(enabled) is bool, "Invalid desk-only selection.")
    if enabled:
        check(subject == "math" and origin == "original" and not discovery,
              "Desk-only does not support discovery, Wiki reuse or other subjects.")
        return target(value)
    return None


def packet_marker(packet, assigned):
    """The exact preselection is part of the screened packet, not a default."""
    if "deskOnly" not in packet:
        return None
    marker = target(packet["deskOnly"])
    check(assigned == marker and isinstance(packet.get("inventories"), dict)
          and isinstance(packet.get("desk"), dict) and set(packet["inventories"]) == {marker}
          and set(packet["desk"]) == {marker}
          and (not marker.startswith("catalogue/") or packet.get("researchOnly") is True),
          "Desk-only packet requires the same exact assignment and catalogue research-only boundary.")
    rev = packet.get("main")
    check(isinstance(rev, str) and re.fullmatch("[0-9a-f]{40}", rev),
          "Missing exact desk-only board revision.")
    desk = packet["desk"][marker]
    exact_board(desk, rev, clear=True)
    root = marker.split("/")[1]
    node = ".".join(marker.split("/")[1:])
    expected = ancestor_nodes(root, node)
    root_board = desk.get("rootBoard")
    exact_board(root_board, rev, clear=True)
    check(isinstance(desk.get("rootNotes"), list) and desk["rootNotes"] == root_board["notes"],
          "Missing exact root notes in desk-only evidence.")
    boards = desk.get("ancestorBoards")
    check(isinstance(boards, dict) and set(boards) == set(expected[1:]),
          "Incomplete exact desk-only ancestor boards.")
    for board in boards.values():
        exact_board(board, rev, clear=True)
    return marker


def public_marker(public, assigned=None):
    if "deskOnly" not in public:
        check(not public.get("wikiOmitted"), "Missing explicit desk-only evidence marker.")
        return None
    marker = target(public["deskOnly"])
    check((assigned is None or marker == assigned) and public.get("wikiOmitted") is True
          and public.get("wiki") is None and not public.get("wikiUnavailable")
          and not public.get("wikiGuideOffline") and isinstance(public.get("guides"), dict)
          and set(public["guides"]) == {"protocol"}
          and public.get("lemmaCoverage") == "not-requested"
          and public.get("lemmaSearchHasMore") is None and public.get("lemmas") == []
          and public.get("previousAttempts") == {},
          "Inconsistent deliberate Wiki omission.")
    return marker


def exact_board(board, revision, *, clear=False):
    check(isinstance(board, dict) and board.get("revision") == revision and board.get("complete") is True
          and isinstance(board.get("matches"), list) and isinstance(board.get("notes"), list)
          and (not clear or board["matches"] == []),
          "Incomplete or conflicting exact desk-only board.")


def ancestor_nodes(root, node):
    parts = node[len(root)+1:].split(".")
    check(node.startswith(root+".") and len(parts) % 2 == 0, "Malformed exact desk lineage.")
    return [root] + [root+"."+".".join(parts[:i]) for i in range(2, len(parts), 2)]
