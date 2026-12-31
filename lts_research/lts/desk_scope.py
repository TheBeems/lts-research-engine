"""Explicit research-only historical-source relevance check.

No new source route, publication or claim authority. The P packet stays
unchanged. Exact connector trees establish relevance at observed Q and one
bounded fresh coordination recheck precedes final observed Q. A later advance is
not represented as current. Never reset the original capture deadline.
"""
import re
from time import time

from lts_research.config import check, fields, fingerprint
from lts_research.ledger import canonical
from lts_research.lts.screen import sha, proof_path
from lts_research.lts.scope import Refresh, relevant
from lts_research.lts.targets import Graph
from lts_research.lts.collection_targets import registered_module, registered_modules, exact_open_ancestor
from lts_research.lts import desk_only_mode


def root_inventory(blobs, root):
    return {name: blob for name, blob in blobs.items() if
            name == f"proofs/{root}.lean" or name.startswith("proofs/"+root+".")
            or name.startswith("reductions/"+root+".") or name == f"statements/{root}.lean"
            or name.startswith("statements/"+root+".")}


def _same(condition, message):
    if not condition:
        raise Refresh(message)


def scopes(github,pinned,current,blobs,binding,key,definitions):
    """Exact authenticated forward trees only. No generic compare fallback."""
    _same(key.startswith(("extra/","catalogue/")) and callable(getattr(github,"exact_comparison",None)),
          "Moving main requires the exact connector comparison and an exact registered leaf.")
    root=key.split("/")[1]
    extra=key.startswith("extra/")
    _same(binding.get("scope")==("complete-extra-lineage" if extra else "exact-catalogue-lineage")
          and binding.get("revision")==pinned and binding.get("scopeComplete") is True,
          "Missing complete pinned registered dependency closure.")
    old_root=root_inventory(blobs,root)
    # Old binding includes reductions/proofs; statements are bound among the
    # exact transitive dependencies. Compare all root files at Q as well.
    declared=binding.get("rootInventory")
    deps=binding.get("dependencies")
    _same(isinstance(declared,dict) and declared=={p:h for p,h in old_root.items() if not p.startswith("statements/")}
          and isinstance(deps,dict) and 0<len(deps)<=48
          and binding.get("path") in deps and all(blobs.get(p)==h for p,h in deps.items()),
          "Incomplete or mixed pinned root/dependency inventory.")
    if extra:
        _same(f"statements/{root}.lean" in deps,"Missing pinned extra root statement.")
    else:
        included,omitted=binding.get("included"),binding.get("omitted")
        _same(isinstance(included,list) and isinstance(omitted,list) and
              all(isinstance(p,str) for p in included+omitted)
              and 0<len(included)<=24 and len(set(included+omitted))==len(included+omitted)
              and set(included+omitted)=={p for p in declared if p.startswith("reductions/")}
              and set(included)<=deps.keys() and binding["path"] in included
              and binding.get("researchOnly") is True
              and binding.get("catalogueBlob")==blobs.get("data/catalog.json")
              and isinstance(binding.get("catalogueBlob"),str)
              and sha(binding["catalogueBlob"])==binding["catalogueBlob"]
              and isinstance(binding.get("catalogueRevision"),str)
              and sha(binding["catalogueRevision"])==binding["catalogueRevision"],
              "Incomplete exact catalogue/FC lineage binding.")
    # problem_changes uses the already selected exact connector's complete
    # mode/tree comparison, verifies forward ancestry and rejects renames,
    # removals, nonregular/mode changes and non-problem shared paths.
    changed=github.problem_changes(pinned,current)
    after=github.tree(current)
    actual={p for p in blobs.keys()|after.keys() if blobs.get(p)!=after.get(p)}
    docs={p for p in actual if p=="README.md" or re.fullmatch(r"docs/[\w./-]+\.md",p) and ".." not in p}
    _same(isinstance(changed,set) and changed==actual-docs,
          "Exact changed paths disagree with complete verified trees.")
    _same(not docs,"Shared documentation changed during scoped capture.")
    _same(all(re.fullmatch(r"(proofs|statements|reductions)/[A-Za-z0-9_][A-Za-z0-9_.-]*\.lean",p)
              and p in after and not relevant(p,root,deps,definitions) for p in changed),
          "Changed problem, dependency or shared path.")
    _same(root_inventory(after,root)==old_root and all(after.get(p)==h for p,h in deps.items()),
          "Root lineage or dependency bytes changed.")
    if not extra:
        _same(after.get("data/catalog.json")==binding["catalogueBlob"],
              "Catalogue blob/FC binding changed.")
    _same(proof_path(key) not in after and all(f"proofs/{n}.lean" not in after
          for n in desk_only_mode.ancestor_nodes(root,".".join(key.split("/")[1:]))),
          "Target or ancestor proof appeared.")
    # Recompute the exact existing Lean module normalization at both pins.
    # A new dash/underscore alias can change resolution even while the old
    # dependency blob is untouched; conservatively require unique aliases.
    old_modules,new_modules=registered_modules(blobs),registered_modules(after)
    aliases={}
    for path in deps:
        module=registered_module(path)
        _same(module is not None and old_modules.get(module)==[path] and new_modules.get(module)==[path],
              "Registered dependency alias changed or became ambiguous.")
        aliases[module]=path
    return dict(rootDigest=fingerprint(declared),dependencyDigest=fingerprint(deps),bindingDigest=fingerprint(binding),
                aliasDigest=fingerprint(aliases),changedDigest=fingerprint(sorted(actual)),changedCount=len(actual))


