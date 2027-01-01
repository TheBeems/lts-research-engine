"""Explicit, append-only observations of externally coordinated Dot research.

The coordinator supplies actual evidence, never a transcript. No dispatch,
network, automatic experiments, or publication decisions occur here.
"""
from collections import defaultdict
from contextlib import closing
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import re
from uuid import uuid4

from lts_research.memory import dot_vault, round_index, shared
from lts_research.evaluation import observer_store
from lts_research import project
from lts_research.research import proof_progress
from lts_research.config import ConfigError, check, fields, fingerprint, parse
from lts_research.ledger import canonical, digest
from lts_research.store import Store

ORIGIN = "dot-observer-v1"
LIMIT = 128 * 1024
RESTORE_LIMIT = 8 * 1024 * 1024
INVENTORY_LIMIT = 512
STANDARD_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
SORRY_DIAGNOSTIC = re.compile(r"\b(?:sorryAx|declaration\s+uses\s+['\"`‘’]?sorry)\b", re.IGNORECASE)
ROUND = re.compile(r"[0-9a-f]{24}")
SHA = re.compile(r"[0-9a-f]{64}")
OID = re.compile(r"[0-9a-f]{40}")
TAG = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}")
SKILL = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}(?:/[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79})?")
TARGET = re.compile(r"(?:catalogue|extra|proofs|reductions|statements)/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*")
PR_PATH = re.compile(r"(?:proofs|reductions|statements)/[A-Za-z0-9_.-]+\.lean")
INPUT = re.compile(r"(?:experiments|reports)/[A-Za-z0-9_.-]+\.json")
EVENT_PATH = re.compile(r"supplements/([0-9a-f]{24})/dot-observer-([0-9a-f]{64})\.json")
ROLES = ("lead", "wiki_scout", "reducer", "lean_formalizer", "proof_reviewer", "search_engineer", "strategist", "ci_reader")
RESULT_KINDS = ("proof", "reduction", "lemma", "bound", "counterexample", "refutation", "ruled-out-approach", "observation")
CORE_KINDS = ("proof", "reduction", "counterexample", "refutation", "bound")
EVENTS = ("independent-verified", "lean-pass", "refutation", "ruled-out-approach", "submitted", "accepted", "merged", "rejected")
OFFICIAL = ("submitted", "accepted", "merged", "rejected")
SOURCE = {"independent-verified": "independent-review", "refutation": "independent-review",
          "ruled-out-approach": "independent-review", "lean-pass": "local-lean",
          "submitted": "github", "merged": "github", "accepted": "lts", "rejected": "lts"}


def match(value, pattern, message="Invalid observation identifier."):
    check(isinstance(value, str) and pattern.fullmatch(value) and not dot_vault.SENSITIVE.search(value), message)
    return value


def tag(value, *, nullable=False):
    if value is None and nullable:
        return value
    return match(value, TAG, "Use a bounded categorical label, not private text.")


def number(value, *, nullable=False, maximum=10**12):
    check(value is None and nullable or type(value) is int and 0 <= value <= maximum, "Invalid or unknown measurement.")
    return value


def timestamp(value):
    return number(value, maximum=4_102_444_800)


def target(value):
    match(value, TARGET)
    check(len(value) <= 2048 and not any(x in (".", "..") for x in value.split("/")), "Invalid exact target.")
    return value


def enabled(access):
    return access["storage"] == "vault" and access["learning"] in ("observe", "evolve")


def permissions(root):
    with Store(project.settings(root), readonly=True) as db:
        return db.bind({})["permissions"]


def load_input(root, name, limit=LIMIT):
    match(name, INPUT, "Use a bounded project-relative JSON input in experiments/ or reports/.")
    raw = dot_vault.bounded(project.local(root, name), limit)
    return parse(raw), digest(raw)


