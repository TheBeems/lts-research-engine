"""Read-only public collection and private preparation under the active profile."""
from argparse import Namespace
from lts_research.lts.network import Pool as ThreadPoolExecutor
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
import re
from time import time

from lts_research.lts import scope, intake, screen, statements, desk_only_mode, desk_scope
from lts_research.research import managed
from lts_research import onboarding, project
from lts_research.lts.collection_targets import catalogue, desk_bound_catalogue, desk_bound_extra, exact_extra_catalogue, key_for, locate, pinned_url, rank_pool, tree_rows
from lts_research.skills.subjects import SUBJECTS, contract
from lts_research.config import ConfigError, check, fingerprint
from lts_research.lts.github_evidence import authorize_read
from lts_research.ledger import digest
from lts_research.research.prepare import history
from lts_research.lts.problem_inventory import history_matches, prior_work
from lts_research.lts.public_evidence import PublicEvidence, WikiDossierIncomplete, WikiOffline
from lts_research.lts.target_cli import require_snapshot
from lts_research.lts.targets import Graph
from lts_research.memory.vault import target as vault_target
from lts_research.lts.verification import UPSTREAM

FRESH = 300
CAP = 5
UNAVAILABLE = (ConfigError, OSError, HTTPException, KeyError, TypeError, UnicodeError)


@dataclass(frozen=True)
class _Capture:
    """One pinned revision shared by the problem-specific checks."""
    pool: ThreadPoolExecutor
    public: PublicEvidence
    github: object
    revision: str
    blobs: dict
    started: float
    guides: dict
    wiki: tuple
    changed: set
    desk_only: bool = False

    def check_root(self, root):
        for path in self.changed:
            node = path.split("/")[1][:-len(".lean")]
            check(node != root and not node.startswith(root+".") and not root.startswith(node+"."),
                  "Wiki behind on this problem.")

    def require_current(self):
        if not 0 <= time()-self.started <= FRESH:
            raise scope.Refresh("Public evidence expired during capture.")

    def confirm(self, result):
        self.require_current()
        current = self.github.revision()
        drift = self.desk_only and current != self.revision
        if drift and (result.get("status") != "prepared" or not result.get("target","").startswith(("extra/","catalogue/"))
                      or not callable(getattr(self.github,"exact_comparison",None))):
            raise scope.Refresh("Exact pinned main changed during desk-only capture.")
        if current != self.revision and not hasattr(self.github, "problem_changes"):
            raise scope.Refresh("Public evidence changed during capture.")
        options = result.get("options", {"selected": result})
        needs_wiki = not self.desk_only and any(item["status"] == "prepared" and not item["publicEvidence"].get("researchOnly")
                         for item in options.values())
        try:
            wiki = self.public.revision() if self.wiki and needs_wiki else None
        except WikiOffline:
            wiki = None
        for item in options.values():
            if item["status"] != "prepared":
                continue
            context, key = item["publicEvidence"], item["target"]
            root = key.split("/")[1]
            paths = scope.dependencies(context)
            source = Graph(item["packet"]["snapshot"]).open(key)["definitions"]
            try:
                if not drift:
                    scope.validate(self.github, self.revision, current, root, paths, source)
                if wiki and not context.get("researchOnly") and wiki[0] != self.wiki[0]:
                    scope.validate(self.github, self.wiki[0], wiki[0], root, paths, source)
            except scope.Refresh as exc:
                item["rejected"].append(dict(target=key, reasons=[str(exc)]))
                item.update(status="blocked", reason=str(exc), refresh=True)
                item.pop("packet")
                item.pop("publicEvidence")
                continue
            if not self.desk_only:
                if not wiki or context.get("researchOnly"):
                    context["wikiUnavailable"] = True
                if "wiki" not in self.guides and isinstance(self.public, PublicEvidence):
                    context["wikiGuideOffline"] = True
            context["observedMain"] = current
            desk = item["packet"]["desk"][key]
            inventory = item["packet"]["inventories"][key]
            matches = history_matches(inventory)
            context["coordination"] = dict(notes=desk.get("notes", []), rootNotes=desk.get("rootNotes", []),
                                           board=desk.get("board"), active=context["problem"].get("liveAgents", 0),
                                           history=matches)
            if self.desk_only:
                context["coordination"]["rootBoard"] = desk["rootBoard"]
                context["coordination"]["ancestorBoards"] = desk["ancestorBoards"]
            if matches:
                try:
                    guard = getattr(self.github, "integrity_guard", None)
                    context["coordination"]["priorWork"] = (guard(prior_work, self.github, inventory["path"], matches)
                        if guard is not None else prior_work(self.github, inventory["path"], matches))
                except UNAVAILABLE:
                    if self.desk_only:
                        raise
                    context["coordination"]["priorWork"] = None
            if self.desk_only:
                packet=item["packet"]
                if drift:
                    # All history/coordination work above precedes the final
                    # immutable observed Q. Keep the original source P packet,
                    # time and evidence labels unchanged. No further live
                    # coordination reads after the scoped capture.
                    receipt=desk_scope.capture(self.github,self.public,self.revision,
                                               self.blobs,key,packet,context,self.started,self.require_current)
                    current=receipt["observedMain"]
                    packet["observedMain"]=current
                    context["scopeReceipt"]=packet["scopeReceipt"]=receipt
                    item["public"]["scopeReceipt"]=receipt
                context["observedMain"]=current
                check(desk_only_mode.public_marker(context,key)==key
                      and desk_only_mode.packet_marker(packet,key)==key
                      and packet["wikiAdvisory"]==context["wikiAdvisory"]
                      and packet.get("scopeReceipt")==context.get("scopeReceipt")
                      and packet["observedMain"]==context["observedMain"],
                      "Desk-only evidence mode changed.")
        self.require_current()
        getattr(self.github, "require_untainted", lambda: None)()
        return _options(**options) if "options" in result else result




