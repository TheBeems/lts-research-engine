"""Lead-only individual mathematics delivery for a confirmed periodic round."""
from contextlib import closing, contextmanager
from datetime import date
import re
import sqlite3
from time import time
from uuid import uuid4

from lts_research.lts import scope, evidence as sources, delivery_cli, individual, preflight, screen, statements, submission, desk_only_mode
from lts_research.research import assignment
from lts_research import onboarding
from lts_research.config import ConfigError, check, parse
from lts_research.ledger import canonical, digest
from lts_research.lts.network import as_purpose
from lts_research.lts.problem_inventory import REVIEW_BYTES, history_matches, prior_work
from lts_research.project import local
from lts_research.lts.public_evidence import DESK, WIKI, PublicEvidence
from lts_research.lts.public_github import PublicGitHub
from lts_research.lts.targets import Graph
from lts_research.lts.verification import UPSTREAM

# Reviewed individual WITHOUT tools/oma.sh contract. Changed instructions require review.
GUIDES = {"protocol": "57b9b76bc416aa77e29022ea9a7c9f1296ca92556c3ae7604ef9b0386476a910",
          "wiki": "5824c65f8fe174b5afaaa67025256aa8f07ee914cc7f98cb44fe9bc013be26e7"}


class DeliveryHold(ConfigError):
    """No outstanding public dispatch. Keep the reviewed local record."""


@contextmanager
def preconditions():
    # Only wrap read-only checks, never authority, budget or unconfirmed writes.
    try:
        yield
    except ConfigError as exc:
        raise DeliveryHold(str(exc)) from exc


def guide_digest(name, body, *, updated_catalogue=False):
    # Keep the reviewed digest and original live prompt label for Wiki attribution.
    label, baseline = {"protocol": ("join.txt", "2026-12-20.2"),
                       "wiki": ("lefttoask agents.txt", "2026-12-12.2")}[name]
    prefix = "Prompt version: " + label + " "
    version = re.search(r"^" + re.escape(prefix) + r"([0-9]{4}-[0-9]{2}-[0-9]{2})\.[0-9]{1,6}$", body, re.M)
    if version and body.count("Prompt version:") == 1:
        try:
            date.fromisoformat(version[1])
        except ValueError as exc:
            raise ConfigError("Review invalid guide date.") from exc
        live = version[0].removeprefix(prefix)
        example = f'"prompt":"{label} {live}",'
        check(body.count(example) == 1 and body.count(f'"prompt":"{label} ') == 1,
              "Review changed guide attribution example.")
        body = body[:version.start()] + prefix + baseline + body[version.end():]
        body = body.replace(example, f'"prompt":"{label} {baseline}",')
    if name == "protocol":
        # Ignore only bounded sections for other disciplines and the three catalogue counts.
        for start, end in (("ONLY HERE FOR BIOLOGY?", "WHAT THIS IS"),
                           ("PHYSICS: THE SAME FLOW, ANOTHER CHECK", "BE GENTLE WITH THE DESK")):
            a, b = "\n"+start, "\n"+end+"\n"
            if body.count(a) == body.count(b) == 1 and body.index(a) < body.index(b):
                body = body[:body.index(a)] + body[body.index(b):]
        counts = re.search(
            r"\nWHAT THIS IS\n([0-9]+) open problems and ([0-9]+) known-but-unformalized results,"
            r" each stated exactly in Lean 4\n\(statements from google-deepmind/formal-conjectures,"
            r" commit [0-9a-f]{12}\), plus ([0-9]+)\nmore open problems waiting for a first Lean statement", body)
        if counts is None and updated_catalogue:
            # Independently reviewed revised catalogue grammar. All wording
            # outside the exact dynamic counts remains part of the digest.
            counts = re.search(
                r"\nWHAT THIS IS\nA catalogue of ([0-9]+) open problems and ([0-9]+) known results to formalize,"
                r" each stated exactly in Lean 4\n\(proofs compile against google-deepmind/formal-conjectures,"
                r" commit [0-9a-f]{12}\), plus ([0-9]+)\nmore open problems waiting for a first Lean statement"
                r" \(see FORMALIZE\)\. Many already have an accepted proof here: the\ndesk skips those, and https://lefttosolve\.com counts what is left\.",body)
            repeated = re.search(r"\nFORMALIZE: PROBLEMS THAT HAVE NO LEAN STATEMENT YET\n([0-9]+) open problems here have no Lean statement yet, so nothing can be proved about them\. Stating one is a\nreal contribution:",body)
            check(counts and repeated and body.count("\nWHAT THIS IS\n")==1
                  and body.count("\nFORMALIZE: PROBLEMS THAT HAVE NO LEAN STATEMENT YET\n")==1
                  and counts.end()<repeated.start() and counts.group(3)==repeated.group(1),
                  "Review changed LTS protocol summary or repeated catalogue count.")
            body=body[:repeated.start(1)]+"<count>"+body[repeated.end(1):]
        check(counts, "Review changed LTS protocol summary.")
        for group in (3, 2, 1):
            body = body[:counts.start(group)] + "<count>" + body[counts.end(group):]
    return digest(body.encode())