def start(row):
    fields(row, ("version", "id", "target", "family", "upstream", "engine", "started", "profile",
                 "kind", "difficulty", "budgetSeconds", "method", "selectionPolicy", "experiment"), ("dotSession",))
    check(type(row["version"]) is int and row["version"] == 1, "Unsupported Dot observation.")
    match(row["id"], ROUND)
    if row.get("dotSession") is not None:
        match(row["dotSession"], re.compile(r"[0-9a-f]{32}"), "Invalid optional Dot session link.")
    target(row["target"])
    for key in ("family", "profile", "kind", "method", "selectionPolicy"):
        tag(row[key])
    match(row["upstream"], OID)
    match(row["engine"], OID)
    timestamp(row["started"])
    number(row["difficulty"], nullable=True, maximum=1000)
    check(number(row["budgetSeconds"], maximum=31536000) > 0, "Missing work budget.")
    # Dot selection is always coordinator-directed; no active strategist policy.
    check(row["selectionPolicy"] in ("lead", "shadow"), "Dot strategist is shadow-only.")
    experiment = row["experiment"]
    if experiment is not None:
        fields(experiment, ("name", "axis", "arm", "control", "candidate"))
        for key in ("name", "control", "candidate"):
            tag(experiment[key])
        check(experiment["axis"] in ("method", "selectionPolicy") and experiment["arm"] in ("control", "candidate")
              and experiment["control"] != experiment["candidate"]
              and row[experiment["axis"]] == experiment[experiment["arm"]], "Freeze exactly one intervention and arm before work.")
        if experiment["axis"] == "selectionPolicy":
            check({experiment["control"], experiment["candidate"]} == {"lead", "shadow"}, "Compare only lead and shadow.")
    return row


def validate_session_link(root, row):
    """Optional traceability to a real admission; external Dot work needs none."""
    if row.get("dotSession") is None:
        return
    from lts_research.research.dot_mode import LEDGER
    path = project.local(root, LEDGER)
    check(path.exists(), "Optional Dot trial link unavailable; omit it for external or unknown sessions.")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        raw = db.execute("SELECT data FROM trials WHERE id=?", (row["dotSession"],)).fetchone()
    check(raw is not None, "Unknown optional Dot trial link.")
    trial = parse(raw[0])
    check(trial["session"] == row["dotSession"] and trial["target"] == row["target"]
          and trial["revision"] == row["upstream"], "Optional Dot trial link does not match target and revision.")


def skills(rows):
    if rows is None:
        return rows
    check(isinstance(rows, list) and len(rows) <= 32, "Invalid skills observation.")
    seen = set()
    for row in rows:
        fields(row, ("name", "version"))
        match(row["name"], SKILL, "Use an actual skill identifier.")
        check(row["name"] not in seen, "Duplicate skill.")
        seen.add(row["name"])
        if row["version"] is not None:
            match(row["version"], SHA)
    return rows


def closing_record(row, opening):
    fields(row, ("version", "id", "ended", "outcome", "researchSeconds", "infraSeconds", "tokens", "agents", "artifacts", "strategistReport"), ("proofProgress",))
    check(type(row["version"]) is int and row["version"] == 1 and row["id"] == opening["id"], "Wrong round close.")
    end = timestamp(row["ended"])
    check(end >= opening["started"], "Round closes before start.")
    elapsed = end - opening["started"]
    for key in ("researchSeconds", "infraSeconds"):
        number(row[key], nullable=True, maximum=elapsed)
    check(sum(row[k] for k in ("researchSeconds", "infraSeconds") if row[k] is not None) <= elapsed,
          "Research and infrastructure times must be disjoint.")
    number(row["tokens"], nullable=True)
    check(row["outcome"] in ("completed", "partial", "stopped"), "Invalid close status.")
    agents = row["agents"]
    # null is unknown; [] is observed no launches. No fictitious roster from configuration.
    if agents is not None:
        check(isinstance(agents, list) and len(agents) <= 32, "Invalid actual agents.")
        slots = set()
        for a in agents:
            fields(a, ("slot", "role", "model", "effort", "recommended", "chosen", "used"))
            slot = number(a["slot"], maximum=1000)
            check(a["role"] in ROLES and slot not in slots, "Invalid or duplicate observed agent.")
            slots.add(slot)
            tag(a["model"], nullable=True)
            tag(a["effort"], nullable=True)
            for key in ("recommended", "chosen", "used"):
                skills(a[key])
            if a["role"] == "strategist":
                check(opening["selectionPolicy"] == "shadow", "Strategist may advise in shadow only.")
    advice = row["strategistReport"]
    if advice is not None:
        fields(advice, ("file", "sha256"))
        match(advice["file"], INPUT)
        match(advice["sha256"], SHA)
        check(opening["selectionPolicy"] == "shadow" and any(a["role"] == "strategist" for a in agents or []),
              "A report requires an actually observed shadow adviser.")
    artifacts = row["artifacts"]
    check(isinstance(artifacts, list) and len(artifacts) <= 64, "Invalid result inventory.")
    seen, kinds = set(), {}
    for item in artifacts:
        fields(item, ("resultId", "file", "sha256", "kind", "checkpointSha256"))
        match(item["resultId"], ROUND)
        check(kinds.setdefault(item["resultId"], item["kind"]) == item["kind"], "A result identity cannot change kind.")
        match(item["file"], dot_vault.ARTIFACT)
        match(item["sha256"], SHA)
        check(item["sha256"] not in seen and item["kind"] in RESULT_KINDS, "Duplicate or unknown result artifact.")
        seen.add(item["sha256"])
        if item["checkpointSha256"] is not None:
            match(item["checkpointSha256"], SHA)
    proof_progress.validate(row.get("proofProgress"), seen, row["researchSeconds"])
    return row


