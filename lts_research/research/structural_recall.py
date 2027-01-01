"""Local, rebuildable structural discovery; declared evidence, never a proof verdict.

Only existing admitted research notes or an explicitly restored Dot checkpoint
are indexed. No source discovery, network, inference or strategy-policy writes.
"""
from contextlib import closing
import re
import sqlite3

from lts_research.memory import problems, shared
from lts_research.research import research_notes, witness_contract
from lts_research.memory.archive_remote import blob_id
from lts_research.config import check, parse
from lts_research.ledger import canonical, digest
from lts_research.project import local

VERSION = 1
LIMIT = 8192
MAX_CANDIDATES = 3
MAX_READ = 12
SHA = re.compile(r"[a-f0-9]{40}")
TERMS = "witness_terms_v1"
ROWS = "witness_signatures_v1"
SAFE = shared.SAFE + (AttributeError, OverflowError)


def _words(value):
    # Same stop-word vocabulary as text recall, but only declared structural
    # fields participate: never candidate proof text, prompts or arbitrary logs.
    short = {"pin","odd","map","gcd","mod","gln","atg","wst","psl","a4","s4","q8"}
    return research_notes.keywords(value) | (set(re.findall(r"[a-z0-9]+",value.lower())) & short)


def fingerprint(contract, source, *, counterexample=None):
    """Return an immutable derivative of a validated contract and its provenance."""
    if contract is None and counterexample is None:
        return None
    result = dict(version=VERSION, source=source, contractVersion=None,
                  structure=None, invariants=[], transformations=[], scope=None,
                  horizon="unknown", obligations=[], obstructions=[])
    if contract is not None:
        w = witness_contract.validate(contract)
        result.update(contractVersion=w["version"], structure=w["witnessSpace"],
                      invariants=w["observations"], transformations=w["transformations"],
                      scope=w["scope"], horizon=w.get("horizon", "unknown"),
                      obligations=w["proofObligations"],
                      declaredHashes={k: w[k] for k in ("sourceSha256", "resultSha256") if k in w})
        for k in ("consumer", "sideInformation", "equivalence", "bridgeClaim"):
            if k in w:
                result[k] = w[k]
        atlas = w.get("obstructions", [])
        explicit = {entry["obligation"] for entry in atlas}
        by_claim = {row["claim"]: row for row in w["proofObligations"]}
        for entry in atlas:
            obligation = by_claim[entry["obligation"]]
            result["obstructions"].append(dict(entry, declaredStatus=obligation["status"],
                                              evidence=obligation["evidence"]))
        # A refuted proposition is not necessarily a failed method, and never
        # implies the surrounding problem family has been ruled out.
        for row in w["proofObligations"]:
            if row["status"] == "refuted" and row["claim"] not in explicit:
                result["obstructions"].append(dict(kind="refuted-obligation", obligation=row["claim"],
                    scope=w["scope"], assumptions=[], remaining=[], declaredStatus="refuted",
                    evidence=row["evidence"]))
    if counterexample is not None:
        result["obstructions"].append(dict(kind="reviewed-counterexample",
            obligation="Exact reported hypotheses only", scope=source["target"],
            assumptions=[], remaining=[], declaredStatus=counterexample["confirmation"],
            evidence=counterexample["evidence"], steps=counterexample["steps"]))
    # The structural content identity deliberately excludes provenance; the
    # fingerprint identity binds that content to its actual admitted source.
    result["structureSha256"] = digest(canonical({k:v for k,v in result.items() if k not in ("source","declaredHashes")}))
    return result | {"fingerprintSha256": digest(canonical(result))}


def _features(row):
    if row is None:
        return set()
    groups = {}
    def add(section, values):
        groups.setdefault(section, set()).update(*(_words(value) for value in values if isinstance(value, str)))
    if row["structure"]:
        add("structure", row["structure"].values())
    for data in row["invariants"]:
        add("invariant", (data["name"], data["definition"]))
    for data in row["transformations"]:
        add("transformation", (data["name"], data["rule"], data.get("interface")))
        add("guard", (data["guard"], data["loss"]))
    add("scope", (row["scope"], row.get("equivalence"), row.get("consumer"), row.get("bridgeClaim")))
    for obstruction in row["obstructions"]:
        add("obstruction", (obstruction["kind"], obstruction["scope"], obstruction["obligation"],
                            *obstruction["assumptions"], *obstruction["remaining"], *obstruction.get("steps", [])))
    # Bounded vocabulary per individual declaration, not a word count of a
    # proof. Stable ordering makes ranking and local migration reproducible.
    return {(term, section) for section, terms in groups.items()
            for term in sorted(terms)[:128]}