def coordination(public,github,pinned,key,packet,context):
    root=key.split("/")[1]
    node=".".join(key.split("/")[1:])
    previous=context["problem"]
    latest=public.problem(node)
    # Only status/registration/skeleton facts relevant to this assignment;
    # unrelated live counters must not substitute for these fields.
    relevant=("id","kind","parent","reduction","module","proofFile","lean","statement",
              "solution","liveAgents","solved","refuted","blocked","pending","flagged",
              "stepsTotal","steps","steps_next",
              "misstated","editorialHold","claimed","skeleton","disproofSkeleton")
    _same(isinstance(latest,dict) and canonical({k:previous[k] for k in relevant if k in previous})
          ==canonical({k:latest[k] for k in relevant if k in latest}),
          "Exact desk assignment or live status changed.")
    _same("solution" in latest and latest["solution"] is None and type(latest.get("liveAgents")) is int
          and latest["liveAgents"]==0 and all(latest.get(k) is False for k in ("solved","refuted","blocked"))
          and all(k not in latest or latest[k] is False
                  for k in ("pending","flagged","misstated","editorialHold","claimed")),
          "Live target is no longer clear.")
    steps=("stepsTotal","steps","steps_next")
    _same(not any(k in latest for k in steps) or
          all(k in latest for k in steps) and type(latest["stepsTotal"]) is int
          and latest["stepsTotal"]==0 and isinstance(latest["steps"],list)
          and latest["steps"]==[] and latest["steps_next"] is None,
          "Live target no longer has exact leaf status.")
    desk=packet["desk"][key]
    target_board=public.board(node,pinned)
    desk_only_mode.exact_board(target_board,pinned,clear=True)
    board_fields=("revision","complete","matches","notes","board")
    _same(canonical({k:target_board[k] for k in board_fields if k in target_board})
          ==canonical({k:desk[k] for k in board_fields if k in desk}),"Target desk board changed.")
    for ancestor in desk_only_mode.ancestor_nodes(root,node):
        exact_open_ancestor(public.problem(ancestor),root,ancestor)
        latest_board=public.board(ancestor,pinned)
        desk_only_mode.exact_board(latest_board,pinned,clear=True)
        old=desk["rootBoard"] if ancestor==root else desk["ancestorBoards"][ancestor]
        _same(canonical(latest_board)==canonical(old),"Ancestor desk board changed.")
    coordination_at=time()
    inventory=packet["inventories"][key]
    _same(inventory["mainPresent"] is False and canonical(github.pulls(pinned,path=proof_path(key)))==canonical(inventory["pulls"]),
          "Exact target PR inventory changed.")
    return coordination_at,time()


def guide_identity(guides, *, reviewed=False):
    from lts_research.lts.delivery_session import desk_only_guide_check, guide_digest
    check(isinstance(guides,dict) and set(guides) in ({'protocol'},{'protocol','wiki'})
          and all(isinstance(body,str) for body in guides.values()),
          'Invalid scoped guide identity.')
    if reviewed:desk_only_guide_check(guides)
    return {name:dict(digest=guide_digest(name,body,updated_catalogue=name=="protocol"),
                      prompt=[line for line in body.splitlines() if line.startswith("Prompt version:")])
            for name,body in guides.items()}