def validate_artifacts(root, row, opening):
    for artifact in row["artifacts"]:
        name = artifact["file"]
        data = dot_vault.bounded(project.local(root, name), dot_vault.LIMIT)
        dot_vault.artifact_data(data, Path(name).name)
        check(digest(data) == artifact["sha256"], "Artifact has changed since the recorded observation.")
    report = row["strategistReport"]
    if report is not None:
        payload, sha = load_input(root, report["file"])
        check(isinstance(payload, dict) and sha == report["sha256"], "Invalid or changed shadow advice report.")
        # The existing `strategy compare`/`history` output can contain multiple
        # assignments. Select exactly one matching observed shadow advice, not
        # a preview or a proposed plan. Retain only the file hash and linkage.
        candidates = payload.get("selections", [payload])
        check(isinstance(candidates, list), "Invalid shadow report.")
        matches = [p for p in candidates if isinstance(p, dict) and p.get("mode") == "shadow"
                   and isinstance(p.get("context"), dict) and isinstance(p.get("advice"), dict)
                   and isinstance(p.get("advisor"), dict) and p.get("isolation") == "verified"
                   and p["context"].get("revision") == opening["upstream"]
                   and isinstance(p["context"].get("target"), str)
                   and shared.within(p["context"]["target"], opening["target"])]
        check(len(matches) == 1, "Select one exact observed shadow advice report; unavailable is unknown.")
        plan = matches[0]
        methods = plan["advice"].get("methods")
        check(isinstance(methods, dict), "Missing actual recommendations.")
        for a in row["agents"] or []:
            if a["role"] in methods and a["recommended"] is not None:
                check(sorted(s["name"] for s in a["recommended"]) == sorted(methods[a["role"]]),
                      "Reported recommendations differ from the observed adviser report.")
        actual = plan["advisor"].get("runtime")
        check(isinstance(actual, dict) and isinstance(actual.get("model"), str)
              and isinstance(actual.get("reasoningEffort"), str)
              and any(a["role"] == "strategist" and a["model"] == actual.get("model")
              and a["effort"] == actual.get("reasoningEffort") for a in row["agents"] or []),
              "Actual shadow adviser differs from report.")



def event(row, opening, closed):
    fields(row, ("version", "round", "artifactSha256", "kind", "observedAt", "source", "evidenceSha256", "receiptSha256", "review", "pr"))
    check(type(row["version"]) is int and row["version"] == 1 and row["round"] == opening["id"], "Wrong observation round.")
    kind = row["kind"]
    check(kind in EVENTS and row["source"] == SOURCE[kind], "Unknown or mismatched evidence source.")
    check(timestamp(row["observedAt"]) >= opening["started"], "Evidence predates the round.")
    sha = match(row["artifactSha256"], SHA)
    known = {a["sha256"]: a for a in closed["artifacts"]}
    check(sha in known, "Evidence is not for an exact recorded artifact.")
    for key in ("evidenceSha256", "receiptSha256"):
        match(row[key], SHA)
    if kind in ("independent-verified", "refutation", "ruled-out-approach"):
        review = row["review"]
        fields(review, ("author", "reviewer"))
        slots = {a["slot"]: a["role"] for a in closed["agents"] or []}
        for key in ("author", "reviewer"):
            number(review[key], maximum=1000)
            check(review[key] in slots, "Review needs two actually observed agents.")
        check(review["author"] != review["reviewer"] and slots[review["reviewer"]] == "proof_reviewer",
              "Require a distinct observed independent reviewer.")
        if kind != "independent-verified":
            check(known[sha]["kind"] == kind, "Refutation or ruled-out result must be classified explicitly.")
    else:
        check(row["review"] is None, "Review evidence is separate.")
    if kind in OFFICIAL:
        pr = row["pr"]
        fields(pr, ("number", "url", "path", "head", "merge"))
        check(number(pr["number"]) > 0 and pr["url"] == f"https://github.com/lefttosolve2/open-math-agents/pull/{pr['number']}",
              "Use an exact upstream PR link.")
        match(pr["path"], PR_PATH)
        check(Path(pr["path"]).name == Path(known[sha]["file"]).name
              and shared.within(pr["path"], opening["target"], scope="branch"),
              "Public file must match the recorded artifact and exact target branch.")
        match(pr["head"], OID)
        if kind == "merged":
            match(pr["merge"], OID)
        else:
            check(pr["merge"] is None, "Only separately observed merge evidence supplies a merge commit.")
    else:
        check(row["pr"] is None, "Local results are not public verdicts.")
    return row