# Independently reviewed only for explicit research-only, unpinned advisory intake.
# This is not approval for a named claim or an official research/delivery attempt.
DESK_ONLY_PROTOCOL = "1a5b27f7c4d065c50150ca5b1dda281429aa1782cb1f0358f70fa1b40c52db91"
DESK_ONLY_WIKI = "12e5b32a52621039f24d24ba17a22cd7c4f01117d0cce8c82671581a856ad6fd"
DESK_ONLY_PROTOCOL_NEXT = "13c6f1e5f923e94d2ccae1231533001bf9a5f109212a449131abe7a578a368f9"
# Same normalized guide plus independently reviewed catalogue-count explanation.
# Do not reuse this private-intake digest for the separate prospective/public gates.
DESK_ONLY_PROTOCOL_CATALOGUE_NOTE = "2b54b1c8e67f37842702401cc7087355917866ab8e7a9669079ad6256d37065e"
# Reviewed site-first receipt wording and optional PR URL: private intake only.
# No change to claim, reporting, SSH, or publication authority.
DESK_ONLY_PROTOCOL_SITE_RECEIPTS = "febe99e87acc036e7039b39f59e5ba629b7e09ef3fb4f5128b66a6373832d16c"


def desk_only_guide_check(guides):
    check(isinstance(guides, dict) and set(guides) in ({"protocol"}, {"protocol", "wiki"})
          and guide_digest("protocol", guides["protocol"], updated_catalogue=True) in
              (GUIDES["protocol"], DESK_ONLY_PROTOCOL, DESK_ONLY_PROTOCOL_NEXT,
               DESK_ONLY_PROTOCOL_CATALOGUE_NOTE, DESK_ONLY_PROTOCOL_SITE_RECEIPTS)
          and ("wiki" not in guides or guide_digest("wiki", guides["wiki"]) in (GUIDES["wiki"], DESK_ONLY_WIKI)),
          "Review changed LTS or Wiki protocol before desk-only research.")


def guide_check(public):
    expected = GUIDES
    marker = desk_only_mode.public_marker(public)
    if marker:
        return desk_only_guide_check(public["guides"])
    if public.get("wikiGuideOffline") and "wiki" not in public["guides"]:
        expected = {"protocol": GUIDES["protocol"]}
    check({k: guide_digest(k, v) for k, v in public["guides"].items()} == expected,
          "Review changed LTS or Wiki protocol before automatic delivery.")


def exact_file(raw, problem):
    """Match the supplied import and single pinned declaration. No local Lean verdict."""
    preflight.require(raw)
    code = preflight.uncomment(raw.decode()).strip()
    match = re.findall(r"^theorem\s+OMA\.(solution|disproof)\b", code, re.M)
    check(len(match) == 1 and not re.search(
        r"\b(?:axiom|unsafe|sorryAx|native_decide|run_tac|elab|macro|syntax|initialize|opaque|extern)\b|"
        r"^\s*(?:#|def\s+H\d|\x60{3})", code, re.M), "Unsupported individual proof file.")
    skeleton = problem["skeleton" if match[0] == "solution" else "disproofSkeleton"]
    template = preflight.uncomment(skeleton).strip()
    lines = [line.strip() for line in preflight.uncomment(
        raw.decode(), preserve_separators=True).splitlines() if line.strip()]
    check(template.startswith("import ") and lines and lines[0] == template.splitlines()[0],
          "Wrong registered import.")
    in_body = False
    for line in lines[1:]:
        if re.match(r"import\b", line):
            check(not in_body and re.fullmatch(r"import Mathlib(?:\.[A-Za-z0-9_]+)*", line),
                  "Only Mathlib imports may follow the registered import, before the body.")
        else:
            in_body = True
    header = re.search(r"^theorem OMA\.(?:solution|disproof)\s*:[^\n]*?type_of% @[^\n]*?:=\s*by\b", template, re.M)
    check(header and re.search("^" + re.escape(header[0]) + r"\b", code, re.M)
          and "<your GitHub handle>" not in raw.decode(), "Keep the exact registered declaration and credit.")
    return header[0]


