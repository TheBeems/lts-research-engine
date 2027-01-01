"""Complete, content-addressed public Git tree evidence, never a source verdict."""
from hashlib import sha1
from pathlib import Path
import os
import re
import stat
import tempfile

from lts_research.config import check
from lts_research.project import local
from lts_research.lts.remote_delivery_evidence import oid

MAX_TREE_BYTES = 64 * 1024 * 1024
DIRECTORY = "workspace/registry-trees-v1"
MAX_RETAINED_TREES = 12
MODES = {"100644": "blob", "100755": "blob", "120000": "blob",
         "040000": "tree", "160000": "commit"}
REGULAR = ("100644", "100755")


def canonical_tree(entries, expected):
    """Validate every entry, then independently reproduce the Git tree object."""
    expected = oid(expected)
    check(isinstance(entries, dict), "Invalid pinned registry tree.")
    items = []
    size = 0
    for name, value in entries.items():
        check(isinstance(value, (tuple, list)) and len(value) == 3,
              "Invalid pinned registry tree entry.")
        mode, kind, sha = value
        check(isinstance(name, str) and name not in ("", ".", "..")
              and "/" not in name and "\x00" not in name
              and isinstance(mode, str) and mode in MODES and MODES[mode] == kind,
              "Invalid pinned registry tree entry.")
        sha = oid(sha)
        try:
            raw = name.encode("utf-8")
        except UnicodeError:
            check(False, "Unsupported pinned registry tree path encoding.")
        item = mode.lstrip("0").encode() + b" " + raw + b"\x00" + bytes.fromhex(sha)
        size += len(item)
        check(size <= MAX_TREE_BYTES, "Oversized complete registry tree.")
        # Git directory names compare with a trailing slash.
        items.append((raw + (b"/" if kind == "tree" else b""), item))
    body = b"".join(item for _, item in sorted(items))
    check(sha1(b"tree " + str(size).encode() + b"\x00" + body).hexdigest() == expected,
          "Pinned registry tree bytes differ.")
    return body


def decode_tree(body, expected):
    """Accept only bounded, canonical, independently hash-matching raw bytes."""
    check(isinstance(body, bytes) and len(body) <= MAX_TREE_BYTES,
          "Oversized or invalid cached registry tree.")
    modes = {m.lstrip("0").encode(): (m, t) for m, t in MODES.items()}
    entries, pos = {}, 0
    while pos < len(body):
        sep = body.find(b"\x00", pos)
        space = body.find(b" ", pos, sep if sep != -1 else len(body))
        check(pos < space < sep and sep + 21 <= len(body),
              "Malformed cached registry tree bytes.")
        code = body[pos:space]
        check(code in modes, "Invalid cached registry tree mode.")
        try:
            name = body[space+1:sep].decode("utf-8")
        except UnicodeError:
            check(False, "Unsupported cached registry tree path encoding.")
        check(name not in entries, "Duplicate cached registry tree entry.")
        entries[name] = (*modes[code], body[sep+1:sep+21].hex())
        pos = sep+21
    check(canonical_tree(entries, expected) == body, "Noncanonical cached registry tree.")
    return entries


def api_entries(row, expected):
    check(isinstance(row, dict) and row.get("sha") == expected
          and row.get("truncated") is False and isinstance(row.get("tree"), list),
          "Incomplete pinned registry tree.")
    entries = {}
    for entry in row["tree"]:
        check(isinstance(entry, dict) and isinstance(entry.get("path"), str)
              and entry["path"] not in entries, "Invalid or duplicate pinned registry tree entry.")
        entries[entry["path"]] = (entry.get("mode"), entry.get("type"), entry.get("sha"))
    return entries, canonical_tree(entries, expected)


