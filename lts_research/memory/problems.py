"""Problem-first private Vault. One format for Git, offline import and both hosts."""
import re
from pathlib import PurePosixPath
from lts_research.config import check, parse
from lts_research.ledger import canonical, digest

from .archive_remote import blob_id

FORMAT = b"problem-v1\n"
KEY = re.compile(r"[a-zA-Z0-9_-]{1,128}")
DOSSIER = re.compile(r"problems/[a-z0-9_-]+/[a-z0-9_.-]+")
ROOT = re.compile(DOSSIER.pattern + r"(?:/members/[a-z0-9_.-]+)?")
HEADER_PATH = re.compile(DOSSIER.pattern + r"/dossier\.json")
DESCRIPTOR = re.compile(ROOT.pattern + r"/problem\.json")
NOTE = re.compile(ROOT.pattern + r"/research/(?:undated|\d{4}-\d\d-\d\d)-([a-zA-Z0-9_-]+)\.md")
SESSION = re.compile(r"sessions/(?:\d{4}/\d\d|undated)/([a-zA-Z0-9_-]+)\.json")
REVIEW = re.compile(ROOT.pattern + r"/reviews/[0-9a-f]{64}\.json")
EVENT = re.compile(ROOT.pattern + r"/submissions/([1-9]\d*)/events\.jsonl")
HEADER = b"```json\n"
END = b"\n```\n"


def layout(paths):
    """Use the pinned inventory, never a mutable process-wide subject registry."""
    result, parents = {}, {}
    for path in paths:
        if DESCRIPTOR.fullmatch(path):
            base = path.removesuffix("/problem.json")
            slug = base.rsplit("/", 1)[-1]
            check(slug not in result and
                  not {".", ".."}.intersection(base.split("/")), "Invalid or duplicate problem folder.")
            result[slug] = base
            parent = umbrella(base)
            if base != parent:
                key = parent.split("/")[-1]
                check(parents.setdefault(key, parent) == parent, "Ambiguous dossier alias.")
    for key, parent in parents.items():
        check(key not in result or result[key].startswith(parent+"/members/"), "Conflicting dossier alias.")
    return result


def umbrella(path):
    return "/".join(path.split("/")[:3])


def base(path):
    parts = path.split("/")
    return "/".join(parts[:5] if parts[3:4] == ["members"] else parts[:3])


def resolve(path, folders):
    """Translate old in-document links only within their original subject and technical ID."""
    old = umbrella(path)
    new = folders.get(old.split("/")[-1], old)
    if (new != old and old == base(path) and new.split("/")[:2] == old.split("/")[:2]
            and "/members/" in new):
        return new + path[len(old):]
    return path


def members(db, target):
    """Expand only for reading. Never broaden an exact identity or a proof obligation."""
    from . import shared
    root = shared.problem(target)
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='dossier_members'").fetchone():
        return (root,)
    rows = db.execute("SELECT family FROM dossier_members WHERE parent=coalesce("
                      "(SELECT parent FROM dossier_members WHERE family=?),?) "
                      "ORDER BY family=? DESC,family", (root, root, root))
    return tuple(f for f, in rows) or (root,)


def location(path):
    """Recover a single dossier location from a pinned file inside it."""
    return layout([base(path) + "/problem.json"])


def folder(target, folders=None, subject=None):
    from . import shared
    root = shared.problem(target)
    check(root and root not in (".", ".."), "Missing problem ID.")
    # Avoid collisions on case-insensitive file systems and Windows device names.
    slug = re.sub("[^a-z0-9_.-]", "-", root)[:64].rstrip(".")
    if slug != root or re.fullmatch(r"(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?", slug):
        slug = "p-" + slug[:44] + "-" + digest(root.encode())[:12]
    if folders and slug in folders:
        return folders[slug]
    if folders:
        check(not any("/members/" in p and umbrella(p).endswith("/"+slug) for p in folders.values()),
              "Choose a technical member for a dossier alias.")
    from lts_research.skills.subjects import SUBJECTS
    if subject == "math" or (not subject and root.startswith(("oeis-", "mo-", "erdos-"))):
        subject = "mathematics"
    elif subject not in SUBJECTS:
        subject = "unclassified"
    return "problems/" + subject + "/" + slug


