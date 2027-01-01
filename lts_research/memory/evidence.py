"""Bounded, data-only indexing of attributed private evidence."""
from collections import defaultdict
from pathlib import PurePosixPath
import re

from lts_research.config import check, parse
from . import problems
from .archive_remote import ArchiveUnavailable, OversizedBlob, blob_id
from .dot_vault import sensitive_json, sensitive_text

LIMIT = 2 * 1024 * 1024
DECL = re.compile(r"^\s*(?:@\[[^]]+\]\s*)?(?:(?:private|protected|noncomputable|unsafe)\s+)*"
                  r"(?:theorem|lemma|def|abbrev|structure|inductive)\s+([\w'.]+)")
FIELDS = {"claim", "finding", "outcome", "method", "approach", "gap", "failure", "blocker",
          "assumptions", "scope", "next", "result", "conclusion", "summary", "bound", "lemma"}


def passages(raw, ext):
    text = raw.decode("utf-8-sig")
    if sensitive_text(text):
        return
    if ext == ".json":
        data = parse(raw)
        if sensitive_json(data):
            return
        if isinstance(data, dict):
            for field, value in data.items():
                if field.casefold() in FIELDS and isinstance(value, str) and len(value) <= 4000:
                    number = text[:text.find('"'+field+'"')].count("\n")+1
                    yield number, field, value
        return
    scope, section, paragraph = [], "", []
    for n, line in enumerate([*text.splitlines(), ""], 1):
        if ext == ".lean":
            cmd = re.match(r"^\s*(namespace|section|end)\b\s*([\w'.]*)", line)
            if cmd and cmd[1] == "end":
                if scope:
                    scope.pop()
            elif cmd:
                scope.append(cmd[2] if cmd[1] == "namespace" else "")
            decl = DECL.match(line)
            if decl:
                yield n, ".".join(filter(None, [*scope, decl[1]])), line.strip()[:500]
        elif line.startswith("#") or not line.strip():
            if paragraph:
                yield n-len(paragraph), section, " ".join(paragraph)[:4000]
                paragraph = []
            if line.startswith("#"):
                section = line.lstrip("# ").strip()[:400]
                yield n, section, section
        else:
            paragraph.append(line.strip())


def sync(db, source, tree):
    from .dossier import normal
    db.execute("CREATE TABLE IF NOT EXISTS assets(path TEXT PRIMARY KEY, sha TEXT, ext TEXT, "
               "family TEXT, state TEXT)")
    db.execute("CREATE INDEX IF NOT EXISTS by_blob ON assets(sha,ext)")
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(body, sha UNINDEXED, "
               "ext UNINDEXED, line UNINDEXED, label UNINDEXED, excerpt UNINDEXED)")
    families = {str(PurePosixPath(p).parent): parse(raw)["id"] for p, raw in db.execute(
        "SELECT path,data FROM objects WHERE path LIKE '%/problem.json'")}
    known = {(h, e): s for h,e,s in db.execute("SELECT sha,ext,state FROM assets")}
    db.execute("DELETE FROM assets")
    pending = defaultdict(list)
    for path, sha in sorted(tree.items()):
        base = problems.base(path)
        if base in families and (path.startswith(base+"/artifacts/") or path.startswith(base+"/submissions/work/")):
            pending[sha, PurePosixPath(path).suffix.lower()].append((path, families[base]))
    removed = known.keys() - pending.keys()
    if removed:
        db.executemany("DELETE FROM passages WHERE sha=? AND ext=?", sorted(removed))
    offline = getattr(source, "offline", False)
    allowance = len(pending) if offline else 24
    for (sha, ext), locations in pending.items():
        state = known.get((sha, ext), "pending")
        if ext not in (".md", ".lean", ".json", ".txt"):
            state = "excluded-format"
        elif state in ("pending", "unavailable") and allowance and (offline or known):
            allowance -= 1
            try:
                raw = source.blob(sha, limit=LIMIT)
                check(len(raw) <= LIMIT and blob_id(raw) == sha, "Wrong evidence blob.")
                entries = list(passages(raw, ext))
            except OversizedBlob:
                state = "oversize"
            except (OSError, KeyError, ArchiveUnavailable):
                state = "unavailable"
            except (ValueError, RecursionError):
                state = "excluded-invalid"
            else:
                db.executemany("INSERT INTO passages VALUES(?,?,?,?,?,?)",
                               [(normal(name+" "+text), sha, ext, n, name, text) for n,name,text in entries])
                state = "indexed" if entries else "filtered-or-no-fields"
        db.executemany("INSERT INTO assets VALUES(?,?,?,?,?)",
                       [(p,sha,ext,f,state) for p,f in locations])


def coverage(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='assets'").fetchone():
        return {"state": "unavailable"}
    counts = defaultdict(dict)
    for ext, state, n in db.execute("SELECT ext,state,count(*) FROM assets GROUP BY ext,state"):
        counts[ext][state] = n
    return dict(state="partial" if any(set(c)-{"indexed"} for c in counts.values()) else "indexed",
                formats=dict(counts))


def search(db, phrase):
    seen = set()
    for sha,ext,n,name,text in db.execute(
            "SELECT sha,ext,line,label,excerpt FROM passages WHERE passages MATCH ? ORDER BY rank,rowid",
            (phrase,)):
        key = sha, ext
        if key in seen:
            continue
        seen.add(key)
        locations = defaultdict(list)
        for path, family in db.execute("SELECT path,family FROM assets WHERE sha=? AND ext=? ORDER BY path", key):
            locations[family].append(path)
        for family, paths in locations.items():
            yield dict(kind="passage", target=family, match="evidence", source=paths[0],
                       locations=paths, line=n, label=name, excerpt=text, blob=sha)