def _without_wiki():
    return dict(previousAttempts={}, lemmas=[], lemmaSearchHasMore=True, wikiUnavailable=True)


def local_prior(root, run, graph, packet, key):
    args = Namespace(project=root, attempt=None, similar=None, full=False, new_evidence=None)
    current = vault_target(graph.rows[key], fingerprint(packet["snapshot"]), packet["assumptions"][key])
    return history(args, run["permissions"]["storage"], current, None)


def public_context(public, key, graph, revision, github, blobs, changed, *, title=None):
    node = ".".join(key.split("/")[1:])
    row = graph.rows[key]
    failures = {node: public.previous(node)}
    root = key.split("/")[1]
    if node != root:
        failures[root] = public.previous(root)
    name = row["declaration"].rsplit(".", 1)[-1]
    query = name if name not in ("main", "H1", "H2", "H3", "H4") else node
    if failures[node].get("coverage") == "not-indexed" and statements.requested(key):
        # Use only public desk text. Keep the missing history explicit even if a lemma matches.
        query = title or query
    ideas = public.lemmas(query)
    check(isinstance(ideas["hits"], list) and type(ideas["hasMore"]) is bool, "Invalid reusable lemma results.")
    sources = []
    hits = [h for h in ideas["hits"] if h["status"] in ("proved", "solved") and h["private"] is False]
    for hit in hits[:3]:
        evidence = public.declaration(hit["id"])
        decl = evidence.get("decl", evidence)
        check(all(decl[k] == hit[k] for k in ("name", "signature", "file", "status")),
              "Wiki lemma search and declaration disagree.")
        path = decl["file"]
        check(path not in changed, "Wiki behind on a reusable lemma.")
        if path in blobs:
            sources.append(dict(declaration=evidence, definition=github.source(revision, path),
                                evidence=pinned_url(revision, path), applicability="unreviewed"))
    return dict(previousAttempts=failures, lemmas=sources, lemmaSearchHasMore=ideas["hasMore"])