def _schema(db):
    db.execute(f"""CREATE TABLE IF NOT EXISTS {ROWS}(
        path TEXT PRIMARY KEY, note TEXT NOT NULL, record TEXT NOT NULL,
        family TEXT NOT NULL, atlas INTEGER NOT NULL, data BLOB)""")
    db.execute(f"""CREATE TABLE IF NOT EXISTS {TERMS}(
        term TEXT NOT NULL, section TEXT NOT NULL, path TEXT NOT NULL,
        PRIMARY KEY(term,section,path))""")
    db.execute(f"CREATE INDEX IF NOT EXISTS witness_term_path_v1 ON {TERMS}(path)")
    db.execute(f"CREATE INDEX IF NOT EXISTS witness_family_v1 ON {ROWS}(family,atlas)")


def _ready(db):
    return bool(db.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name IN (?,?)",
                           (ROWS, TERMS)).fetchone()[0] == 2)


def _put(db, path, note_sha, record_sha, family, fp):
    db.execute(f"DELETE FROM {TERMS} WHERE path=?", (path,))
    db.execute(f"INSERT OR REPLACE INTO {ROWS} VALUES (?,?,?,?,?,?)",
               (path, note_sha, record_sha, family, int(bool(fp and fp["obstructions"])), canonical(fp) if fp is not None else None))
    db.executemany(f"INSERT INTO {TERMS} VALUES (?,?,?)",
                   [(term, section, path) for term, section in sorted(_features(fp))])


def _target(value):
    if (isinstance(value,str) and len(value)<=2048 and
            re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./-]*",value) and
            not any(part in ("", ".", "..") for part in value.split("/"))):
        return research_notes.safe(value)
    return None


def _revision(value):
    return value if isinstance(value, str) and SHA.fullmatch(value) else None


def _native_fingerprint(db, path, nsha, raw, rsha, original):
    check(blob_id(raw) == nsha and blob_id(original) == rsha, "Corrupt structural source.")
    row = parse(original)
    target = _target(row["target"])
    if not target:
        return None
    note = research_notes.validate(parse(raw), row["target"], rsha)
    source = dict(kind="native-note", target=target, path=path,
                  recordBlob=rsha, noteBlob=nsha, revision=_revision(row.get("revision")),
                  stage=note["stage"])
    if row.get("origin") == "dot-checkpoint-v1":
        # A Dot projection is admissible only after the existing pinned-tree
        # validation. A projected note alone is not a source checkpoint.
        check(db.execute("SELECT 1 FROM objects WHERE path=?", (path,)).fetchone(),
              "Unconfirmed Dot projection.")
        p = row["checkpoint"]
        source.update(kind="dot-projection", checkpoint=problems.resolve(p["path"], problems.location(path)),
                      checkpointSha256=p["sha256"],
                      artifactSha256=p["artifactSha256"], engine=p["engine"])
    return fingerprint(note.get("witnessContract"), source, counterexample=note.get("counterexample"))


