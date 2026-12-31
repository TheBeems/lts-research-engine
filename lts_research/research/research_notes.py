"""Private research artifacts. Never export prompts, raw evidence, session state or usage logs."""
from contextlib import closing
from datetime import datetime
import re

from lts_research.memory import shared
from lts_research.research import witness_contract
from lts_research.memory.archive_remote import blob_id
from lts_research.config import ConfigError, check, fields, parse
from lts_research.ledger import canonical, digest
from lts_research.project import local

ROLES = ("reducer", "lean_formalizer", "wiki_scout")
LIMIT = 240000
SENSITIVE = re.compile(
    r"(?i)gh[pousr]_|github_pat_|sk-[a-z0-9_-]{16,}|bearer\s+|-{5}BEGIN .*PRIVATE KEY|"
    r"(?:authorization|password|secret|api[_-]?key|token|lease)\s*[:=]|"
    r"[a-z]:[\\/](?!/|(?:forall|operatorname|mathbb)\b)|/(?:users|home|mnt|private|tmp)/|https?://[^/\s]+@|"
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|[\x00-\x08\x0b\x0c\x0e-\x1f]")
LABELS = ("Approach", "Finding", "Gap", "Next test", "Lemmas")
SUMMARY = ("approach", "finding", "gap", "next", "lemmas")
STAGES = ("incomplete", "unverified", "pending", "reviewed", "interrupted")
INSTRUCTION = (" End with five short lines labeled Approach:, Finding:, Gap:, Next test:, Lemmas:. "
               "Name the technique (e.g. reduction, construction, counterexample, translation or estimate). "
               "Give a surviving claim, the precise blocker, and a distinct falsifiable next check. "
               "Use exact lemma names or 'unknown'. Keep secrets, paths and identifying data out.")


def safe(text):
    check(isinstance(text, str) and text.strip() and not SENSITIVE.search(text),
          "Unsupported or sensitive private research text.")
    return text


def lines(text):
    return " ".join(text.split())[:300]


def synopsis(text, method):
    """Extract only reported observations. Unlabeled work remains available in the full report."""
    parts = [s.strip() for s in text.splitlines() if s.strip()]
    result = dict(approach=method, finding=lines(text), gap="Unspecified", next="Unspecified", lemmas="unknown")
    for part in parts:
        label, _, value = part.replace("**", "").partition(":")
        for name, key in zip(LABELS, SUMMARY):
            if label.strip().casefold() == name.casefold() and value.strip():
                result[key] = lines(value)
    return result


def validate_counterexample(value, target, stage):
    fields(value, ("steps", "confirmation", "evidence"))
    steps = value["steps"]
    check(stage == "reviewed" and value["confirmation"] in ("independent", "lts")
          and isinstance(steps, list) and len(steps) <= 64
          and (any(isinstance(s,str) and shared.within(s,target) for s in steps) or (not steps and not shared.identity(target)[1]))
          and all(isinstance(s, str) and len(s) <= 200 and re.fullmatch(
              r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.R[1-9]\d*\.H[1-9]\d*", s)
              and shared.problem(s) == shared.problem(target) for s in steps)
          and len(set(steps)) == len(steps), "Expected distinct reviewed hypotheses of the same problem.")
    check(len(safe(value["evidence"])) <= 300 and value["evidence"].isprintable(), "Invalid confirmation reference.")


def build(row, work, summary, stage, topic, *, counterexample=None, witness=None):
    """Bind a supplement to the immutable bytes of exactly one archived checkpoint."""
    note = dict(version=1, record=blob_id(canonical(row)+b"\n"), target=row["target"],
                stage=stage, topic=topic, summary=summary, work=work)
    if counterexample is not None:
        note["counterexample"] = counterexample
    if witness is not None:
        note["witnessContract"] = witness  # Validated with the complete note below.
    validate(note, row["target"], note["record"])
    return note


def validate(note, target, sha):
    fields(note, ("version", "record", "target", "stage", "topic", "summary", "work"), ("counterexample", "witnessContract"))
    check(note["version"] == 1 and note["record"] == sha and note["target"] == target
          and note["stage"] in STAGES and len(canonical(note)) < LIMIT, "Invalid research attachment.")
    check(len(safe(note["topic"])) <= 350, "Oversized topic.")
    fields(note["summary"], SUMMARY)
    for value in note["summary"].values():
        check(len(safe(value)) <= 300 and value.isprintable(), "Invalid summary.")
    fields(note["work"], (), (*ROLES, "search_engineer", "strategist", "ci_reader",
                              "lead", "candidate", "assessment", "review"))
    if "counterexample" in note:
        validate_counterexample(note["counterexample"], target, note["stage"])
        check("review" in note["work"], "Include the independent counterexample check.")
    if "witnessContract" in note:
        witness_contract.validate(note["witnessContract"])
    check(note["work"], "Empty research attachment.")
    for value in note["work"].values():
        safe(value)
    return note


def save_specialist(root, sid, role, answer):
    """Persist a returned answer before the lead can time out. No prompts or transport data."""
    if role not in ROLES or not re.fullmatch("[a-f0-9]{32}", sid):
        return
    try:
        if not (shared.config(root) or {}).get("researchNotes"):
            return
        raw = safe(answer).encode()
        if len(raw) < LIMIT:
            with local(root, f"reports/{sid}-{role}-{digest(raw)}.txt").open("xb") as stream:
                stream.write(raw)
    except shared.SAFE:
        return


def collect(root, sid, row, stage, *, summary=None, topic=None, tasks=()):
    """Only exact local controller outputs for this session, never arbitrary filenames."""
    check(re.fullmatch("[a-f0-9]{32}", sid) and digest(sid.encode())[:24] == row["id"],
          "Wrong research session.")
    stem = "reports/"+sid

    def read(suffix):
        path = local(root, stem+suffix)
        if not path.exists():
            return None
        check(path.is_file() and path.stat().st_size <= 2**20, "Invalid research file.")
        return path.read_bytes()

    work = {}
    witness = None
    target = row["target"]
    method = row.get("method") or "Private exploration"
    raw = read("-exploration.json")
    if raw:
        exp = parse(raw)
        witness = exp.get("witnessContract")
        key = exp["selection"]["key"]
        check(target == key or (target.startswith(("catalogue/", "extra/"))
                                and ".".join(target.split("/")[1:]) == key), "Wrong exploration target.")
        work["lead"] = exp["finding"]
        fields(exp["specialists"], (), ROLES)
        work.update(exp["specialists"])
        method = exp["selection"].get("skill") or method
        listing = exp.get("evidence", {}).get("listing", {})
        topic = topic or listing.get("title") or key
    raw = read(".json")
    if raw:
        final = parse(raw)
        witness = final.get("witnessContract", witness)
        check(final["target"] == target and final["session"] == sid, "Wrong final report.")
        suffix = ".lean" if final["candidate"]["file"] == stem+".lean" else ".md"
        candidate = read(suffix)
        check(final["candidate"]["file"] == stem+suffix and candidate
              and digest(candidate) == final["candidate"]["sha256"], "Changed research candidate.")
        work.update(candidate=candidate.decode(), assessment=final["summary"])
        review = final.get("review") or {}
        if review.get("reason"):
            work["review"] = review["reason"]
        if not stage:
            sha = final["candidate"]["sha256"]
            approved = (review.get("status") == "response-recorded"
                        and review.get("candidateDigest") == sha and review.get("response") == "APPROVE "+sha)
            stage = "reviewed" if approved else "pending"
    for task in tasks:
        role, sha = task.get("role"), task.get("resultDigest")
        if role not in ROLES or task.get("status") != "ok" or not sha or not re.fullmatch("[0-9a-f]{64}", sha):
            continue
        answer = read(f"-{role}-{sha}.txt")
        if answer:
            check(digest(answer) == sha, "Specialist answer changed.")
            work.setdefault(role, answer.decode())
    if not work:
        return None
    text = work.get("assessment") or work.get("lead") or work.get("candidate")
    if not text:
        stage = "interrupted"
        text = ("Finding: Specialist work only, not independently checked.\n"
                "Gap: No final synthesis.\nNext test: Recheck the specialist arguments against the exact target.")
    if text.startswith("Closeout window.") and work.get("lead"):
        text = work["lead"]
    return build(row, work, summary or synopsis(text, method), stage or "unverified", topic or target,
                 witness=witness)


def files(row, note):
    path = "rounds/"+row["id"]+"/"
    validate(note, row["target"], blob_id(canonical(row)+b"\n"))
    # Keep untrusted Markdown, HTML and formulas literal, including code fences.
    chunks = ["# Private research notes", "Unverified. Recheck sources and assumptions before reuse."]
    if "counterexample" in note:
        case = note["counterexample"]
        chunks.extend(["## Counterexample", "    "+", ".join(case["steps"]),
                       "    "+case["confirmation"]+" | "+case["evidence"]])
    if "witnessContract" in note:
        chunks.extend(["## Witness contract (declared, not verified)",
                       "    " + canonical(note["witnessContract"]).decode("utf-8")])
    for key, value in [("target", note["target"]), ("stage", note["stage"]), *note["summary"].items(),
                       *note["work"].items()]:
        chunks.extend(["## "+key.capitalize(), "\n".join("    "+s for s in value.splitlines())])
    return {path+"research.json": canonical(note)+b"\n", path+"results.md": ("\n\n".join(chunks)+"\n").encode()}


def sync(db, source, tree, projected=None):
    db.execute("CREATE TABLE IF NOT EXISTS research(path TEXT PRIMARY KEY, sha TEXT, data BLOB)")
    known = dict(db.execute("SELECT path,sha FROM research"))
    active = set()
    for path, record, data in db.execute("SELECT path,sha,data FROM records WHERE branch=?", (shared.HISTORY,)):
        sha = tree.get(path.removesuffix("record.json")+"research.json")
        if not sha:
            continue
        active.add(path)
        if known.get(path) == sha:
            raw = db.execute("SELECT data FROM research WHERE path=?", (path,)).fetchone()[0]
        elif projected and path in projected:
            raw = projected[path]
            check(len(raw) <= 524288, "Unsupported archive object.")
        else:
            raw = source.blob(sha)
        check(blob_id(raw) == sha, "Invalid research blob.")
        validate(parse(raw), parse(data)["target"], record)
        if known.get(path) != sha:
            db.execute("INSERT OR REPLACE INTO research VALUES(?,?,?)", (path, sha, raw))
    db.executemany("DELETE FROM research WHERE path=?", [(p,) for p in known.keys()-active])


def completed(raw):
    try:
        stamp = datetime.fromisoformat(parse(raw)["ended"])
        if stamp.tzinfo is not None:
            return stamp.timestamp()
    except (ValueError, KeyError, TypeError, OSError, OverflowError):
        pass
    return float("-inf")


def entries(root, cfg, *, native_only=False, search=None):
    """Read bound attachments; optionally exclude unmetered Dot projections."""
    with closing(shared.cache(root, cfg)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='research'").fetchone():
            return
        # Git tree traversal and cache insertion are unrelated to round chronology.
        db.create_function("completed", 1, completed)
        where, params = "", ()
        if search and db.execute("SELECT 1 FROM sqlite_master WHERE name='recall_keys'").fetchone():
            terms = sorted(search)[:128]
            where = "WHERE path IN (SELECT path FROM recall_keys WHERE term IN (" + ",".join(
                "?" for _ in terms) + ")) "
            params = tuple(terms)
        for path, sha, raw, record, original in db.execute(
                "SELECT path,n.sha,n.data,r.sha,r.data FROM research n JOIN records r USING(path) "
                + where + "ORDER BY completed(r.data) DESC, path DESC", params):
            check(blob_id(raw) == sha and blob_id(original) == record, "Corrupt research cache.")
            item = parse(original)
            if native_only and item.get("origin") in ("dot-checkpoint-v1", "dot-observer-v1"):
                continue
            yield path, validate(parse(raw), item["target"], record)


def identity(key):
    root, leaf = shared.identity(key)
    return ".".join((root,*leaf))


COMMON = set("what which when with from have this then there that suppose given prove problem show "
             "proof solution theorem lemma natural integer number real known result equal main example "
             "some every where such holds only positive negative prime type math statement true false".split())


def keywords(value):
    words = re.findall("[a-z]{4,}", re.sub("([a-z])([A-Z])", r"\1 \2", value).lower())
    return {word.removesuffix("s") for word in words} - COMMON


def terms(target, description):
    root = shared.problem(target)
    # Historical descriptive dotted names can supply a related text hint, but
    # never conflate distinct arXiv or other exact catalogue families.
    legacy = {"."+root.split(".")[0]} if not root.startswith(("arxiv-","oeis-")) else set()
    return {"="+target, "/"+root, *legacy,
            *sorted(keywords(target+" "+description))[:100]}


def index_keys(db, notes):
    db.execute("CREATE TABLE IF NOT EXISTS recall_keys(term TEXT,path TEXT,PRIMARY KEY(term,path))")
    previous = set(db.execute("SELECT term,path FROM recall_keys"))
    wanted = set()
    for path, note in notes.items():
        target = identity(note["target"])
        keys = terms(target, note["topic"])
        keys.update("="+identity(s) for s in note.get("counterexample", {}).get("steps", []))
        wanted.update((t, path) for t in keys)
    db.executemany("INSERT INTO recall_keys VALUES(?,?)", wanted-previous)
    db.executemany("DELETE FROM recall_keys WHERE term=? AND path=?", previous-wanted)


def recall(root, permissions, key, description="", *, full=False):
    """One exact and one related lead at most. No network calls or inherited instructions."""
    if permissions.get("storage") not in ("vault", "vault-read"):
        return []
    try:
        cfg = shared.config(root)
        if not cfg:
            return []
        target = identity(key)
        wanted = keywords(target+" "+description)
        matches = {}
        for path, note in entries(root, cfg, search=terms(target, description)):
            other = identity(note["target"])
            case = note.get("counterexample")
            affected = bool(case and (target == other or target in {identity(s) for s in case["steps"]}))
            exact = other == target or affected
            overlap = len(wanted & keywords(other+" "+note["topic"]))
            ours, theirs = shared.problem(target), shared.problem(other)
            variant = (ours == theirs or "." in ours and not ours.startswith(("arxiv-","oeis-"))
                       and ours.split(".")[0] == theirs.split(".")[0])
            if not (exact or variant or overlap >= 2):
                continue
            kind = "exact" if exact else "related"
            weight = (affected, exact, variant, overlap)
            if kind not in matches or weight > matches[kind][0]:
                item = dict(match=kind, target=note["target"], stage=note["stage"],
                            path=path.replace("record.json", "results.md"), **note["summary"])
                if "witnessContract" in note:
                    item["witnessContractAvailable"] = True
                if full:
                    item["work"] = note["work"]
                    if "witnessContract" in note:
                        item["witnessContract"] = note["witnessContract"]
                if case:
                    item["counterexample"] = case
                matches[kind] = weight, item
        return [matches[k][1] for k in ("exact", "related") if k in matches]
    except shared.SAFE:
        return []


def technique(note):
    text = note["summary"]["approach"].lower()
    for key in ("counterexample", "reduction", "construction", "translation", "estimate", "type check"):
        if re.search(r"\b"+key+r"\b", text):
            return key
    return text


def methods(root, permissions):
    """Independent review is a milestone, never evidence of acceptance or a causal effect."""
    from lts_research.evaluation.observer import family
    if permissions.get("storage") not in ("vault", "vault-read"):
        return []
    buckets = {}
    try:
        cfg = shared.config(root)
        if not cfg:
            return []
        for _, note in entries(root, cfg, native_only=True):
            key = family(note["target"]), technique(note)
            group = buckets.setdefault(key, {})
            group.setdefault(shared.problem(note["target"]), note["stage"])
    except shared.SAFE:
        return []
    return [dict(family=f, approach=a, problems=len(group), reviewed=list(group.values()).count("reviewed"),
                 stages={s: list(group.values()).count(s) for s in STAGES if s in group.values()})
            for (f, a), group in buckets.items() if len(group) >= 3]