def audited_diagnostics(messages):
    """An isolated compile alone is not proof acceptance: require an axiom audit."""
    from lts_research.lts.local_lean import MAX_LOG
    # The runner retains only the last MAX_LOG bytes. A truncated diagnostic
    # cannot establish absence of an earlier sorry warning.
    check(isinstance(messages, str) and len(messages.encode("utf-8")) < MAX_LOG,
          "Missing or potentially truncated Lean diagnostics.")
    audits = 0
    for line in messages.splitlines():
        if not line.startswith("{"):
            continue
        diagnostic = parse(line)
        if not isinstance(diagnostic, dict) or diagnostic.get("severity") != "information":
            continue
        data = diagnostic.get("data")
        if not isinstance(data, str):
            continue
        hit = re.fullmatch(r"'.+' depends on axioms:\s*\[([^]]*)\]\s*", data, re.DOTALL)
        if hit:
            axioms = {x.strip() for x in hit[1].split(",") if x.strip()}
            check(axioms <= STANDARD_AXIOMS, "Unsupported Lean axiom evidence.")
            audits += 1
        elif re.fullmatch(r"'.+' does not depend on any axioms\s*", data, re.DOTALL):
            audits += 1
    check(audits > 0, "No explicit Lean axiom audit.")


def validate_evidence(row, observation, sha):
    """Check the selected receipt's bytes and explicit content binding.

    A coordinator can attest an observed external receipt; this does not run
    Lean or fetch a public verdict. Raw receipt contents are never stored.
    """
    check(sha == row["evidenceSha256"] and isinstance(observation, dict), "Exact evidence receipt digest differs.")
    kind = row["kind"]
    if kind == "lean-pass":
        # Do not treat Lean's successful diagnostic exit as a completed proof.
        # A sorry warning can coexist with exit 0 and passed=True.
        messages = observation.get("messages", "")
        check(isinstance(messages, str) and not SORRY_DIAGNOSTIC.search(messages),
              "Lean reports an admitted declaration.")
        check(observation.get("status") == "completed" and type(observation.get("exitCode")) is int
              and observation["exitCode"] == 0 and observation.get("passed", True) is True,
              "No exact local Lean pass.")
        if observation.get("digest") == row["artifactSha256"]:
            check(observation.get("passed") is True, "Missing native Lean pass receipt.")
            if observation.get("kind") == "local-lts-check":
                verdict = observation.get("localVerdict")
                check(isinstance(verdict, dict) and verdict.get("verdict") == "accepted",
                      "Missing accepted local LTS checker verdict.")
            else:
                check(observation.get("kind") == "local-diagnostic", "Unknown native Lean receipt.")
                audited_diagnostics(messages)
            return
        if observation.get("sourceSha256") == row["artifactSha256"]:
            audited_diagnostics(messages)
            return
        # When an external coordinator inserts a trusted statement guard, the
        # checked source is not byte-identical to the original proof. Record
        # the explicitly reviewed binding and original checker receipt digest.
        check(observation.get("artifactSha256") == row["artifactSha256"]
              and observation.get("kind") == "lean-pass" and observation.get("guard") == "ok",
              "Guarded Lean evidence must bind the exact submitted proof and check.")
        match(observation.get("checkedSha256"), SHA)
        match(observation.get("checkerReceiptSha256"), SHA)
        check(isinstance(observation.get("axioms"), list) and
              all(isinstance(a, str) and a in STANDARD_AXIOMS for a in observation["axioms"]),
              "Unsupported Lean axiom evidence.")
    else:
        # These compact receipts are supplied by the trusted coordinator after
        # inspecting the original independent review or live public records.
        check(observation.get("kind") == kind and observation.get("artifactSha256") == row["artifactSha256"]
              and observation.get("source") == row["source"] and observation.get("review") == row["review"]
              and observation.get("pr") == row["pr"], "Receipt does not match the exact observed result.")
        match(observation.get("sourceReceiptSha256"), SHA)
        if kind in OFFICIAL:
            if kind in ("submitted", "merged"):
                check(observation.get("github") == ("merged" if kind == "merged" else "open"), "GitHub state is not the reported status.")
            else:
                check(observation.get("verdict") == kind, "Missing official LTS verdict; GitHub merge is not acceptance.")