def sync_cached(db):
    """Incrementally derive local rows from already admitted archive snapshots.

    Run within the existing sync transaction, with an optional savepoint:
    index failures do not gate archive work. No remote tree/blob requests.
    """
    db.execute("SAVEPOINT structural_recall")
    try:
        _schema(db)
        db.execute(f"""DELETE FROM {ROWS} WHERE NOT EXISTS
            (SELECT 1 FROM research n JOIN records r USING(path) WHERE n.path={ROWS}.path)""")
        db.execute(f"DELETE FROM {TERMS} WHERE NOT EXISTS (SELECT 1 FROM {ROWS} w WHERE w.path={TERMS}.path)")
        # Even a no-contract note is remembered (NULL data). Unchanged blobs
        # are not decoded when a normal sync runs again.
        paths = db.execute(f"""SELECT n.path FROM research n
            JOIN records r USING(path) LEFT JOIN {ROWS} w USING(path)
            WHERE w.path IS NULL OR w.note!=n.sha OR w.record!=r.sha""").fetchall()
        for path, in paths:
            nsha, raw, rsha, original = db.execute(
                "SELECT n.sha,n.data,r.sha,r.data FROM research n JOIN records r USING(path) WHERE n.path=?",
                (path,)).fetchone()
            try:
                fp = _native_fingerprint(db, path, nsha, raw, rsha, original)
                family = shared.problem(fp["source"]["target"]) if fp else ""
                _put(db, path, nsha, rsha, family, fp)
            except SAFE:
                # Do not expose invalid material. Ordinary archive admission
                # already validates notes; this also handles stale local caches.
                _put(db, path, nsha, rsha, "", None)
    except SAFE:
        db.execute("ROLLBACK TO structural_recall")
    finally:
        db.execute("RELEASE structural_recall")


def _dot_path(root, cfg):
    return local(root, f"vault/dot-connector/structure-{cfg['id']}.sqlite")


def _dot_fingerprint(root, cfg, key, file, target=None, upstream=None):
    from lts_research.memory import dot_vault
    raw = dot_vault.inbox_packet(root, key, file)
    row, _ = dot_vault.checked_packet(raw, cfg, key)
    check((target is None or row["target"] == target) and
          (upstream is None or row["upstream"] == upstream), "Wrong checkpoint scope.")
    # Only an actual restored, still exact artifact is an admission. An inbox
    # entry or a prepared outbox packet alone must never become search history.
    restored = f"vault/dot-connector/restored/{key}/artifact/{row['file']}"
    check(digest(dot_vault.bounded(local(root, restored), dot_vault.LIMIT)) == row["sha256"],
          "Changed restored checkpoint artifact.")
    source = dict(kind="dot-checkpoint", target=row["target"],
                  path=restored, revision=row["upstream"],
                  engine=row["engine"], checkpointSha256=key,
                  artifactSha256=row["sha256"], stage="unverified")
    return fingerprint(row.get("witnessContract"), source)