def refill(collect, root, run, *, exclude, deadline, target, stage, checkpoint, until, **options):
    """One discovery session, fresh evidence for each subsequent shortlist."""
    check(not stage and target is None, "Never replace an assignment.")
    rejected, seen = [], set(exclude)
    deadline = min(deadline, until)
    public = PublicEvidence(run["permissions"])
    public.stop_after(deadline-time())
    public.listing_cache = options.pop("listing_cache", {})
    refreshed = False
    while time() < deadline:
        checkpoint()
        public.limit(min(FRESH, deadline-time()))
        try:
            result = collect(root, run, target=None, stage=False, public=public, exclude=set(seen), **options)
        except scope.Refresh as exc:
            if refreshed:
                return dict(status="blocked", target=None, reason=str(exc), rejected=rejected)
            refreshed = True
            continue
        if result["status"] == "explore":
            return result
        if result["status"] != "blocked":
            for item in result.get("options", {"selected": result}).values():
                item["rejected"] = rejected + item["rejected"]
            return result
        if result.get("refresh") and not refreshed:
            refreshed = True
            continue
        more = [r for r in result.get("rejected", []) if r.get("target") and r["target"] not in seen]
        if not more:
            return dict(result, rejected=rejected + result.get("rejected", []))
        rejected.extend(more)
        seen.update(r["target"] for r in more)
        refreshed = False
    return dict(status="blocked", target=None, reason="Time limit reached.", rejected=rejected)


def prepare(root, run, *, target=None, subject="math", stage=True, public=None, github=None, origin="original",
            exclude=(), mixed=False, discovery_seconds=FRESH, agent_first=False, desk_only=False):
    """Build a pinned packet. For an open managed session pass stage=False."""
    check(subject in SUBJECTS, "Unknown preparation subject.")
    marker = desk_only_mode.selection(desk_only, target, subject=subject, origin=origin,
                                      discovery=mixed or agent_first or bool(exclude))
    root = project.project_root(Path(root))
    if marker:
        check(not project.local(root, ".lts/STOP").exists(), "STOP prevents desk-only preparation.")
    access = run["permissions"]
    public = PublicEvidence(access) if public is None else public
    if stage:
        onboarding.require_closed(root)
    if subject != "math":
        guides = public.guides(subject)
        return dict(status="subject-handoff", subject=subject, target=target,
                    contract=contract(subject),
                    contractDigest=digest(guides["contract"].encode()),
                    firstQuestion="What is new compared with the strongest prior result for the exact subject ID?")
    check(origin in ("original", "wiki-frontier", "wiki-reuse"), "Unresolved contribution provenance.")
    if origin != "original" or run["searchStrategy"] == "reuse-close" and target is None:
        return dict(status="held", target=target, origin=origin if origin != "original" else "wiki-reuse")
    require_snapshot(access, "scout")
    if agent_first:
        from lts_research.research.exploration import shortlist
        check(not stage and target is None and run["searchStrategy"] in ("one-proof-away", "quick-wins"),
              "Agent discovery needs unassigned automatic work.")
        return shortlist(root, run, public, exclude, mixed, discovery_seconds)
    authorize_read(access)
    check(not mixed or (not stage and target is None and run["searchStrategy"] in ("one-proof-away", "quick-wins")),
          "Mixed discovery needs an unassigned periodic mathematics round.")
    guides = public.guides(subject, desk_only=True) if marker else public.guides(subject)
    if marker:
        # Explicit desk-only preparation is not a changed-guide fallback.
        from lts_research.research.automatic import desk_only_guide_check
        desk_only_guide_check(guides)
    listing_issue = None
    if mixed or statements.requested(target):
        from lts_research.lts.statement_sources import listing, rank_statements
        check(not stage, "Use start --auto for a statement round.")
        # Ranking is advisory. Pin the short-lived inventory only after paging the catalogue.
        if isinstance(public, PublicEvidence):
            public.limit(min(FRESH, discovery_seconds))
        try:
            if mixed or target == statements.DISCOVER:
                if mixed and isinstance(public, PublicEvidence):
                    if not hasattr(public, "statement_ranking"):
                        public.statement_ranking = listing(public, ())
                    ranked = [row for row in public.statement_ranking if "statements/"+row[2] not in exclude]
                else:
                    ranked = listing(public, exclude)
            else:
                names = [statements.node(target)]
        except UNAVAILABLE as exc:
            if not mixed:
                raise
            ranked = []
            listing_issue = str(exc) if isinstance(exc, ConfigError) else "Statement listing unavailable."
    if github is None:
        from lts_research.lts.public_github import PublicGitHub
        github = PublicGitHub.for_project(access, root)
    started = time()
    if isinstance(public, PublicEvidence):
        public.limit(FRESH)
    with ThreadPoolExecutor(max_workers=4) as pool:
        wiki_pin = None if marker else pool.submit(public.revision)
        revision = screen.sha(github.revision())
        if mixed or target == statements.DISCOVER:
            rotate = mixed and run["searchStrategy"] == "quick-wins"
            names = rank_statements(ranked, revision if rotate else None)
        blobs = github.tree(revision)
        try:
            wiki = wiki_pin.result() if wiki_pin is not None else None
        except WikiOffline:
            wiki = None
        try:
            changed = set() if not wiki or wiki[0] == revision else github.problem_changes(wiki[0], revision)
        except ConfigError:
            # Scope incompatibility may disqualify Wiki as before, but terminal
            # connector/integrity failure may not become an optional-Wiki downgrade.
            getattr(github, "require_untainted", lambda: None)()
            # Never mix unverifiable Wiki declarations with current sources.
            wiki, changed = None, set()
        check(changed <= blobs.keys(), "Wiki comparison disagrees with pinned tree.")
        capture = _Capture(pool, public, github, revision, blobs, started, guides, wiki, changed, bool(marker))
        if statements.requested(target):
            result = _statement(capture, names, target)
        else:
            limit = CAP - min(2, len(names)) if mixed else CAP
            proof = _proof(capture, root, run, target, exclude, limit, mixed)
            if mixed:
                used = len(proof["rejected"]) + int(proof["status"] == "prepared")
                statement = _statement(capture, names, statements.DISCOVER, limit=CAP-used, mixed=True)
                if listing_issue:
                    statement["reason"] = listing_issue
                result = _options(proof, statement)
            else:
                result = proof
        result = capture.confirm(result)
    getattr(github, "require_untainted", lambda: None)()
    if stage and result["status"] == "prepared":
        if marker:
            check(not project.local(root, ".lts/STOP").exists(), "STOP prevents desk-only staging.")
        onboarding.require_closed(root)
        result["public"]["evidence"] = managed.save_input(root, "public", result.pop("publicEvidence"))
        intake.write(root, result.pop("packet"))
    return result