def evidence_key(row):
    # A refreshed receipt for the same observed fact must not count twice. Pin
    # changed heads separately; never infer acceptance from a merge or vice versa.
    pr = row["pr"]
    return fingerprint([row["round"], row["artifactSha256"], row["kind"],
                        [pr[k] for k in ("number", "path", "head", "merge")] if pr else row["review"]])


def table(db):
    return db is not None and db.execute("SELECT 1 FROM sqlite_schema WHERE name='dot_observations'").fetchone()


def init(db):
    db.execute("CREATE TABLE IF NOT EXISTS dot_observations(id TEXT, stage TEXT, data BLOB, PRIMARY KEY(id,stage))")
    db.execute("CREATE TABLE IF NOT EXISTS dot_observer_events(id TEXT PRIMARY KEY, round TEXT, data BLOB)")


def get(db, key, stage):
    if table(db):
        raw = db.execute("SELECT data FROM dot_observations WHERE id=? AND stage=?", (key, stage)).fetchone()
        return parse(raw[0]) if raw else None


def append_round(db, key, stage, data):
    old = get(db, key, stage)
    check(old is None or canonical(old) == canonical(data), "Immutable Dot observation conflict.")
    if old is None:
        if stage == "close":
            opening = get(db, key, "start")
            existing, content_ids = {}, {}
            for other, raw in db.execute("SELECT id,data FROM dot_observations WHERE stage='close'"):
                owner = get(db, other, "start")
                for a in parse(raw)["artifacts"]:
                    existing[a["resultId"]] = (shared.identity(owner["target"])[0], a["kind"])
                    content_ids[a["sha256"]] = a["resultId"]
            for a in data["artifacts"]:
                identity = (shared.identity(opening["target"])[0], a["kind"])
                check(existing.get(a["resultId"], identity) == identity
                      and content_ids.get(a["sha256"], a["resultId"]) == a["resultId"],
                      "Stable result identity belongs to another root or kind, or exact bytes already identify a result.")
        db.execute("INSERT INTO dot_observations VALUES(?,?,?)", (key, stage, canonical(data)))
    return old is None


def round_events(db, key):
    return [parse(raw) for raw, in db.execute("SELECT data FROM dot_observer_events WHERE round=? ORDER BY id", (key,))]


def append_event(db, row, opening, closed):
    event(row, opening, closed)
    if row["kind"] in OFFICIAL and row["kind"] != "submitted":
        check(any(e["kind"] == "submitted" and e["artifactSha256"] == row["artifactSha256"]
                  and all(e["pr"][k] == row["pr"][k] for k in ("number", "head", "path"))
                  and e["observedAt"] <= row["observedAt"] for e in round_events(db, opening["id"])),
              "Pin the actual submitted artifact and PR head first.")
    key = evidence_key(row)
    if db.execute("SELECT 1 FROM dot_observer_events WHERE id=?", (key,)).fetchone():
        return False
    db.execute("INSERT INTO dot_observer_events VALUES(?,?,?)", (key, row["round"], canonical(row)))
    return True


def progress_samples(rows, events):
    # Only actual complete, measured work with known role and skill observations
    # can support a repeated-gap recommendation. No change to experiment cohorts.
    verified = {(e["round"], e["artifactSha256"]) for e in events
                if e["kind"] in ("independent-verified", "refutation", "ruled-out-approach", "accepted")}
    samples = []
    for opening, closed in sorted(rows, key=lambda pair: (pair[0]["started"], pair[1]["ended"], pair[0]["id"])):
        agents = closed["agents"]
        progress = closed.get("proofProgress")
        comparable = None
        if (progress is not None and progress["evidenceClass"] == "bounded-example"
                and closed["outcome"] == "completed" and opening["experiment"] is None
                and opening["difficulty"] is not None and agents
                and all(a["kind"] == "observation" for a in closed["artifacts"])
                and all(a[k] is not None for a in agents for k in ("model", "effort", "chosen", "used"))
                and all(s["version"] is not None for a in agents for k in ("chosen", "used") for s in a[k])):
            comparable = fingerprint([
                {k: opening[k] for k in ("engine", "family", "profile", "kind", "difficulty",
                                        "budgetSeconds", "method", "selectionPolicy")},
                sorted((a["role"], a["model"], a["effort"], fingerprint(a["chosen"]), fingerprint(a["used"]))
                       for a in agents)])
        samples.append(proof_progress.sample(round_id=opening["id"], target=opening["target"],
            revision=opening["upstream"], comparable=comparable, progress=progress,
            seconds=closed["researchSeconds"], started=opening["started"], ended=closed["ended"], reviewed=bool(progress and
                (opening["id"], progress["evidenceSha256"]) in verified)))
    return samples