def capture(github,public,pinned,blobs,key,packet,context,started,require_current):
    check(packet["researchOnly"] is True and packet["deskOnly"]==key,
          "Scoped capture is private research only.")
    require_current()
    _same(key.startswith(("extra/","catalogue/")) and callable(getattr(github,"exact_comparison",None)),
          "Moving main requires exact connector comparison and an exact registered leaf.")
    # Recheck the same official guide route before current coordination;
    # only already-reviewed dynamic catalogue counts may differ. A genuine
    # availability/semantic/prompt change is a stop, not a downgrade.
    expected_guides=guide_identity(context["guides"],reviewed=True)
    _same(guide_identity(public.guides("math",desk_only=True),reviewed=True)==expected_guides,
          "Guide identity changed during scoped capture.")
    require_current()
    coord,inventory=coordination(public,github,pinned,key,packet,context)
    require_current()
    # Observe the final immutable Q *after* coordination and duplicate reads.
    # Verification may take time, but it checks exact pinned P -> Q, not a
    # claim of a globally stable tip or a new freshness window.
    current=github.revision()
    observed=time()
    _same(current!=pinned,"Main rolled back during scoped capture.")
    definitions=Graph(packet["snapshot"]).open(key)["definitions"]
    result=scopes(github,pinned,current,blobs,context["declarationBinding"],key,definitions)
    require_current()
    checked=time()
    receipt=dict(version=1,target=key,pinnedMain=pinned,observedMain=current,
                 startedAt=started,coordinationAt=coord,inventoryAt=inventory,observedAt=observed,checkedAt=checked,
                 inventoryDigest=fingerprint(packet["inventories"][key]),deskDigest=fingerprint(packet["desk"][key]),
                 problemDigest=fingerprint(context["problem"]),guideDigest=fingerprint(expected_guides),**result)
    validate(receipt,key,pinned,started,packet=packet)
    return receipt


def validate(receipt,key,pinned,started,*,packet=None,public=None):
    fields(receipt,("version","target","pinnedMain","observedMain","startedAt","coordinationAt","inventoryAt","observedAt","checkedAt",
                    "rootDigest","dependencyDigest","bindingDigest","aliasDigest","changedDigest","changedCount",
                    "inventoryDigest","deskDigest","problemDigest","guideDigest"))
    check(type(receipt["version"]) is int and receipt["version"]==1 and receipt["target"]==key
          and key.startswith(("extra/","catalogue/")) and receipt["pinnedMain"]==sha(pinned)
          and sha(receipt["observedMain"])!=pinned and type(started) in (int,float)
          and canonical(receipt["startedAt"])==canonical(started)
          and all(type(receipt[k]) in (int,float) for k in ("startedAt","coordinationAt","inventoryAt","observedAt","checkedAt"))
          and started<=receipt["coordinationAt"]<=receipt["inventoryAt"]<=receipt["observedAt"]<=receipt["checkedAt"]<=started+300
          and type(receipt["changedCount"]) is int and receipt["changedCount"]>=0
          and all(isinstance(receipt[k],str) and re.fullmatch("[0-9a-f]{64}",receipt[k])
                  for k in ("rootDigest","dependencyDigest","bindingDigest","aliasDigest","changedDigest","inventoryDigest","deskDigest","problemDigest","guideDigest")),
          "Invalid bounded scoped research receipt.")
    if packet is not None:
        check(receipt["inventoryDigest"]==fingerprint(packet["inventories"][key])
              and receipt["deskDigest"]==fingerprint(packet["desk"][key])
              and packet["inventories"][key]["mainPresent"] is False,"Scoped receipt differs from pinned coordination/inventory.")
    if public is not None:
        binding=public.get("declarationBinding",{})
        deps=binding.get("dependencies")
        check(isinstance(deps,dict) and 0<len(deps)<=48,"Missing public pinned dependency inventory.")
        aliases={registered_module(p):p for p in deps}
        check(None not in aliases and len(aliases)==len(deps) and
              receipt["aliasDigest"]==fingerprint(aliases),"Scoped dependency alias digest differs.")
        check(public.get("observedMain")==receipt["observedMain"]
              and binding.get("revision")==pinned and binding.get("scopeComplete") is True
              and receipt["bindingDigest"]==fingerprint(binding)
              and receipt["rootDigest"]==fingerprint(binding.get("rootInventory"))
              and receipt["dependencyDigest"]==fingerprint(binding.get("dependencies"))
              and receipt["problemDigest"]==fingerprint(public.get("problem"))
              and receipt["guideDigest"]==fingerprint(guide_identity(public.get("guides"))),
              "Scoped receipt differs from exact public evidence.")
    return receipt