def index_restored(root, key, file, *, target=None, upstream=None):
    """One exact Dot checkpoint. No directory traversal, remote or history edits."""
    from lts_research.memory import dot_vault
    cfg = dot_vault.binding(root)
    fp = _dot_fingerprint(root, cfg, key, file, target, upstream)
    if fp is None:
        return False
    path = _dot_path(root, cfg)
    # Create with private mode instead of depending on the user's umask.
    if not path.exists():
        try:
            dot_vault.new_file(path, b"")
        except FileExistsError:
            pass
    with closing(sqlite3.connect(path, timeout=1)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        _schema(db)
        existing = db.execute(f"SELECT data FROM {ROWS} WHERE path=?", (key,)).fetchone()
        if not existing or existing[0] != canonical(fp):
            _put(db, key, key, key, shared.problem(fp["source"]["target"]), fp)
    return True


def optional_restore(root, key, file, *, target, upstream):
    try:
        return index_restored(root, key, file, target=target, upstream=upstream)
    except SAFE:
        return False


def load_query(root, filename):
    from lts_research.memory import dot_vault
    check(re.fullmatch(r"experiments/[A-Za-z0-9_.-]+\.json", filename), "Select one project experiment contract.")
    return witness_contract.validate(parse(dot_vault.bounded(local(root, filename), witness_contract.LIMIT)))


def _assumptions(fp):
    entries = []
    if fp["structure"]:
        entries.append(fp["structure"]["domain"])
    entries.extend(row["guard"] for row in fp["transformations"])
    if fp.get("sideInformation"):
        entries.append(fp["sideInformation"])
    entries.extend(s for row in fp["obstructions"] for s in row["assumptions"])
    return list(dict.fromkeys(entries))


def _card(fp, matching, declared, detail=3):
    required = _assumptions(fp)
    matching_assumptions = [s for s in required if s in declared]
    missing = [s for s in required if s not in declared]
    # Names, guards and scope are kept literal. Every claim must be checked:
    # textual equality between declared assumptions is not evidence of truth.
    return dict(fingerprintVersion=fp["version"], fingerprintSha256=fp["fingerprintSha256"],
        source=fp["source"], structureSha256=fp["structureSha256"], declaredHashes=fp.get("declaredHashes", {}),
        consumerContext={k:fp[k] for k in ("consumer","sideInformation","equivalence","bridgeClaim") if k in fp},
        structure=fp["structure"], scope=fp["scope"], horizon=fp["horizon"],
        matchedFeatures=[{"term": t, "section": s} for t,s in sorted(matching)[:16]],
        invariants=fp["invariants"][:detail], transformations=fp["transformations"][:detail],
        obligations=fp["obligations"][:detail], obstructionAtlas=fp["obstructions"][:detail],
        assumptions=dict(matchingDeclared=matching_assumptions[:detail+1],
                         notDeclaredInQuery=missing[:detail+1],
                         omitted=max(0,len(matching_assumptions)-detail-1)+max(0,len(missing)-detail-1),
                         comparison="exact declarations only" if declared else "unknown",
                         allRequireIndependentCheck=True),
        remainingObligations=[{"claim": r["claim"], "declaredStatus": r["status"]}
                              for r in fp["obligations"] if r["status"] not in ("proved","refuted")][:detail],
        omitted=dict(invariants=max(0,len(fp["invariants"])-detail), transformations=max(0,len(fp["transformations"])-detail),
                     obligations=max(0,len(fp["obligations"])-detail), obstructions=max(0,len(fp["obstructions"])-detail),
                     matchedFeatures=max(0,len(matching)-16),
                     remainingObligations=max(0,sum(r["status"] not in ("proved","refuted") for r in fp["obligations"])-detail)),
        verified=False, reviewRequired=True)


def _matches(db, query_terms, family, *, atlas_only=False):
    if not _ready(db):
        return []
    # The family is a deterministic tie-breaker, not a measure of correctness.
    atlas = " AND w.atlas=1" if atlas_only else ""
    if query_terms:
        args = sorted(query_terms)
        place = ",".join("?" for _ in args)
        return list(db.execute(f"""SELECT w.path,w.data,count(DISTINCT t.term),count(*)
            FROM {TERMS} t JOIN {ROWS} w USING(path) WHERE t.term IN ({place})
            AND w.data IS NOT NULL{atlas}
            GROUP BY w.path ORDER BY count(DISTINCT t.term) DESC,count(*) DESC,
            w.family=? DESC,w.path LIMIT ?""", (*args, family, MAX_READ)))
    if atlas_only:
        return list(db.execute(f"""SELECT path,data,0,0 FROM {ROWS}
            WHERE family=? AND atlas=1 AND data IS NOT NULL ORDER BY path LIMIT ?""", (family,MAX_READ)))
    return []


def _native_candidates(root, cfg, terms, family, atlas_only):
    with closing(shared.cache(root, cfg)) as db:
        for path, stored, _, _ in _matches(db, terms, family, atlas_only=atlas_only):
            try:
                row = db.execute("SELECT n.sha,n.data,r.sha,r.data FROM research n JOIN records r USING(path) WHERE n.path=?",
                                 (path,)).fetchone()
                if row is None:
                    continue
                fp = _native_fingerprint(db, path, *row)
                if fp is not None and canonical(fp) == stored:
                    yield fp
            except SAFE:
                continue


def _dot_candidates(root, cfg, terms, family, atlas_only):
    path = _dot_path(root, cfg)
    if not path.is_file():
        return
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=1)) as db:
        for key, stored, _, _ in _matches(db, terms, family, atlas_only=atlas_only):
            try:
                fp = _dot_fingerprint(root, cfg, key, f"vault/dot-connector/inbox/{key}.json")
                if fp is not None and canonical(fp) == stored:
                    yield fp
            except SAFE:
                continue