def _statement(capture, names, target, limit=CAP, mixed=False):
    from lts_research.lts.statement_sources import collect
    public, github, revision, blobs = capture.public, capture.github, capture.revision, capture.blobs
    candidate, rejected, size = collect(public, github, names, revision, blobs, capture.started,
                                        check_root=capture.check_root, limit=limit)
    if not candidate:
        return dict(status="blocked", target=target, revision=revision, rejected=rejected, pool=size,
                    reason="No eligible unformalized question with complete source evidence.")
    key, graph, packet, problem, brief = candidate
    try:
        context = (public_context(public, key, graph, revision, github, blobs, capture.changed, title=problem["title"])
                   if capture.wiki else _without_wiki())
    except WikiOffline:
        context = _without_wiki()
    except UNAVAILABLE:
        if not mixed:
            raise
        return dict(status="blocked", target=key, revision=revision, rejected=rejected,
                    reason="Statement history or lemma evidence unavailable.")
    return dict(status="prepared", target=key, revision=revision, pin=graph.rows[key]["pin"],
                rejected=rejected, pool=size, obligations=[], packet=packet,
                firstQuestion="What exactly does the original ask, including its corrections and edge cases?",
                publicEvidence=dict(context, problem=problem, brief=brief, guides=capture.guides, wiki=capture.wiki))