class RegistryTreeCache:
    """Private per-project cache of complete *public* immutable Git objects."""
    def __init__(self, root):
        self.root = Path(root)

    def path(self, expected):
        return local(self.root, DIRECTORY + "/" + oid(expected) + ".tree")

    def load(self, expected):
        path = self.path(expected)
        try:
            info = path.stat()
            check(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_TREE_BYTES,
                  "Oversized or nonregular cached registry tree.")
            with path.open("rb") as handle:
                body = handle.read(MAX_TREE_BYTES + 1)
        except FileNotFoundError:
            # A concurrent cache eviction, not a failed GitHub read.
            return None
        return decode_tree(body, expected), body

    def store(self, expected, body):
        decode_tree(body, expected)
        path = self.path(expected)
        present = self.load(expected)
        if present is not None:
            # Never silently replace damaged evidence.
            check(present[1] == body, "Cached registry tree changed.")
            return
        folder = local(self.root, DIRECTORY)
        folder.mkdir(mode=0o700, exist_ok=True)
        check(local(self.root, DIRECTORY).is_dir(), "Invalid registry cache directory.")
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=folder, prefix=".tree-", delete=False) as handle:
                tmp = Path(handle.name)
                handle.write(body)
                handle.flush()
                os.fsync(handle.fileno())
            # Same immutable key and checked bytes; atomic concurrent writes OK.
            os.replace(tmp, self.path(expected))
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
        # This cache is expendable, not a source of authorization. Keep a
        # small set of recent complete objects; older ones can be reacquired.
        # Concurrent captures may race an eviction; each read revalidates.
        candidates = []
        for f in folder.iterdir():
            try:
                if re.fullmatch(r"[0-9a-f]{40}\.tree", f.name) and not f.is_symlink() and f.is_file():
                    candidates.append((f.stat().st_mtime, f.name, f))
            except FileNotFoundError:
                continue
        for _, _, stale in sorted(candidates, reverse=True)[MAX_RETAINED_TREES:]:
            if stale != path:
                stale.unlink(missing_ok=True)


def capped_flat_compare(row, old, new):
    """Recognize only an authenticated, structurally valid documented cap.

    The capped response is never evidence of complete paths. A caller can
    select full SHA-bound acquisition, but not on errors or malformed data.
    """
    from lts_research.lts.connector_source import compare_metadata, capped_path_metadata
    if not isinstance(row.get("files"), list) or len(row["files"]) != 300:
        return False
    ahead = compare_metadata(row, old, new, page_size=100)
    # Only a complete single commit page and ordinary valid path metadata
    # can express this benign limit. Uncertain pagination/malformed paths
    # are still errors, not invitations to try another route.
    commits = [c["sha"] for c in row["commits"]]
    check(ahead <= 100 and len(set(commits)) == len(commits)
          and commits[-1] == new, "Incomplete capped registry commit page.")
    for filename, status, _, prior in capped_path_metadata(row["files"]):
        check(not any(p in ("", ".", "..") for p in filename.split("/"))
              and "\x00" not in filename and status in ("added", "modified", "removed")
              and prior is None, "Unsupported capped registry path metadata.")
    return True


def apply_flat_compare(entries, row, old, new, directory, expected):
    """Reconstruct selected flat directory only; exact new tree hash is decisive.

    A comparison's files are a bounded proposal, not a completeness oracle.
    A missing change, mode change, rename, nested directory or false metadata
    can never produce the authenticated target tree unless the reconstruction
    is actually exact.
    """
    from lts_research.lts.connector_source import compare_metadata
    compare_metadata(row, old, new, page_size=100)
    files = row["files"]
    check(0 < len(files) < 300, "Missing or potentially truncated registry comparison.")
    result = dict(entries)
    prefix = directory + "/"
    for change in files:
        path = change["filename"]
        prior = change.get("previous_filename")
        selected = path.startswith(prefix) or path == directory
        if prior is not None:
            check(isinstance(prior, str), "Malformed registry comparison rename.")
            selected = selected or prior.startswith(prefix) or prior == directory
        if not selected:
            continue
        name = path.removeprefix(prefix)
        check(path.startswith(prefix) and name not in ("", ".", "..")
              and "/" not in name and "\x00" not in name
              and prior is None, "Unsupported nested or renamed registry change.")
        status = change.get("status")
        sha = oid(change.get("sha"))
        if status == "added":
            check(name not in result, "Registry comparison added an existing path.")
            # Compare does not supply the mode. The exact new tree hash will
            # reject a symlink, executable, omitted mode change, etc.
            result[name] = ("100644", "blob", sha)
        else:
            before = result.get(name)
            check(before is not None and before[0] in REGULAR and before[1] == "blob",
                  "Missing old regular registry path.")
            if status == "removed":
                check(sha == before[2], "Removed registry blob differs.")
                del result[name]
            else:
                check(status == "modified" and sha != before[2], "Unsupported registry change.")
                result[name] = (before[0], "blob", sha)
    return result, canonical_tree(result, expected)
