"""Opt-in shared index version two. Never rewrite round artifacts."""
import re
from lts_research.config import check
from lts_research.ledger import digest

VERSION = "<!-- lts-round-index-v2 -->"
TABLE = "|---|---|---|---|---|---|---:|"
HEADER = "| Round | UTC date | Target | Results | Code | Data | Tokens |\n"+TABLE
ROW = re.compile(r"^\| \[[^]]+\]\(rounds/([\w-]+)/\) \|")
LEGACY_SECTION = "<!-- lts-rounds -->"


def protect_directory(index):
    """An older writer replaces the text between its two markers."""
    parts = index.split(LEGACY_SECTION)
    check(len(parts) in (1, 3), "Malformed round section.")
    if len(parts) == 3 and VERSION in parts[1]:
        intro, directory = parts[1].split(VERSION, 1)
        return (parts[0] + LEGACY_SECTION + intro + LEGACY_SECTION + "\n\n"
                + VERSION + directory + parts[2])
    return index


def page(key):
    return "round-index-"+digest(key.encode())[:2]+".md"


def append(index, key, line, read):
    path = page(key) if VERSION in index else "README.md"
    doc = read(path) if path != "README.md" else index
    if doc is None:
        doc = VERSION+"\n"+HEADER+"\n"
    check(doc.count(TABLE) == 1 and (path == "README.md" or doc.startswith(VERSION)),
          "Unrecognized round table.")
    found = [s for s in doc.splitlines() if f"](rounds/{key}/)" in s]
    check(not found or found == [line], "Conflicting round.")
    if not found:
        doc = doc.replace(TABLE, TABLE+"\n"+line)
    check(len(doc.encode()) <= (524288 if path == "README.md" else 262144), "Round page full.")
    return path, doc


def complete(index, source, tree):
    """Recover unlisted attempts without changing the original records."""
    from lts_research.memory import shared
    from lts_research.config import parse
    existing = VERSION in index
    pages = {"README.md": protect_directory(index)} if existing else migrate(index)
    if existing:
        check(index.count(VERSION) == 1, "Ambiguous round directory.")
        for i in range(256):
            name = f"round-index-{i:02x}.md"
            check(index.count(f"]({name})") == int(name in tree), "Incomplete round directory.")
            if name in tree:
                doc = source.blob(tree[name]).decode()
                check(doc.startswith(VERSION) and doc.count(TABLE) == 1, "Unrecognized round page.")
                pages[name] = doc
    known = set()
    for name, doc in pages.items():
        if name == "README.md":
            continue
        for line in doc.splitlines():
            if hit := ROW.match(line):
                key = hit[1]
                check(page(key) == name and key not in known, "Duplicate or misplaced round.")
                check(not existing or f"rounds/{key}/record.json" in tree, "Missing indexed round.")
                known.add(key)
    missing = []
    for name in sorted(tree):
        hit = shared.RECORD.fullmatch(name)
        if not hit or hit[1] in known:
            continue
        key = hit[1]
        raw = source.blob(tree[name])
        data = parse(raw)
        row = shared.extract(name, raw)
        check(re.fullmatch(r"[\w., /+-]+", row["target"]), "Inspect unlisted target.")
        for field in ("started", "ended"):
            if data.get(field):
                check(re.fullmatch(r"\d{4}-\d{2}-\d{2}", data[field][:10]), "Inspect round date.")
                row[field] = data[field][:10]
        line = shared.index_line(dict(row, id=key))
        if f"rounds/{key}/report.md" not in tree:
            line = line.replace(f"[Report](rounds/{key}/report.md)", "—")
        missing.append((key, line))
    patch = update(pages["README.md"], missing, pages.get)
    if existing:
        if pages["README.md"] != index:
            patch.setdefault("README.md", pages["README.md"])
        return patch
    return pages | patch


def prepare(source, expected, apply):
    from lts_research.memory.archive_remote import HISTORY, blob_id, oid
    from lts_research.memory.vault_publish import publish
    head = source.head(HISTORY)
    check(head == oid(expected), "Round index changed. Repeat inventory.")
    tree = source.tree(head)
    original = source.blob(tree["README.md"], limit=4*1024*1024).decode()
    patch = {p: s.encode() for p, s in complete(original, source, tree).items()}
    if not patch:
        return dict(version=2, unchanged=True, head=head)
    if VERSION not in original:
        check(not (set(patch)-{"README.md"}) & tree.keys(), "Round page already exists.")
    if not apply:
        return dict(head=head, pages=len(patch.keys()-{"README.md"}), bytes=sum(map(len, patch.values())))
    result = publish(source, HISTORY, head, patch, "docs(vault): migrate round register")
    after = source.tree(result["merge"])
    check(all(after.get(p) == blob_id(data) for p, data in patch.items()), "Reconcile migration.")
    return result


def migrate(index):
    check(VERSION not in index and index.count(TABLE) == 1, "Expected v1.")
    lines = index.splitlines()
    start = lines.index(TABLE)
    check(start and lines[start-1].startswith("|"), "Missing header.")
    out = {}
    ids = set()
    prefix = lines[:start-1]
    tail = [s for s in prefix if ROW.match(s)] + lines[start+1:]
    rest = []
    for line in tail:
        hit = ROW.match(line)
        if not hit:
            check(not (line.startswith("|") and "](rounds/" in line), "Unknown round row.")
            rest.append(line)
            continue
        key = hit[1]
        check(key not in ids, "Duplicate round.")
        ids.add(key)
        path, doc = append(VERSION, key, line, out.get)
        out[path] = doc
    check(ids, "No indexed rounds.")
    # Link a directory listing via a stable map of populated shards.
    out["README.md"] = protect_directory("\n".join([s for s in prefix if not ROW.match(s)]+[VERSION, ""]+
        [f"- [{p}]({p})" for p in sorted(out)]+rest)+"\n")
    check(len(out["README.md"].encode()) <= 262144, "Manual index too large.")
    return out


def update(index, entries, read):
    """Used by both coordinators. Return the entire atomic patch."""
    patch = {}
    # Only complete() relocates the directory. Ordinary inserts must also
    # reproduce historical proposals byte for byte during merge recovery.
    for key, line in entries:
        check(ROW.match(line) and ROW.match(line)[1] == key and "\n" not in line, "Invalid row.")
        def existing(path):
            if path in patch:
                return patch[path]
            doc = read(path)
            check((doc is not None) == (f"]({path})" in index), "Incomplete round directory.")
            return doc
        path, doc = append(index, key, line, existing)
        patch[path] = doc
        if path == "README.md":
            index = doc
        elif f"]({path})" not in index:
            index = index.rstrip()+f"\n- [{path}]({path})\n"
            check(len(index.encode()) <= 262144, "Directory full.")
            patch["README.md"] = index
    return patch