def metrics(rows, events):
    def total(key):
        vals = [closed[key] for _, closed in rows]
        return sum(vals) if vals and None not in vals else None
    by_kind = {}
    artifacts = {(a["id"], item["sha256"]): item for a,c in rows for item in c["artifacts"]}
    relevant = {a["id"] for a, _ in rows}
    verified = defaultdict(set)
    for kind in EVENTS:
        keys = set()
        for e in events:
            if e["kind"] != kind or e["round"] not in relevant:
                continue
            item = artifacts[e["round"], e["artifactSha256"]]
            # Count results by a stable mathematical identity, not each helper
            # file or Lean spelling. Retain exact byte-level check counts and
            # unique public PR counts separately from scientific outcomes.
            key = e["pr"]["number"] if e["pr"] else e["artifactSha256"] if kind == "lean-pass" else item["resultId"]
            keys.add(key)
            if kind in ("independent-verified", "refutation", "ruled-out-approach"):
                verified[item["kind"]].add(item["resultId"])
        by_kind[kind] = len(keys)
    research, tokens = total("researchSeconds"), total("tokens")
    classifications = {k: len(verified[k]) for k in RESULT_KINDS}
    return dict(rounds=len(rows), roots=len({shared.identity(a["target"])[0] for a, _ in rows}),
                outcomes=by_kind, independentlyVerifiedByKind=classifications,
                coreVerifiedByKind={k: classifications[k] for k in CORE_KINDS},
                helperVerifiedByKind={k: classifications[k] for k in RESULT_KINDS if k not in CORE_KINDS},
                elapsedSeconds=sum(c["ended"]-a["started"] for a,c in rows),
                researchSeconds=research, infraSeconds=total("infraSeconds"), tokens=tokens,
                knownResearchRounds=sum(c["researchSeconds"] is not None for _, c in rows),
                knownInfraRounds=sum(c["infraSeconds"] is not None for _, c in rows),
                knownTokenRounds=sum(c["tokens"] is not None for _, c in rows),
                ranking=False, proofProgress=proof_progress.metrics(progress_samples(rows, events)))


def cohort(opening, closed):
    test = opening["experiment"]
    agents = closed["agents"]
    if not test or not agents or opening["difficulty"] is None or closed["outcome"] != "completed" or closed["researchSeconds"] is None:
        return None
    if any(a[k] is None for a in agents for k in ("model", "effort", "chosen", "used")):
        return None
    if any(s["version"] is None for a in agents for k in ("chosen", "used") for s in a[k]):
        return None
    if test["axis"] == "selectionPolicy" and opening["selectionPolicy"] == "shadow":
        # A nominated shadow arm is not evidence of an actual consultation.
        if closed["strategistReport"] is None or not any(a["role"] == "strategist" for a in agents) or not any(
                a["role"] != "strategist" and a["recommended"] is not None for a in agents):
            return None
    roles = sorted((a["role"], a["model"], a["effort"]) for a in agents if a["role"] != "strategist")
    if test["axis"] == "method":
        roles = sorted((a["role"], a["model"], a["effort"], fingerprint(a["chosen"]), fingerprint(a["used"])) for a in agents)
    comparable = {k: opening[k] for k in ("engine", "family", "profile", "kind", "difficulty", "budgetSeconds", "method", "selectionPolicy") if k != test["axis"]}
    return fingerprint([ORIGIN, comparable, roles, {k: test[k] for k in ("name", "axis", "control", "candidate")}])


def comparisons(rows, events):
    groups = defaultdict(list)
    for opening, closed in rows:
        key = cohort(opening, closed)
        if key:
            groups[key].append((opening, closed))
    out = []
    for key, group in groups.items():
        counts = defaultdict(int)
        for a, _ in group:
            counts[shared.identity(a["target"])[0]] += 1
        # Exclude duplicate roots in both arms, not a favorable cherry-picked attempt.
        usable = [(a,c) for a,c in group if counts[shared.identity(a["target"])[0]] == 1]
        arms = {arm: metrics([(a,c) for a,c in usable if a["experiment"]["arm"] == arm], events)
                for arm in ("control", "candidate")}
        out.append(dict(scope=key, experiment=group[0][0]["experiment"]["name"], arms=arms,
                        excludedRepeated=len(group)-len(usable),
                        readyForReview=all(a["roots"] >= 8 for a in arms.values()) and arms["control"]["roots"] == arms["candidate"]["roots"],
                        applied=False))
    return out


