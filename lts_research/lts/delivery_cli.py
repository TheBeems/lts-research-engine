"""Private recovery journal for individual original math PRs. Never writes to GitHub."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3
from time import time
from urllib.parse import quote

from lts_research.config import ConfigError, check, fields, fingerprint, parse
from lts_research.lts.github_evidence import authorize_read, github
from lts_research.ledger import canonical, digest
from lts_research.lts.preflight import require_path
from lts_research.project import local
from lts_research.store import Store
from lts_research.lts.verification import UPSTREAM, backoff, positive


def commands(groups):
    actions = groups.add_parser("delivery").add_subparsers(dest="action", required=True)
    candidate = actions.add_parser("candidate", help="describe one independently reviewed file for the official manual route")
    candidate.add_argument("path", help="exact upstream contribution path")
    candidate.add_argument("file", help="project-local Lean file")
    candidate.add_argument("review", type=Path, help="independent exact-file review JSON")
    remote = actions.add_parser("remote-evidence", help="offline advisory one-file GitHub API evidence; not pre-push")
    remote.add_argument("packet", help="project-relative experiments/ or reports/ JSON")
    remote.add_argument("--confirmed", action="store_true", help="coordinator confirmed authenticated complete official GET observations")
    api = actions.add_parser("api-prepush", help="live authenticated API topology gate for one new Lean file")
    api.add_argument("spec", help="project-relative experiments/ or reports/ JSON")
    api.add_argument("--base", required=True, help="exact screened topic base SHA")
    api.add_argument("--target", required=True, help="exact screened root or qualified leaf")
    api.add_argument("--dependency", action="append", default=[], help="additional exact registered import path")
    for name, description in (
        ("desk-busy-first", "record actual first busy response and schedule one retry"),
        ("desk-busy-retry", "issue the one due exact named retry intent"),
        ("desk-busy", "verify actual second busy response for manual attribution, not authority"),
    ):
        busy = actions.add_parser(name, help=description)
        busy.add_argument("packet", help="project-relative exact observation JSON in experiments/ or reports/")
        busy.add_argument("--confirmed", action="store_true", help="trusted coordinator confirms actual direct official response")
        if name == "desk-busy-retry":
            busy.add_argument("--authorized", action="store_true", help="explicit user authority for the one actual desk retry")
    prep = actions.add_parser("prepare", help="verify an individual PR handoff without publishing")
    prep.add_argument("spec", type=Path)
    prep.add_argument("evidence", type=Path)
    prep.add_argument("--api-topology", action="store_true", help="use live authenticated API gate for a new addition")
    prep.add_argument("--api-dependency", action="append", default=[], help="exact supplemental registered import path")
    prep.add_argument("--desk-busy", action="store_true", help="explicit manual API handoff with verified 503 busy observation instead of a lease")
    actions.add_parser("track").add_argument("spec", type=Path)
    actions.add_parser("status")
    routing=actions.add_parser("routing", help="explicit individual GitHub-first/site fallback preference")
    routing.add_argument("mode",choices=("github-only","github-then-site"),nargs="?")
    dispatch=actions.add_parser("route-dispatch",help="one confirmed individual delivery through GitHub then authorized site")
    dispatch.add_argument("packet",help="project-relative reports/ or experiments/ evidence JSON")
    dispatch.add_argument("--confirmed",action="store_true",help="trusted coordinator confirms actual current source, duplicate and claim evidence and public authority")
    dispatch.add_argument("--ssh-public-key",type=Path,help="absolute registered public key; local ssh-agent only")
    retry=dispatch.add_mutually_exclusive_group()
    retry.add_argument("--wait",dest="wait",action="store_true",default=True,help="wait for at most one eligible provider retry after 120 seconds (default)")
    retry.add_argument("--no-wait",dest="wait",action="store_false",help="return the persisted retry time for an external scheduler")
    refresh=actions.add_parser("route-refresh",help="refresh independently verified evidence for a genuinely unsent route")
    refresh.add_argument("packet",help="project-relative current exact evidence JSON")
    refresh.add_argument("--confirmed",action="store_true",help="trusted coordinator confirms the actual complete current evidence")
    actions.add_parser("route-status")
    actions.add_parser("route-export",help="private credential-free routed delivery recovery export")
    restore=actions.add_parser("route-restore",help="restore exact private route journal after recovery")
    restore.add_argument("packet",help="project-relative exact route export JSON")
    restore.add_argument("--sha256",required=True,help="verified canonical export digest")
    reconcile=actions.add_parser("route-reconcile",help="read back an uncertain exact delivery, never resend")
    reconcile.add_argument("key")
    reconcile.add_argument("--packet",help="original PR handoff JSON for uncertain GitHub creation")
    actions.add_parser("follow-up", help="refresh due official verdicts for submitted individual PRs")
    actions.add_parser("outcomes", help="read saved verdicts offline")
    actions.add_parser("attempts", help="inspect periodic Wiki, lease and individual PR intents")
    resume = actions.add_parser("resume")
    resume.add_argument("key")


def validate(spec):
    fields(spec, ("origin", "owner", "branch", "head", "path", "file", "sha256"))
    check(spec["origin"] == "original" and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}", spec["owner"])
          and spec["owner"].lower() != UPSTREAM.split("/")[0], "Expected an original contribution fork.")
    branch = spec["branch"]
    check(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_./-]{0,149}", branch)
          and all(x and not x.startswith(".") and not x.endswith(".lock") for x in branch.split("/"))
          and ".." not in branch and not branch.endswith(".") and branch not in ("main", "master"),
          "Expected an individual topic branch.")
    check(re.fullmatch(r"[a-f0-9]{40}", spec["head"]) and re.fullmatch(r"[a-f0-9]{64}", spec["sha256"])
          and re.fullmatch(r"(proofs|reductions|statements)/[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*\.lean", spec["path"]),
          "Invalid delivery identity.")


def candidate_bytes(root, spec):
    validate(spec)
    path = local(root, spec["file"])
    check(path.name == spec["path"].split("/")[-1] and path.is_file() and path.stat().st_size <= 524288,
          "Missing or mismatched local file.")
    raw = path.read_bytes()
    check(require_path(raw, spec["path"], spec["owner"]) == spec["sha256"], "Draft changed.")
    return raw


def blob(root, spec):
    from lts_research.memory.archive_remote import blob_id
    return blob_id(candidate_bytes(root, spec))


def require_public(root):
    """Common project veto. A positive result alone cannot authorize a write."""
    from lts_research.config import policy
    check(policy(root)["publicSubmission"] and not local(root, ".lts/STOP").exists(),
          "Public submission disabled or STOP requested.")
    return True


def reviewed_bytes(path, raw, evidence, revision):
    from lts_research.memory.archive_cli import review
    review(evidence, path, raw)
    check(evidence["revision"] == revision, "Review revision changed.")


def authorize_version(root, path, raw, review, revision, target, observed, *, authorized,
                      routed=False, clock=time):
    """Common final local veto. The caller must additionally prove its live lease or attribution."""
    from lts_research.lts.delivery_route import mode, reserved
    from lts_research.lts.screen import contribution_path
    from lts_research.lts.targets import path_parts
    require_public(root)
    check(authorized is True and 0 <= clock()-observed <= 300, "Authority missing or evidence expired.")
    if routed:
        check(mode(root) == "github-then-site", "Delivery route disabled.")
    else:
        check(not reserved(root, path), "Reconcile the existing routed delivery first.")
    base = ".".join(path_parts(target)[1:])
    check(path == contribution_path(target) or
          (not target.startswith("statements/") and
           re.fullmatch("reductions/"+re.escape(base)+r"\.R[1-9][0-9]*\.lean", path)), "Wrong target path.")
    reviewed_bytes(path, raw, review, revision)


def candidate(root, path, file, review):
    """Local disclosure manifest, not a lease, observed identity or publication grant."""
    from lts_research.memory.archive_cli import review as review_exact
    from lts_research.memory.archive_remote import LEAN
    check(isinstance(path, str) and LEAN.fullmatch(path) and ".." not in path,
          "Expected one exact upstream Lean path.")
    selected = local(root, file)
    check(selected.is_file() and selected.suffix == ".lean" and
          0 < selected.stat().st_size <= 524288, "Missing or invalid reviewed file.")
    raw = selected.read_bytes()
    review_exact(review, path, raw)
    require_path(raw, path)
    return dict(status="reviewed-candidate", repository=UPSTREAM, base="main", path=path,
                sha256=review["sha256"], reviewedRevision=review["revision"],
                publicAuthorized=False, submitted=False,
                nextAction="Use the current official individual route after exact disclosure approval where required, "
                           "fresh source/duplicate checks, real attribution and lease/reporting.")


def inspect(spec, expected, prior, get):
    owner, branch, head = (spec[k] for k in ("owner", "branch", "head"))
    fork = owner + "/open-math-agents"
    url = f"pulls?state=all&head={quote(owner+':'+branch, safe='')}&per_page=2"
    hits = get(UPSTREAM, url)
    check(isinstance(hits, list), "Missing PR list.")
    if len(hits) > 1:
        return "conflict", prior["pr"]
    number = hits[0]["number"] if hits else None
    if hits:
        check(positive(number), "Invalid PR identity.")
    if prior["pr"] and number != prior["pr"]:
        return "conflict", prior["pr"]

    def remote():
        ref = get(fork, "git/ref/heads/" + branch)
        check(ref["ref"] == "refs/heads/" + branch, "Unexpected fork ref.")
        return ref["object"]["sha"]

    if not hits:
        return ("repeat-preflight" if remote() == head else "check-fork"), None
    prior["pr"] = number
    path = f"pulls/{number}"
    pr = get(UPSTREAM, path)
    if (pr["number"] != number or pr["head"]["repo"]["full_name"] != fork
            or pr["head"]["ref"] != branch or pr["base"]["repo"]["full_name"] != UPSTREAM
            or pr["base"]["ref"] != "main"):
        return "conflict", number
    check(pr["state"] in ("closed", "open"), "Unknown PR state.")
    if pr["state"] == "open" and remote() != head:
        return "check-fork", number
    if pr["head"]["sha"] != head:
        if pr["state"] == "closed":
            return "conflict", number
        return "await-sync", number
    files = get(UPSTREAM, path+"/files?per_page=2")
    if (not isinstance(files, list) or pr["changed_files"] != 1 or len(files) != 1 or files[0]["status"] != "added"
            or files[0]["filename"] != spec["path"] or files[0]["sha"] != expected):
        return "conflict", number
    again = get(UPSTREAM, path)
    if (any(again[k] != pr[k] for k in ("number", "state", "changed_files"))
            or again["head"]["sha"] != head or again["head"]["ref"] != branch
            or again["head"]["repo"]["full_name"] != fork or again["base"]["sha"] != pr["base"]["sha"]
            or again["base"]["ref"] != "main" or again["base"]["repo"]["full_name"] != UPSTREAM
            or (pr["state"] == "open" and remote() != head)):
        return "await-sync", number
    return ("monitor" if pr["state"] == "open" else "closed"), number


def journal(root, action, arg=None, *, get=None, clock=time):
    with closing(sqlite3.connect(local(root, "vault/delivery.sqlite"))) as db:
        db.execute("CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, spec BLOB, state BLOB)")
        if action == "status":
            return [parse(row[0]) for row in db.execute("SELECT state FROM jobs ORDER BY rowid")]
        if action == "track":
            blob(root, arg)
            key = fingerprint(arg)
            initial = dict(key=key, path=arg["path"], head=arg["head"], pr=None, stage="reconcile",
                           failures=0, nextRead=0, publicAuthorized=False)
            with db:
                db.execute("INSERT OR IGNORE INTO jobs VALUES(?,?,?)", (key, canonical(arg), canonical(initial)))
        else:
            check(action == "resume", "Unknown operation.")
            key = arg
        row = db.execute("SELECT spec,state FROM jobs WHERE id=?", (key,)).fetchone()
        check(row is not None, "Unknown delivery.")
        spec, state = map(parse, row)
        check(fingerprint(spec) == key, "Delivery identity changed.")
        if action == "track" or state["stage"] == "closed" or clock() < state["nextRead"]:
            return state
        expected = blob(root, spec)
        try:
            stage, number = inspect(spec, expected, state, get)
        except (ConfigError, OSError, KeyError, TypeError, IndexError, ValueError):
            stage, number = "unavailable", state["pr"]
        failures = state["failures"]+1 if stage in ("unavailable", "await-sync", "check-fork") else 0
        delay = backoff(failures-1) if failures else 0
        state.update(stage=stage, pr=number, failures=failures, nextRead=int(clock())+delay)
        with db:
            changed = db.execute("UPDATE jobs SET state=? WHERE id=? AND state=?",
                                 (canonical(state), key, row[1]))
            check(changed.rowcount == 1, "Concurrent recovery. Reload the journal.")
            # A lost POST reply can only be settled by this exact job's own readback.
            if number and stage in ("monitor", "closed") and db.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='individual'").fetchone():
                for sid, raw in db.execute("SELECT id,summary FROM individual WHERE lease IS NULL"):
                    attempt = parse(raw)
                    if attempt.get("job") == key and attempt["stage"] == "dispatch" and attempt["path"] == spec["path"]:
                        attempt.update(stage=stage, submitted=True, pr=number)
                        db.execute("UPDATE individual SET summary=? WHERE id=?", (canonical(attempt), sid))
        return state


def handoff(root, spec, evidence, get, clock=time, *, verify_main=None, api_topology=False, api_dependencies=(), desk_busy=False, route_dispatch=False):
    """Recheck the proposed file and remote branch. The lead controls public writes."""
    from lts_research.memory.shared import config
    from lts_research.lts.screen import sha
    require_public(root)
    check(not api_dependencies or api_topology, "API dependencies require the explicit API topology route.")
    check(not api_topology or verify_main is None, "Select the explicit individual API handoff, not a native transport override.")
    check(not desk_busy or api_topology and verify_main is None,
          "The documented busy exception is only for an explicit individual manual API handoff.")
    check(not (route_dispatch and desk_busy),
          "The routed GitHub/site operation requires a real lease, not busy attribution.")
    from lts_research.memory.archive_remote import blob_id
    raw = candidate_bytes(root, spec)
    expected = blob_id(raw)
    fields(evidence, ("revision", "observedAt", "target", "review", "screen",
                      "deskClear", "workflowSafe", "protocolCurrent", "authorized", "stop"),
           ("archive", "reductionInventory", "deskOnly", "leaseUntil", "deskBusy"))
    check(("deskBusy" in evidence) == desk_busy and ("leaseUntil" in evidence) != desk_busy,
          "Provide either genuine lease expiry or the explicit busy observation, never both.")
    check(not evidence["screen"].get("researchOnly"), "Private research only. Resolve reporting and refresh full evidence before publishing.")
    from lts_research.lts.desk_only_mode import packet_marker
    selected = packet_marker(evidence["screen"], evidence["target"])
    check(selected is None, "Desk-only reporting review required before public delivery.")
    check(("deskOnly" in evidence) == (selected is not None)
          and evidence.get("deskOnly") == selected,
          "Explicitly preserve the screened desk-only target in delivery evidence.")

    now = clock()
    def attribution_fresh():
        return (0 <= clock()-evidence["observedAt"] <= 300 and
                (clock() < busy["observationFreshUntil"] if desk_busy else clock() < evidence["leaseUntil"]))

    busy = None
    check(0 <= now-evidence["observedAt"] <= 300
          and (desk_busy or now < evidence["leaseUntil"]) and evidence["stop"] is False and all(evidence[k] is True for k in
          ("authorized", "protocolCurrent", "deskClear", "workflowSafe")),
          "Check authority, protocol, lease, STOP, desk and workflow triggers.")
    path = spec["path"]
    revision = sha(evidence["revision"])
    authorize_version(root, path, raw, evidence["review"], revision, evidence["target"], evidence["observedAt"],
                      authorized=evidence["authorized"], routed=route_dispatch, clock=clock)
    if verify_main:
        # Trusted periodic caller already checked the exact local review and session.
        revision = sha(evidence["screen"]["main"])
        verify_main(revision)
    archive = config(root)
    if archive:
        gate = evidence.get("archive", {})
        check(gate.get("archiveVerified") is True and gate.get("path") == path
              and gate.get("sha256") == spec["sha256"] and sha(gate.get("merge")),
              "Verify the exact private archive before delivery.")
    from lts_research.research.assignment import choose
    with Store(local(root, ".lts/settings")) as db:
        run = db.bind({})
    check(evidence["screen"]["main"] == revision, "Refresh delivery evidence.")
    decision, _ = choose(root, run, evidence["target"], evidence["screen"])
    check(decision, "Target screening blocked delivery.")
    if archive:
        from lts_research.memory import shared, vault_seal
        source = shared.remote(archive, run["permissions"])
        vault_seal.verify(source, path, raw, evidence["review"]["revision"])
    if desk_busy:
        from lts_research.lts.desk_busy import verify as verify_busy
        packet = evidence["deskBusy"]
        from lts_research.lts.api_delivery_gate import normalize_target
        check(isinstance(packet,dict) and all(packet.get(k)==spec[k] for k in ("owner","path","file","sha256"))
              and normalize_target(packet.get("target"))==normalize_target(evidence["target"])
              and packet.get("review")==evidence["review"],
              "Busy observation must bind this exact candidate, target, holder and review.")
        busy = verify_busy(root, packet, True, clock=clock)
    if not verify_main:
        from lts_research.lts.problem_inventory import history_matches
        check(not history_matches(evidence["screen"]["inventories"][evidence["target"]]),
              "Review historical contributions before handoff.")
    if path.startswith("reductions/"):
        from lts_research.lts.screen import evaluate
        from lts_research.lts.target_cli import read_snapshot
        graph, pin = read_snapshot(Path(decision["snapshot"]))
        inventory = evidence.get("reductionInventory")
        check(inventory and evaluate(graph, decision["target"], pin, inventory,
                                    strategy=run["searchStrategy"], reduction_path=path)["eligible"],
              "Supply a complete, clear scoped inventory for this exact reduction file.")
        # Historical exact-path work still requires attribution/review. A
        # narrower indexed search is not permission to overwrite a prior PR.
        if not verify_main:
            from lts_research.lts.problem_inventory import history_matches
            check(not history_matches(inventory), "Review historical contributions to this exact reduction.")
    state = journal(root, "track", spec)
    check(state["stage"] != "closed" and not state["pr"] and state["nextRead"] <= now,
          "Reconcile the existing delivery before proceeding.")
    topology=None
    if api_topology:
        from lts_research.lts.api_delivery_gate import live_gate, refresh_collisions
        topology=live_gate(root,spec,revision,evidence["target"],api_dependencies,clock=clock)
        if desk_busy:
            check(topology["holderId"]==busy["holderId"], "Busy observation and live topic holder differ.")
        if desk_busy or topology["scope"]["checkedMain"]!=revision:
            refresh_collisions(root,run["permissions"],evidence["target"],path)
            check(inspect(spec,expected,state,get)[0]=="repeat-preflight",
                  "Reconcile the exact PR or fork head after scoped screening.")
        check(clock() <= topology["expiresAt"], "API topology proof expired; repeat the exact gate.")
        current=topology["scope"]["checkedMain"]
    else:
        check(inspect(spec, expected, state, get)[0] == "repeat-preflight", "Reconcile the exact PR or fork head.")
        comparison = get(UPSTREAM, "compare/"+revision+"..."+spec["head"])
        files = comparison["files"]
        check(comparison["merge_base_commit"]["sha"] == revision and len(files) == 1
              and files[0]["filename"] == path and files[0]["status"] == "added"
              and files[0]["sha"] == expected, "Require a single exact added file on current main.")
        check(inspect(spec, expected, state, get)[0] == "repeat-preflight", "Reconcile the exact PR or fork head.")
        current = sha(get(UPSTREAM, "git/ref/heads/main")["object"]["sha"])
        if verify_main:
            verify_main(current)
    if desk_busy:
        from lts_research.lts.desk_busy import current_scope
        from lts_research.lts.public_evidence import desk_get
        current_scope(busy["target"],desk_get)
        check(clock() < topology["expiresAt"], "API topology proof expired; repeat the exact gate.")
    check((api_topology or (current == revision if selected else verify_main or current == revision))
          and require_public(root) and config(root) == archive and blob(root, spec) == expected
          and attribution_fresh(),
          "Delivery state changed. Repeat preflight.")
    if topology is not None:
        with closing(sqlite3.connect(local(root,"vault/delivery.sqlite"))) as db, db:
            updated=dict(state,apiTopology=topology)
            if desk_busy:
                updated["deskBusyAttribution"]=busy
            saved=db.execute("UPDATE jobs SET state=? WHERE id=? AND state=?",
                             (canonical(updated),state["key"],canonical(state)))
            check(saved.rowcount==1,"Delivery recovery changed during API gate.")
    return dict(publicSubmission=True, submitted=False, origin="original", batch=False, key=state["key"],
                repository=UPSTREAM, base="main", head=spec["owner"]+":"+spec["branch"],
                sha=spec["head"], path=path, sha256=spec["sha256"], action="lead-individual-pr",
                **({"apiTopology":topology} if topology is not None else {}),
                **({"deskBusyAttribution":busy,"leaseLine":"Lease: none"} if desk_busy else {}))


def execute(args):
    check(args.project, "Select a private project.")
    if args.action in ("routing","route-dispatch","route-status","route-reconcile","route-export","route-restore","route-refresh"):
        from lts_research.lts import delivery_route as route
        from lts_research.lts.remote_delivery_evidence import INPUT, bounded, MAX_PACKET
        def packet(name):
            check(INPUT.fullmatch(name),"Use a project-relative reports/ or experiments/ JSON.")
            return parse(bounded(local(args.project,name),MAX_PACKET))
        if args.action=="routing":
            return route.configure(args.project,args.mode) if args.mode else dict(mode=route.mode(args.project))
        if args.action=="route-refresh":
            return route.refresh(args.project,packet(args.packet),args.confirmed)
        if args.action=="route-export":
            data=route.export(args.project)
            return dict(export=data,sha256=digest(canonical(data)))
        if args.action=="route-restore":
            return route.restore(args.project,packet(args.packet),args.sha256)
        if args.action=="route-status":
            return dict(routes=route.export(args.project)["routes"])
        if args.action=="route-reconcile":
            return route.reconcile(args.project,args.key,packet(args.packet) if args.packet else None)
        return route.dispatch(args.project,packet(args.packet),args.confirmed,args.ssh_public_key,
                              wait=args.wait)
    if args.action == "api-prepush":
        from lts_research.lts.api_delivery_gate import live_gate
        from lts_research.lts.remote_delivery_evidence import INPUT
        from lts_research.memory.dot_vault import bounded
        check(INPUT.fullmatch(args.spec),"Use a project-relative exact spec JSON in reports/ or experiments/.")
        spec=parse(bounded(local(args.project,args.spec),131072))
        return live_gate(args.project,spec,args.base,args.target,args.dependency)
    if args.action in ("desk-busy-first","desk-busy-retry","desk-busy"):
        from lts_research.lts import desk_busy
        from lts_research.lts.remote_delivery_evidence import INPUT
        from lts_research.memory.dot_vault import bounded
        check(INPUT.fullmatch(args.packet),"Use project-relative exact packet JSON in reports/ or experiments/.")
        packet=parse(bounded(local(args.project,args.packet),262144))
        if args.action == "desk-busy-first":
            return desk_busy.start(args.project,packet,args.confirmed)
        if args.action == "desk-busy-retry":
            return desk_busy.retry(args.project,packet,args.confirmed,args.authorized)
        return desk_busy.verify(args.project,packet,args.confirmed)
    if args.action == "remote-evidence":
        from lts_research.lts.remote_delivery_evidence import execute as advisory
        return advisory(args.project,args.packet,args.confirmed)
    if args.action == "candidate":
        return candidate(args.project, args.path, args.file, parse(args.review.read_bytes()))
    def permissions():
        with Store(args.config_dir) as db:
            access = db.bind({})["permissions"]
        check(access["storage"] == "vault", "Enable private storage.")
        return access
    def read(repo, url):
        authorize_read(permissions)
        return parse(github(url, repository=repo))
    access = permissions()
    if args.action in ("follow-up", "outcomes"):
        from lts_research.lts import followup
        if args.action == "follow-up":
            followup.refresh(args.project, permissions)
        return dict(outcomes=followup.saved(args.project))
    if args.action == "attempts":
        from lts_research.lts.delivery_session import status
        return status(args.project)
    if args.action == "prepare":
        return handoff(args.project, parse(args.spec.read_bytes()), parse(args.evidence.read_bytes()), read,
                       api_topology=getattr(args,"api_topology",False),
                       api_dependencies=getattr(args,"api_dependency",()),
                       desk_busy=getattr(args,"desk_busy",False))
    if args.action == "resume":
        authorize_read(access)
    arg = parse(args.spec.read_bytes()) if args.action == "track" else getattr(args, "key", None)
    return journal(args.project, args.action, arg, get=read)