def _options(proof, statement):
    options = {"proof": proof, "statement": statement}
    available = {kind: item for kind, item in options.items() if item["status"] == "prepared"}
    if len(available) == 2:
        return dict(status="choice", options=available)
    rejected = proof["rejected"] + statement["rejected"]
    if not available:
        return dict(status="blocked", target=None, rejected=rejected, revision=proof["revision"],
                    refresh=any(item.get("refresh") for item in options.values()),
                    reason=proof["reason"] + " " + statement["reason"])
    kind, item = next(iter(available.items()))
    other = statement if kind == "proof" else proof
    return dict(item, rejected=rejected, selection=dict(kind=kind, reason=other["reason"],
                                                       candidates={kind: item["target"]}))


def _proof(capture, root, run, target, exclude, limit, mixed):
    public, github, revision, blobs = capture.public, capture.github, capture.revision, capture.blobs
    pool, started, guides, wiki = capture.pool, capture.started, capture.guides, capture.wiki
    if target and target.startswith("extra/"):
        known, extras, fc_commit = exact_extra_catalogue(target, revision, blobs)
    else:
        known, extras, fc_commit = catalogue(github, revision, blobs)
    # Every Quick Wins catalogue candidate outranks every atlas leaf. Avoid paging
    # the lower tier only when it cannot affect any of the available screening slots.
    leading = []
    if not target and run["searchStrategy"] == "quick-wins":
        leading = [(r, n) for r, n in rank_pool(run, [], known, blobs, extras)
                   if key_for(r, n, known) not in exclude]
    catalogue_only = len(leading) >= limit
    try:
        atlas = [] if target or catalogue_only or not wiki else public.atlas()
    except WikiOffline:
        atlas = []
    except UNAVAILABLE:
        if not mixed:
            raise
        return dict(status="blocked", target=None, revision=revision, rejected=[], reason="Proof atlas unavailable.")
    if target:
        ranked = [locate(target, known, extras)]
    elif catalogue_only:
        ranked = leading
    else:
        ranked = [(r, n) for r, n in rank_pool(run, atlas, known, blobs, extras)
                  if key_for(r, n, known) not in exclude]
    if not ranked:
        return dict(status="blocked", target=None, revision=revision, rejected=[], reason="No eligible proof candidates.")
    rows, assumptions, frontiers, details, records, rejected = {}, {}, {}, {}, {}, []
    selected = None
    desk_only, desk_bindings = set(), {}
    order = [key_for(r, n, known) for r, n in ranked[:limit]]
    atlas_nodes = {item["node"] for item in atlas}
    for (root_id, node), key in zip(ranked[:limit], order):
        exact_catalogue = target == key and key.startswith("catalogue/") and node != root_id
        stale = None
        try:
            capture.check_root(root_id)
        except ConfigError as exc:
            stale = str(exc)
            if not exact_catalogue:
                rejected.append(dict(target=key, reasons=[stale]))
                continue
        try:
            if root_id not in frontiers and capture.desk_only:
                check(key == target and node != root_id, "Desk-only requires the pinned exact leaf.")
                details[key] = public.problem(node)
                if key.startswith("extra/"):
                    additions, scopes, desk_bindings[key] = desk_bound_extra(
                        github, revision, blobs, known, root_id, node, details[key], public=public)
                else:
                    check(exact_catalogue, "Desk-only requires an exact catalogue leaf.")
                    additions, scopes, desk_bindings[key] = desk_bound_catalogue(
                        github, revision, blobs, known, root_id, node, details[key], public, fc_commit)
                check(key in additions and not additions[key]["children"], "Desk-only target is not an exact leaf.")
                desk_only.add(root_id)
                frontiers[root_id] = {"leaves": []}  # No Wiki claim is inferred.
                rows.update(additions)
                assumptions.update(scopes)
            elif root_id not in frontiers:
                leaves = None
                try:
                    if not wiki or stale:
                        raise WikiOffline("Missing or stale Wiki revision.")
                    dossier = pool.submit(public.dossier, root_id)
                    frontier = pool.submit(public.frontier, root_id)
                    unavailable = None
                    try:
                        leaves = frontier.result()
                    except (WikiOffline, OSError) as exc:
                        unavailable = exc
                    try:
                        files = dossier.result()
                    except (WikiOffline, OSError) as exc:
                        unavailable = exc
                    if unavailable is not None:
                        raise unavailable
                except (WikiOffline, OSError) as exc:
                    if isinstance(exc, WikiDossierIncomplete) and not exact_catalogue:
                        raise ConfigError(str(exc)) from exc
                    # tree_rows still verifies the *complete* pinned tree. Only a
                    # simple catalogue root can be reconstructed without Wiki declarations.
                    desk_only.add(root_id)
                    if target and target.startswith("extra/") and root_id not in known.index and node != root_id:
                        details[key] = public.problem(node)
                        additions, scopes, desk_bindings[key] = desk_bound_extra(
                            github, revision, blobs, known, root_id, node, details[key])
                        leaves = dict(leaves=[])  # No Wiki claims are inferred.
                    elif exact_catalogue:
                        try:
                            if leaves is not None:
                                check(not leaves["settled"] and not leaves["disproved"],
                                      "Live Wiki frontier marks the problem closed.")
                            details[key] = public.problem(node)
                            additions, scopes, desk_bindings[key] = desk_bound_catalogue(
                                github, revision, blobs, known, root_id, node, details[key], public, fc_commit)
                        except UNAVAILABLE as exc:
                            rejected.append(dict(target=key, reasons=[r for r in (stale, str(exc)) if r]))
                            continue
                        # Retain affirmative coordination evidence from a
                        # successful frontier even when the dossier is absent.
                        if leaves is None:
                            leaves = dict(leaves=[])
                    elif root_id in known.index and node == root_id:
                        files = dict(files=[], decls=[])
                        leaves = dict(settled=False, disproved=False, leaves=[])
                    else:
                        raise
                if key not in desk_bindings:
                    additions, scopes = tree_rows(github, revision, blobs, known, root_id, files,
                                                  leaves, fc_commit, atlas_nodes)
                frontiers[root_id] = leaves
                rows.update(additions)
                assumptions.update(scopes)
            check(key in rows, "Exact declaration absent from pinned source.")
            board = pool.submit(public.board, node, revision)
            problem = pool.submit(public.problem, node) if key not in desk_bindings else None
            root_board = pool.submit(public.board, root_id, revision) if root_id != node else None
            desk = board.result()
            if capture.desk_only:
                desk_only_mode.exact_board(desk, revision)
            if problem is not None:
                details[key] = problem.result()
            check(details[key]["id"] == node and details[key]["proofFile"] == screen.proof_path(key)
                  and type(details[key]["liveAgents"]) is int and details[key]["liveAgents"] >= 0,
                  "Desk problem and proof path disagree.")
            if (details[key]["solution"] is not None or any(details[key].get(field) for field in
                    ("pending", "solved", "refuted", "flagged", "misstated", "editorialHold", "blocked", "claimed", "liveAgents"))):
                desk["matches"].append({"source": "live problem state"})
            if root_board:
                original = root_board.result()
                if capture.desk_only:
                    desk_only_mode.exact_board(original, revision)
                    # Every affirmative STOP on the root is significant even
                    # when its note does not name the exact child.
                    desk["matches"].extend(original["matches"])
                    desk["rootBoard"] = original
                # Record all ancestor notes. An unrelated completed subgoal is not a duplicate.
                named = re.compile(r"(?<![\w.-])" + re.escape(node) + r"(?![\w.-])")
                desk["matches"].extend(match for match in original["matches"]
                                       if "note" in match and named.search(match["note"]))
                desk["rootNotes"] = original["notes"]
            if capture.desk_only:
                # No unrecorded intermediate ancestor board can substitute
                # for the missing Wiki frontier. Capture every ancestor's STOP
                # and exact notes, without inferring a negative Wiki result.
                ancestors = desk_only_mode.ancestor_nodes(root_id, node)
                desk["ancestorBoards"] = {}
                for ancestor in ancestors[1:]:
                    prior = public.board(ancestor, revision)
                    desk_only_mode.exact_board(prior, revision)
                    desk["matches"].extend(prior["matches"])
                    desk["ancestorBoards"][ancestor] = prior
            active = [leaf["node"] for leaf in frontiers[root_id]["leaves"]
                      if leaf["node"] == node and leaf["claim"]]
            desk["matches"].extend(active)
        except UNAVAILABLE as exc:
            if target:
                raise
            capture.require_current()
            reason = str(exc) if isinstance(exc, ConfigError) else "Problem evidence unavailable."
            rejected.append(dict(target=key, reasons=[reason]))
            continue
        path = screen.proof_path(key)
        try:
            inventory = github.pulls(revision, path=path)
        except UNAVAILABLE as exc:
            # A per-ID search can fail without invalidating the other candidates.
            # Never create an empty inventory for that ID or continue on a stale capture.
            capture.require_current()
            reason = str(exc) if isinstance(exc, ConfigError) else "Problem PR search unavailable."
            rejected.append(dict(target=key, reasons=[reason]))
            continue
        records[key] = dict(revision=revision, repository=UPSTREAM, mainPresent=path in blobs,
                            coverage=screen.problem_coverage(path),
                            total=len(inventory), pulls=inventory, desk=desk, assumptions=assumptions[key])
        packet = intake.assemble(revision, {1: list(rows.values())}, 1, records, started)
        graph, pin = Graph(packet["snapshot"]), fingerprint(packet["snapshot"])
        result = screen.evaluate(graph, key, pin, packet["inventories"][key], strategy=run["searchStrategy"])
        reasons = result["reasons"] + (["not-open"] if rows[key]["status"] != "open" else [])
        if desk["matches"]:
            reasons.append("desk-review-required")
        if reasons:
            rejected.append(dict(target=key, reasons=sorted(set(reasons))))
            continue
        selected = key
        break
    if not selected:
        return dict(status="blocked", target=target, revision=revision, rejected=rejected, pool=len(ranked),
                    reason="No screened proof candidate was eligible.")
    try:
        context = (desk_only_mode.advisory(public, selected, guides) if capture.desk_only else
                   _without_wiki() if selected.split("/")[1] in desk_only else
                   public_context(public, selected, graph, revision, github, blobs, capture.changed))
    except WikiOffline:
        context = _without_wiki()
    except UNAVAILABLE:
        if not mixed:
            raise
        reason = "Proof history or lemma evidence unavailable."
        rejected.append(dict(target=selected, reasons=[reason]))
        return dict(status="blocked", target=selected, revision=revision, rejected=rejected, reason=reason)
    context["problem"] = details[selected]
    if selected in desk_bindings:
        context["declarationBinding"] = desk_bindings[selected]
        if desk_bindings[selected].get("researchOnly"):
            context["researchOnly"] = packet["researchOnly"] = True
            wiki = None
    if capture.desk_only:
        packet.update(deskOnly=selected, observedMain=revision, researchOnly=True, protocolReporting="review-required",
                      wikiAdvisory=context["wikiAdvisory"])
        desk_only_mode.packet_marker(packet, selected)
    packet["candidateOrder"] = list(records)
    packet["poolSize"] = len(ranked)
    prior = local_prior(root, run, graph, packet, selected)
    obligations = managed.tree_test(graph, selected)
    result = dict(status="prepared", target=selected, revision=revision, pin=graph.rows[selected]["pin"],
                  rejected=rejected, pool=len(ranked), catalogueOnly=catalogue_only,
                  obligations=obligations["unresolved"],
                  firstQuestion=obligations["nextTest"], prior=prior,
                  guides={k: digest(v.encode()) for k, v in guides.items()},
                  public=dict(priorAttemptCoverage={key: item["coverage"]
                                                    for key, item in context["previousAttempts"].items()},
                              lemmaCount=None if capture.desk_only else len(context["lemmas"]),
                              **({"wikiUnpinned": True, "wikiAdvisory": context["wikiAdvisory"],
                                  "researchOnly": True, "protocolReporting": "review-required"} if capture.desk_only else {})))
    result.update(packet=packet, publicEvidence=dict(context, guides=guides, wiki=wiki))
    if capture.desk_only:
        result["deskOnly"] = selected
    return result