def observations(db):
    if not table(db):
        return [], [], 0
    rows, pending = [], 0
    for key, raw in db.execute("SELECT id,data FROM dot_observations WHERE stage='start' ORDER BY rowid"):
        closed = get(db, key, "close")
        if closed is None:
            pending += 1
        else:
            opening = start(parse(raw))
            rows.append((opening, closing_record(closed, opening)))
    events = [event(e, get(db, e["round"], "start"), get(db, e["round"], "close"))
              for (raw,) in db.execute("SELECT data FROM dot_observer_events") for e in [parse(raw)]]
    return rows, events, pending


def status(root, access):
    if not enabled(access):
        return dict(origin=ORIGIN, enabled=False, applied=False)
    with observer_store.database(root) as db:
        rows, events, pending = observations(db)
    result=dict(origin=ORIGIN, enabled=True, pendingRounds=pending, metrics=metrics(rows, events),
                comparisons=comparisons(rows, events) if access["learning"] == "evolve" else [], applied=False)
    # Separate local observed network traffic from proof/verdict and token
    # metrics. This does not invent events, change comparisons or persist a
    # scientific result; no data is available from external/native MCPs.
    from lts_research.lts import network
    try:
        policy=network.policy(root)
        if policy and policy["mode"]!="off":
            data=network.Coordinator(None).summary(policy["project"])
            result["networkObservation"]=dict(mode=policy["mode"],totals=data["totals"],applied=False,
                                               scope="local instrumented transports; unknown external traffic")
    except (OSError,sqlite3.Error,ConfigError):
        result["networkObservation"]=dict(totals=None,applied=False,status="unavailable")
    return result


def progress_advice(root, access, target, revision):
    """Read existing Dot observations only; no permission or policy mutation."""
    if not enabled(access):
        return None
    with observer_store.database(root) as db:
        rows, events, _ = observations(db)
    return proof_progress.switch_advice(progress_samples(rows, events), target, revision)


def round_record(opening, closed, binding):
    def utc(t):
        return datetime.fromtimestamp(t, timezone.utc).isoformat()
    return dict(id=opening["id"], target=opening["target"], revision=opening["upstream"], origin=ORIGIN,
                mode="dot-observation", profile="Dot", method=opening["method"], started=utc(opening["started"]),
                ended=utc(closed["ended"]), tokens=closed["tokens"], verification="unconfirmed",
                outcome="Dot research observation (inspect independent evidence events)", failure="unknown", next="unknown", lemmas=[],
                observation=dict(vault=binding, start=opening, close=closed))


def export(root, db, key):
    opening, closed = get(db, key, "start"), get(db, key, "close")
    check(opening and closed, "Close this observed round first.")
    row = round_record(opening, closed, dot_vault.binding(root))
    files = shared.round_files(row)
    for e in round_events(db, key):
        raw = canonical(e) + b"\n"
        files[f"supplements/{key}/dot-observer-{digest(raw)}.json"] = raw
    # Bound the full restorable inventory, including JSON encoding overhead.
    # Match restore's packet shape, reserving a 40-character pinned head.
    check(len(files) <= INVENTORY_LIMIT and all(len(raw) <= LIMIT for raw in files.values()),
          "Dot round exceeds the private restoration inventory.")
    packet = dict(vault=row["observation"]["vault"], id=key,
                  files={path: dict(sha256=digest(raw), text=raw.decode()) for path, raw in files.items()})
    check(len(canonical(dict(packet, head="0"*40))) + 1 <= RESTORE_LIMIT,
          "Dot round exceeds the aggregate restoration limit.")
    return dict(**packet, indexLine=shared.index_line(row), applied=False)