def preview(root, access, target, query="", *, current=None, atlas_only=False):
    """Bounded private read; rank retrieval hints, never proofs or worker dispatch."""
    result = dict(version=VERSION, candidates=[], omitted=0, applied=False, verified=False,
                  reviewRequired=True, coverage="local indexed declarations only",
                  frontier=dict(exhaustive=False, remaining=[], omitted=0, note="Declared open obligations and exceptions only."),
                  status="disabled")
    if access.get("storage") not in ("vault", "vault-read"):
        return result
    check(_target(target) is not None, "Use one exact research target.")
    check(isinstance(query,str) and len(query)<=600 and (not query or research_notes.safe(query)),
          "Use a short local structural query.")
    q = fingerprint(current, {"target": target}) if current is not None else None
    typed = _features(q)
    explicit = sorted(_words(query))[:64]
    # An explicit concrete gap is the primary lookup, not a union with a
    # possibly broad current contract. Typed context only breaks ties and
    # compares declared guards. It is the lookup itself only when no explicit
    # query was supplied. Never silently replace a miss with generic context.
    terms = set(explicit if query else sorted({t for t,_ in typed})[:64])
    declared = set(_assumptions(q)) if q is not None else set()
    result["queryMode"] = "explicit" if query else "typed" if terms else "family-atlas" if atlas_only else "none"
    if not terms and (query or not atlas_only):
        return result | {"status":"no-query"}
    family = shared.problem(target)
    readers = []
    native_cfg = None
    try:
        native_cfg = shared.config(root)
        if native_cfg:
            readers.append(_native_candidates(root, native_cfg, terms, family, atlas_only))
    except SAFE:
        pass
    try:
        from lts_research.memory import dot_vault
        cfg = dot_vault.binding(root)
        if not native_cfg or (cfg["id"],cfg["repo"]) == (native_cfg["id"],native_cfg["repo"]):
            readers.append(_dot_candidates(root, cfg, terms, family, atlas_only))
    except SAFE:
        pass
    ranked = {}
    for rows in readers:
        try:
            for fp in rows:
                if atlas_only and not fp["obstructions"]:
                    continue
                features = _features(fp)
                matching = {(term, sec) for term,sec in features if term in terms}
                if terms and not matching:
                    continue
                same = shared.problem(fp["source"]["target"]) == family
                exact = shared.identity(fp["source"]["target"]) == shared.identity(target)
                # One actual Dot checkpoint can have both native projection
                # and local restore entries. Deduplicate without losing source.
                ref = fp["source"]
                key = ref.get("checkpointSha256", ref.get("noteBlob"))
                order = (-len({t for t,_ in matching}), -len(typed & features),
                         -len(matching), -int(exact), -int(same), fp["fingerprintSha256"])
                if key not in ranked or order < ranked[key][0]:
                    ranked[key] = (order, fp, matching)
        except SAFE:
            continue
    result["status"] = "available" if ranked else "no-matches"
    for _, fp, matching in sorted(ranked.values(), key=lambda item:item[0]):
        if len(result["candidates"]) >= MAX_CANDIDATES:
            result["omitted"] += 1
            continue
        # Shorter whole records, not truncated mathematical statements. The
        # source pointer and omission counts remain; use it for exact details.
        for detail in (3, 2, 1):
            card = _card(fp, matching, declared, detail)
            if len(canonical(result))+len(canonical(card))+128 <= LIMIT:
                result["candidates"].append(card)
                break
        else:
            result["omitted"] += 1
    if ranked and not result["candidates"]:
        result["status"] = "bounded-output"
    # A single small frontier describes the shortlisted cards. Preserve scope
    # by referring to those exact cards, never union cases across hypotheses.
    for number, card in enumerate(result["candidates"], 1):
        exceptions = [s for row in card["obstructionAtlas"] for s in row["remaining"]]
        entry = dict(candidate=number, obligations=card["remainingObligations"],
                     exceptions=exceptions[:3], omittedExceptions=max(0,len(exceptions)-3))
        if entry["obligations"] or entry["exceptions"]:
            if len(canonical(result))+len(canonical(entry))+128<=LIMIT:
                result["frontier"]["remaining"].append(entry)
            else:
                result["frontier"]["omitted"]+=1
    return result