def commands(groups):
    cmd = groups.add_parser("prepare", help="collect pinned public research evidence without starting a session")
    choice = cmd.add_mutually_exclusive_group()
    choice.add_argument("--target", help="exact upstream ID or target path")
    choice.add_argument("--from-queue", action="store_true", help="recheck the short live-discovered list first")
    cmd.add_argument("--desk-only", action="store_true",
                     help="explicit exact registered leaf; unpinned Wiki advisory, private research while reporting is reviewed")
    cmd.add_argument("--github-connector", help="private workspace mailbox for the Dot GitHub connector")
    cmd.add_argument("--git-source-cache", action="store_true",
                     help="fetch the connector-pinned public revision with Git, without checkout")
    cmd.add_argument("--compare-source-cache", action="store_true",
                     help="reconstruct an exact public tree through bounded authenticated connector comparisons")
    cmd.add_argument("--connector-check-prs", action="store_true",
                     help="verify matching PR identities and all changed paths only; do not stage")
    cmd.add_argument("--subject", choices=SUBJECTS)
    cmd.add_argument("--origin", choices=("original", "wiki-frontier", "wiki-reuse"), default="original",
                     help="provenance of an assigned target")


def execute(args):
    from lts_research.guided import subject_for
    from lts_research.store import Store

    check(args.config_dir is None, "Use a private project instead of global settings.")
    check(args.target or args.origin == "original", "Specify the exact Wiki assignment.")
    desk_only = getattr(args, "desk_only", False)
    subject = subject_for(args.subject, args.target)
    desk_only_mode.selection(desk_only, args.target, subject=subject, origin=args.origin,
                             discovery=args.from_queue or getattr(args, "connector_check_prs", False))
    root = project.project_root(args.project or Path.cwd())
    with Store(project.settings(root)) as db:
        run = db.bind({})
    github = None
    use_git_cache = getattr(args, "git_source_cache", False)
    use_compare_cache = getattr(args, "compare_source_cache", False)
    check(not use_compare_cache or (getattr(args, "github_connector", None) and not use_git_cache
          and not getattr(args, "connector_check_prs", False)), "Choose one exact connector source route.")
    check(not use_git_cache or (getattr(args, "github_connector", None)
          and not getattr(args, "connector_check_prs", False)), "Choose connector preparation for the Git source cache.")
    if getattr(args, "github_connector", None):
        from lts_research.lts.dot_github import client
        check(args.subject in (None, "math") and args.origin == "original" and (args.target or args.from_queue),
              "Select an original mathematics target or an existing shortlist.")
        check(re.fullmatch(r"workspace/github-connector-[a-z0-9]{8,40}", args.github_connector),
              "Select a new private connector mailbox inside the project workspace.")
        github = client(root, run["permissions"], project.local(root, args.github_connector),
                        use_git_cache=use_git_cache, use_compare_cache=use_compare_cache)
    if getattr(args, "connector_check_prs", False):
        from lts_research.lts.problem_inventory import coverage, scoped_pairs
        check(github is not None and args.target and not args.from_queue,
              "Use an exact proof path and the active GitHub connector.")
        path = "proofs/" + args.target + ".lean"
        scope = coverage(path)
        before = github.revision()
        pairs = scoped_pairs(github, path)
        after = github.revision()
        return dict(status="inspected", revision=before, observedRevision=after, stableMain=before == after,
                    advisoryOnly=True, coverage=scope, inspected=[dict(number=r["number"], state=r["state"],
                    files=len(files), matches=any(path in (f["filename"], f.get("previous_filename")) for f in files))
                    for r, files in pairs], evidenceStaged=False)
    transport = {"github": github} if github is not None else {}
    if args.from_queue:
        from lts_research.research.work_queue import next_candidate
        check(args.origin == "original" and args.subject in (None, "math"), "Use the queue for mathematics only.")
        onboarding.require_closed(root)
        public = PublicEvidence(run["permissions"])
        choice = next_candidate(root, public)
        if choice["status"] != "candidate":
            return dict(status="blocked", reason="No available shortlisted candidate.", queue=choice)
        return prepare(root, run, target=choice["candidate"]["id"], public=public, **transport)
    return prepare(root, run, target=args.target, subject=subject, origin=args.origin, desk_only=desk_only, **transport)