def restore(root, db, packet):
    fields(packet, ("vault", "id", "head", "files"))
    check(packet["vault"] == dot_vault.binding(root), "Wrong verified private Vault binding.")
    match(packet["head"], OID, "Pin the verified private branch commit.")
    key = match(packet["id"], ROUND)
    files = packet["files"]
    check(isinstance(files, dict) and 2 <= len(files) <= INVENTORY_LIMIT, "Invalid round restoration inventory.")
    decoded = {}
    for path, value in files.items():
        fields(value, ("sha256", "text"))
        match(value["sha256"], SHA)
        check(isinstance(value["text"], str), "Invalid file encoding.")
        raw = value["text"].encode("utf-8")
        check(len(raw) <= LIMIT and digest(raw) == value["sha256"], "Changed private observation file.")
        decoded[path] = raw
    record_path = f"rounds/{key}/record.json"
    row = parse(decoded[record_path])
    check(row.get("origin") == ORIGIN and row["id"] == key, "Do not infer Dot metrics from historic checkpoints.")
    obs = row["observation"]
    opening = start(obs["start"])
    closed = closing_record(obs["close"], opening)
    expected = shared.round_files(round_record(opening, closed, packet["vault"]))
    check(all(decoded.get(path) == raw for path, raw in expected.items()), "Private round does not match its observation.")
    append_round(db, key, "start", opening)
    append_round(db, key, "close", closed)
    pending = []
    for path, raw in decoded.items():
        if path in expected:
            continue
        hit = EVENT_PATH.fullmatch(path)
        check(hit and hit[1] == key and hit[2] == digest(raw), "Unexpected or altered private observation event.")
        e = event(parse(raw), opening, closed)
        check(raw == canonical(e) + b"\n", "Noncanonical event encoding.")
        pending.append(e)
    # Restore submissions before subsequent status events, regardless of path order.
    for e in sorted(pending, key=lambda x: (x["kind"] != "submitted", x["observedAt"], evidence_key(x))):
        append_event(db, e, opening, closed)
    return dict(id=key, restored=True, applied=False, events=len(pending))


def commands(groups):
    group = groups.add_parser("dot-observer", help="record actual external Dot evidence; read-only advice")
    sub = group.add_subparsers(dest="action", required=True)
    sub.add_parser("new-id")
    sub.add_parser("status")
    for action in ("begin", "close", "event", "restore", "plan-index"):
        p = sub.add_parser(action)
        p.add_argument("file", help="bounded project-relative JSON in experiments/ or reports/")
        if action == "event":
            p.add_argument("--evidence-file", required=True, help="exact selected evidence receipt JSON in reports/ or experiments/")
        if action in ("event", "restore"):
            p.add_argument("--confirmed", action="store_true", help="coordinator confirmed actual exact evidence/readback")
    p = sub.add_parser("export")
    p.add_argument("id")


def execute(args):
    check(args.project is not None, "Select a private project with --project.")
    root = project.project_root(args.project)
    access = permissions(root)
    if args.action == "status":
        return status(root, access)
    check(enabled(access), "Enable private Observe or Evolve first.")
    if args.action == "new-id":
        return dict(id=uuid4().hex[:24], applied=False)
    if args.action == "export":
        with observer_store.database(root) as db:
            return export(root, db, match(args.id, ROUND))
    row, sha = load_input(root, args.file, RESTORE_LIMIT if args.action == "restore" else LIMIT)
    check(isinstance(row, dict), "Expected a compact Dot observation JSON object.")
    if args.action == "plan-index":
        fields(row, ("id", "index", "pages"))
        with observer_store.database(root) as db:
            out = export(root, db, match(row["id"], ROUND))
        return round_index.update(row["index"], [(out["id"], out["indexLine"])], row["pages"].get)
    with observer_store.database(root, write=True) as db:
        init(db)
        if args.action == "begin":
            opening = start(row)
            if get(db, opening["id"], "start") is None:
                validate_session_link(root, opening)
            check(opening["experiment"] is None or access["learning"] == "evolve", "Evolve is required for an explicit comparison.")
            return dict(id=opening["id"], recorded=append_round(db, opening["id"], "start", opening), applied=False)
        if args.action == "close":
            opening = get(db, match(row.get("id"), ROUND), "start")
            check(opening is not None, "Record the actual start first.")
            closed = closing_record(row, opening)
            validate_artifacts(root, closed, opening)
            return dict(id=opening["id"], recorded=append_round(db, opening["id"], "close", closed), applied=False)
        check(args.confirmed, "Coordinator must confirm actual exact evidence or pinned private readback.")
        if args.action == "restore":
            return restore(root, db, row)
        # The selected input is the coordinator's compact receipt, and its exact
        # SHA is measured by the engine. evidenceSha256 binds the original observed
        # source receipt, which stays outside the observer (no transcript/secret).
        check("receiptSha256" not in row, "Receipt hash is measured, not supplied.")
        row = dict(row, receiptSha256=sha)
        key = match(row.get("round"), ROUND)
        opening, closed = get(db, key, "start"), get(db, key, "close")
        check(opening and closed, "Close the observed round before recording outcome evidence.")
        evidence, evidence_sha = load_input(root, args.evidence_file)
        validate_evidence(event(row, opening, closed), evidence, evidence_sha)
        return dict(id=key, recorded=append_event(db, row, opening, closed), applied=False)