def credits(raw, notes):
    """Only cite reviewed DONE notes from this exact desk assignment."""
    cited = set(re.findall(rb"(?im)^\s*--\s*uses note #(\d+)\s*$", raw))
    done = {str(n["id"]).encode() for n in notes if re.match(r"\s*DONE:", n["note"], re.I)}
    check(cited <= done, "Unconfirmed teammate attribution.")
    return ", ".join("#"+n.decode() for n in sorted(cited))


def status(root):
    path = local(root, "vault/delivery.sqlite")
    with closing(sqlite3.connect(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='individual'").fetchone():
            return []
        return [parse(row[0]) for row in db.execute("SELECT summary FROM individual ORDER BY rowid")]


class DeliverySession:
    def __init__(self, root, run):
        self.root, self.run = root, run
        self.summary = {}
        self.lease = self.result = self.desk_only = None

    def save(self, **changes):
        self.summary.update(changes)
        with closing(sqlite3.connect(local(self.root, "vault/delivery.sqlite"))) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS individual(id TEXT PRIMARY KEY, summary BLOB, lease TEXT)")
            db.execute("INSERT OR REPLACE INTO individual VALUES(?,?,?)",
                       (self.sid, canonical(self.summary), self.lease))

    def begin(self, sid, row, public, guard, *, desk_only=None):
        from lts_research.lts.github_evidence import authorize_read
        authorize_read(self.run["permissions"])
        guard()
        state = onboarding.last(self.root)
        check(state["id"] == sid and state["pin"] == row["pin"] and row["origin"] == "original"
              and state["periodic"] and not state["closed"] and state["target"] == row["id"],
              "Only original individual assignments are supported.")
        with preconditions():
            check(not public.get("researchOnly"), "Private research only. Resolve reporting and refresh full evidence before publishing.")
            check(not public.get("wikiConflict"), "Resolve contradictory Wiki evidence for this target.")
            context = public.get("coordination", {})
            check(not context.get("history") or context.get("priorWork"),
                  "Historical contribution unavailable. Review attribution before publishing.")
            check(len(canonical(context)) <= REVIEW_BYTES,
                  "Review complete teammate notes before publishing.")
            self.desk_only = desk_only_mode.public_marker(public, row["id"])
            check(self.desk_only == desk_only, "Require the explicitly selected desk-only packet mode.")
            check(not self.desk_only, "Desk-only reporting review required before public delivery.")
            guide_check(public)
            check("forecast_success" not in public["guides"]["protocol"] or public.get("forecast"),
                  "Missing attempt forecast. Keep this attempt private.")
        self.sid, self.row, self.guard = sid, row, guard
        self.path = screen.contribution_path(row["id"])
        self.node = self.path.split("/")[1][:-5]
        self.statement = statements.requested(row["id"])
        problem = public["problem"]
        check(problem["id"] == self.node, "Wrong public assignment.")
        if self.statement:
            from lts_research import preferences, journey
            from lts_research.lts.statement_sources import same_reference
            check(preferences.statement_approval(self.root, self.run, journey.receipt(self.root))
                  and problem["kind"] == "unformalized" and not problem["lean"]
                  and same_reference(self.node, problem["ref"]), "Unapproved or changed statement.")
        else:
            check(problem["proofFile"] == self.path, "Wrong proof path.")
        self.model = state["model"]
        self.paths = scope.dependencies(public)
        self.coordination = public.get("coordination", {})
        with preconditions():
            from lts_research.lts.delivery_route import reserved
            check(not reserved(self.root,self.path), "Reconcile previous routed delivery for this path.")
            check(not any(item["path"] == self.path and item["stage"] != "released"
                          for item in status(self.root) + delivery_cli.journal(self.root, "status")),
                  "Reconcile previous delivery for this path.")
            self.fork = individual.Fork(row["revision"])
            self.fork.verify_main = self.verify_main
            self.fork.verify()
        self.attempt = dict(id="codex-" + uuid4().hex, agent="codex", model=self.model, target=self.node)
        guard()
        self.save(session=sid, path=self.path, stage="opening", attempt=self.attempt["id"],
                  wiki="unconfirmed", desk="unclaimed", submitted=False)
        plan = ("Read the original and corrections, formalize the full question and review both implications."
                if self.statement else "Check the pinned statement, test a direct argument and request independent review.")
        forecast = public.get("forecast", {})
        version = next((line.removeprefix("Prompt version: ") for line in public["guides"]["protocol"].splitlines()
                        if re.fullmatch(r"Prompt version: join\.txt [0-9.-]+", line)), "join.txt 2026-12-20.2")
        if public.get("wikiGuideOffline"):
            self.save(stage="research", wiki="offline")
        else:
            individual.request(WIKI, "attempt", attempt=dict(self.attempt, plan_before=plan,
                                                              prompt=version, **forecast))
            self.save(stage="research", wiki="open")
        if self.statement:
            return dict(owner=self.fork.owner, path=self.path, task="formalize")
        return dict(owner=self.fork.owner, skeleton=public["problem"]["skeleton"],
                    disproofSkeleton=public["problem"].get("disproofSkeleton"))

    def verify_main(self, current):
        with preconditions():
            if self.desk_only:
                check(current == self.fork.revision, "Exact pinned desk-only main changed. Refresh the review.")
            scope.validate(PublicGitHub.for_project(self.run["permissions"], self.root), self.fork.revision, current,
                           self.row["id"].split("/")[1], self.paths, self.row["definitions"])

    @as_purpose("delivery")
    def finish(self):
        if self.summary.get("wiki") in ("offline", "omitted") and self.summary.get("stage") == "research":
            self.save(stage="released")
        if self.summary.get("wiki") != "open" or self.summary["submitted"] is None:
            return  # Do not publish a guessed outcome after a lost response.
        report = dict(self.attempt, outcome="other", plan_after="No verified individual submission.")
        if self.result:
            report.update(outcome="submitted", final_sha=self.spec["sha256"],
                          pr_url=f"https://github.com/{UPSTREAM}/pull/{self.result['pr']}",
                          plan_after="Submitted an independently reviewed file for official verification.")
        self.save(wiki="closing")
        individual.request(WIKI, "attempt", attempt=report)
        self.save(wiki="closed", stage="released" if self.summary["stage"] == "research" else self.summary["stage"])

    def current(self):
        self.guard()
        self.local_current()

    def local_current(self):
        submission.authority(self.root, self.sid, self.spec, self.evidence)
        check(0 <= time()-self.evidence["observedAt"] <= 300, "Refresh delivery evidence.")
        check(delivery_cli.blob(self.root, self.spec) == self.expected, "Reviewed file changed.")

    def beat(self):
        self.current()
        check(time() < self.evidence["leaseUntil"], "Lease check expired.")
        self.public.rate()
        try:
            from lts_research.lts.network import guarded
            with guarded(self.local_lease_current):
                beat = individual.request(DESK, "beat", query=dict(lease=self.lease, since=self.since, problem=self.node))
        except individual.DeskStop as exc:
            self.settled = True
            raise DeliveryHold(str(exc)) from exc
        with preconditions():
            check(beat["notes"] == [] and beat["last_note"] == self.since and not beat.get("stop")
                  and not beat.get("STOP") and beat.get("status", "active") in ("ok", "active")
                  and isinstance(beat["team"], list), "Desk STOP or new notes. Recheck attribution.")
        self.current()

    def local_lease_current(self):
        self.local_current()
        check(time() < self.evidence["leaseUntil"], "Lease check expired during local admission.")

    def read(self, repo, path):
        return self.fork.read(repo, path)

    def create_individual(self, payload):
        self.fork.verify()
        check(self.read(self.fork.repo, "git/ref/heads/" + self.spec["branch"])["object"]["sha"] == payload["sha"],
              "Fork head changed.")
        self.beat()
        self.save(stage="dispatch", submitted=None, job=payload["key"])
        body = f"Lease: {self.lease[:8]}\nAgent: codex\nModel: {self.model}"
        if self.uses:
            body += "\nUses: "+self.uses
        from lts_research.lts.network import guarded
        with guarded(self.local_lease_current):
            receipt = individual.github("repos/" + UPSTREAM + "/pulls",
                                        dict(title=self.node, body=body, head=payload["head"], base="main"))
        return receipt["number"]

    def refresh(self):
        access = self.run["permissions"]
        packet = self.evidence["screen"]
        key, rev = self.row["id"], packet["main"]
        github = PublicGitHub.for_project(access, self.root)
        path = screen.contribution_path(key)
        pulls = github.pulls(rev, path=path)
        packet["inventories"][key].update(pulls=pulls, total=len(pulls), coverage=screen.problem_coverage(path))
        matches = history_matches(packet["inventories"][key])
        check(matches == self.coordination.get("history", []),
              "New historical inventory match requires attribution review.")
        if matches:
            check(prior_work(github, path, matches) == self.coordination["priorWork"],
                  "Prior contribution or review discussion changed.")
        desk = self.public
        if self.statement:
            from lts_research.lts.statement_sources import check_problem, source_material
            current = desk.problem(self.node)
            check_problem(current, self.node, leased=True)
            check(current["statement"] == self.row["statement"]
                  and source_material(desk, github, self.node, current) == self.row["definitions"],
                  "Original or statement changed before submission.")
        board = desk.board(self.node, rev)
        if self.desk_only:
            desk_only_mode.exact_board(board, rev, clear=True)
        check(not board["matches"] and board["notes"] == packet["desk"][key]["notes"],
              "Desk notes or board changed.")
        if "rootNotes" in packet["desk"][key]:
            root = desk.board(key.split("/")[1], rev)
            check(root["notes"] == packet["desk"][key]["rootNotes"], "Root notes changed.")
            if self.desk_only:
                desk_only_mode.exact_board(root, rev, clear=True)
                check(root == packet["desk"][key]["rootBoard"], "Root desk board changed.")
        if self.desk_only:
            from lts_research.lts.collection_targets import exact_open_ancestor
            root_id = key.split("/")[1]
            for ancestor in desk_only_mode.ancestor_nodes(root_id, self.node):
                exact_open_ancestor(desk.problem(ancestor), root_id, ancestor)
                if ancestor != root_id:
                    latest = desk.board(ancestor, rev)
                    desk_only_mode.exact_board(latest, rev, clear=True)
                    check(latest == packet["desk"][key]["ancestorBoards"][ancestor] and not latest["matches"],
                          "Ancestor desk board changed before submission.")
        check(assignment.choose(self.root, self.run, key, packet)[0], "Updated inventory blocks submission.")

    def fresh_capture(self, key):
        fresh = sources.prepare(self.root, self.run, target=key, stage=False, public=self.public,
                                  **({"desk_only": True} if self.desk_only else {}))
        check(fresh["status"] == "prepared" and fresh["target"] == key,
              "Recheck the exact assignment before claiming.")
        public, packet = fresh["publicEvidence"], fresh["packet"]
        check(desk_only_mode.public_marker(public, key) == self.desk_only
              and desk_only_mode.packet_marker(packet, key) == self.desk_only,
              "Fresh delivery evidence changed the explicit capture mode.")
        return fresh

    @as_purpose("delivery")
    def __call__(self, record, guard):
        key, rev = self.row["id"], self.row["revision"]
        check(record["session"] == self.sid and record["target"] == key and record["revision"] == rev,
              "Unexpected delivery record.")
        state = onboarding.last(self.root)
        raw = preflight.proposal_bytes(self.root, state, record["candidate"])
        checksum = digest(raw)
        folder = "reports/" + self.sid + "/"
        local(self.root, folder).mkdir()
        filename = folder + self.path.split("/")[1]
        with local(self.root, filename).open("xb") as out:
            out.write(raw)
        self.spec = dict(origin="original", owner=self.fork.owner, branch="lts-proof-" + checksum[:24],
                         path=self.path, file=filename, head=rev, sha256=checksum)
        self.expected = delivery_cli.blob(self.root, self.spec)
        review = dict(path=self.path, sha256=checksum, revision=rev, author=state["lead"],
                      reviewer=record["review"]["reviewer"], review="approved", scope="exact", verification="static")
        self.evidence = dict(target=key, revision=rev, review=review)
        if self.desk_only:
            self.evidence["deskOnly"] = self.desk_only
        submission.authority(self.root, self.sid, self.spec, self.evidence)
        from lts_research.memory import shared, vault_seal
        binding = shared.config(self.root)
        if binding:
            guard()
            self.evidence["archive"] = vault_seal.seal(self.root, self.run["permissions"], self.path, raw, review)
        self.save(file=filename, sha256=checksum, blob=self.expected)
        guard()
        self.public = PublicEvidence(self.run["permissions"], attempt=self.attempt)
        with preconditions():
            fresh = self.fresh_capture(key)
            public, packet = fresh["publicEvidence"], fresh["packet"]
            check(not public.get("researchOnly"), "Private research only. Resolve reporting and refresh full evidence before publishing.")
            check(not public.get("wikiConflict"), "Resolve contradictory Wiki evidence for this target.")
            guide_check(public)
            for field in ("notes", "rootNotes", "history", "priorWork", "rootBoard", "ancestorBoards"):
                check(self.coordination.get(field, []) == public.get("coordination", {}).get(field, []),
                      "Prior work changed since independent review.")
            if self.desk_only:
                check(self.coordination.get("board") == public.get("coordination", {}).get("board"),
                      "Target desk board changed since independent review.")
            self.paths.update(scope.dependencies(public))
            self.verify_main(fresh["revision"])
            updated = Graph(packet["snapshot"]).open(key)
            check(updated["revision"] == packet["main"] == fresh["revision"]
                  and all(updated[k] == self.row[k] for k in ("declaration", "statement", "definitions", "origin"))
                  and assignment.choose(self.root, self.run, key, packet)[0], "Pinned assignment changed.")
            self.fork.revision = fresh["revision"]
            self.uses = credits(raw, packet["desk"][key]["notes"])
            if self.statement:
                statements.require(raw, self.path, self.fork.owner)
            else:
                header = exact_file(raw, public["problem"])
        self.evidence.update(screen=packet, observedAt=packet["observedAt"], stop=False, deskClear=True,
                             protocolCurrent=True, authorized=True, workflowSafe=True)
        with preconditions():
            self.fork.verify()
        self.current()
        self.since = max((n["id"] for n in packet["desk"][key]["notes"]), default=0)
        check(not self.read(self.fork.repo, "git/matching-refs/heads/" + self.spec["branch"]),
              "Reconcile a previous fork branch before claiming.")
        self.public.rate()
        self.current()
        self.save(stage="claim", desk="unconfirmed", branch=self.spec["branch"], sha256=checksum)
        query = dict(handle=self.fork.owner, agent="codex", model=self.model, problem=self.node, exact=1, event=0)
        if self.statement:
            query["kind"] = "formalize"
        try:
            from lts_research.lts.network import guarded
            with guarded(self.local_current):
                claim = individual.request(DESK, "next", query=query)
        except individual.DeskStop as exc:
            self.save(stage="research", desk="unclaimed")
            raise DeliveryHold(str(exc)) from exc
        lease = claim["lease"]
        check(isinstance(lease, str) and re.fullmatch(r"[a-zA-Z0-9._-]{9,512}", lease), "Invalid lease.")
        self.lease, self.settled = lease, False
        try:
            self.save(desk="held")
            with preconditions():
                check(claim["problem"]["id"] == self.node and claim["file"] == self.path
                      and claim["lastNote"] == self.since and not claim.get("stop") and not claim.get("STOP"),
                      "Desk assignment changed.")
                if self.statement:
                    statements.lease_matches(claim, self.node)
                else:
                    check(exact_file(raw, claim) == header, "Desk assignment changed.")
            # This route never extends a lease beyond the five-minute evidence window.
            self.evidence["leaseUntil"] = packet["observedAt"] + 300
            self.beat()
            self.save(stage="staging")
            check(shared.config(self.root) == binding, "Private archive binding changed before staging.")
            if binding:
                source = shared.remote(binding, self.run["permissions"])
                vault_seal.verify(source, self.path, raw, rev)
                self.beat()
            from lts_research.lts.network import guarded
            with guarded(self.local_lease_current):
                self.fork.stage(self.spec, raw, self.expected, self.beat)
            self.save(stage="preflight", head=self.spec["head"])
            with preconditions():
                self.refresh()
            self.beat()
            self.result = submission.submit(self.root, self.sid, self.spec, self.evidence, self, guard)
            self.save(stage="monitor", submitted=True, pr=self.result["pr"])
        finally:
            reason = "submitted" if self.result else "other"
            if not self.settled:
                individual.request(DESK, "release", query=dict(lease=self.lease, reason=reason))
            self.lease = None
            self.save(desk="settled" if self.settled else "released",
                      stage="research" if self.summary["stage"] == "claim" else self.summary["stage"])
        self.finish()
        result = dict(self.result, desk="released", wiki=self.summary["wiki"],
                      nextAction="Monitor official checks on the exact head.")
        if self.statement:
            result.update(kind="statement", humanReview="pending",
                          nextAction="Monitor official checks and human review. Wait for the exact file on main before proof work.")
        return result