def descriptor(target):
    from . import shared
    return canonical(dict(id=shared.problem(target), source="LTS")) + b"\n"


def asset(target, name, sha, folders=None):
    check(re.fullmatch(r"[a-f0-9]{64}", sha) and re.fullmatch(r"[a-zA-Z0-9_][\w.-]*", name)
          and not name.endswith("."), "Invalid private artifact.")
    return f"{folder(target, folders)}/artifacts/{sha}/{name}"


def contribution(path, sha, folders=None):
    base = folder(path, folders)
    return (asset(path, PurePosixPath(path).name, sha, folders),
            base+"/reviews/"+digest(path.encode())+".json")


def timeline(row, folders=None):
    return f"{folder(row['target'], folders)}/submissions/{int(row['pr'])}/events.jsonl"


def encode(row):
    from . import shared
    data = dict(row)
    if "research" in data:
        note = dict(data["research"])
        note.pop("record", None)
        if note.get("target") == data["target"]:
            note.pop("target", None)
        # The detailed note owns matching summary fields.
        for k, value in note.get("summary", {}).items():
            if k in shared.HINTS and data.get(k) == value:
                data.pop(k, None)
        data["research"] = note
    return HEADER + canonical(data) + END


def decode(raw):
    check(raw.startswith(HEADER) and raw.endswith(END), "Invalid research note.")
    from . import shared
    item = parse(raw[len(HEADER):-len(END)])
    if "research" in item:
        note = item.pop("research")
        note.setdefault("target", item["target"])
        for k, value in note.get("summary", {}).items():
            if k in shared.HINTS:
                item.setdefault(k, value)
        note["record"] = blob_id(canonical(item)+b"\n")
        item["research"] = note
    return item


def files(row, folders=None):
    item = dict(row)
    key = item["id"]
    check(KEY.fullmatch(key), "Unsafe attempt ID.")
    attempts = item.pop("attempts", [])
    date = (item.get("ended") or item.get("started") or "")[:10]
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", date):
        date = "undated"
    target = item["target"]
    if item.get("selection") or "," in target or target.casefold() in ("discovery", "mixed"):
        month = date if date == "undated" else date[:7].replace("-", "/")
        out = {f"sessions/{month}/{key}.json": canonical(item)+b"\n"}
    else:
        base = folder(target, folders, item.get("subject"))
        out = {base+"/problem.json": descriptor(target), f"{base}/research/{date}-{key}.md": encode(item)}
    for entry in item.get("selection", []):
        if entry.get("stage")=="skip" and entry.get("target") and "," not in entry["target"]:
            out[folder(entry["target"], folders, entry.get("subject"))+"/problem.json"] = descriptor(entry["target"])
    seen = {key}
    for child in attempts:
        check(not child.get("attempts") and child["id"] not in seen, "Duplicate nested attempt.")
        seen.add(child["id"])
        out.update(files(child, folders))
    return out


def changes(tree, proposed):
    check(tree.get(".vault-format") == blob_id(FORMAT), "Expected a migrated private Vault.")
    result = {}
    for path, raw in proposed.items():
        if path not in tree:
            result[path] = raw
        elif not DESCRIPTOR.fullmatch(path):
            check(tree[path] == blob_id(raw), "Conflicting immutable Vault entry.")
    return result


def status(events):
    """Keep fields from the same version only. A merge cannot grant LTS credit."""
    versions = {}
    for event in sorted(events, key=lambda e: e["at"]):
        k = (event["pr"], event["head"], event["path"], event["sha256"])
        old = versions.get(k, {})
        check(old.get("at") != event["at"] or old == event, "Conflicting evidence.")
        obs = dict(old.get("observed", {}))
        for name, value in event.get("observed", {}).items():
            if value is not None and value != "unknown":
                if name == "verdict" and value == "merged" and obs.get(name) == "accepted":
                    continue
                obs[name] = value
        versions[k] = dict(old | event, observed=obs)
    return list(versions.values())
