"""Prepare one private research decision. External reads receive only explicit public queries."""
from pathlib import Path
import re
import sys

from .catalogue import SQLite
from .config import check, parse
from .discovery import Discovery
from .project import local
from .reads import Reads
from .research import experiment, select
from .search import Search, authorize
from .target_cli import read_snapshot, require_snapshot
from .targets import text
from .vault import archive, target


def options(cmd):
    cmd.add_argument("--assumptions", required=True, help="exact current assumptions")
    cmd.add_argument("--source-role", help="explicit role reading the pinned target")
    cmd.add_argument("--role", default="researcher", choices=("researcher", "scout", "formalizer", "lead"))
    cmd.add_argument("--catalogue", type=Path, help="also cross-check this SQLite record")
    cmd.add_argument("--local-query", help="explicit local terms for up to three related targets")
    cmd.add_argument("--hawktalk", type=Path, help="prepared local lts-mcp database for related targets")
    cmd.add_argument("--hawk-python", type=Path, help="trusted Python with lts-mcp 0.1.9 or legacy 0.1.4")
    cmd.add_argument("--attempt", help="inspect a specific local checkpoint")
    cmd.add_argument("--similar", help="private phrase for the optional Vault index")
    cmd.add_argument("--case", type=Path, help="propose a test using a local experiment JSON")
    cmd.add_argument("--skill", help="one approved method or auto")
    cmd.add_argument("--new-evidence", help="reason to revisit a previously recorded mechanism")
    cmd.add_argument("--public-lemma", help="only this explicit public search term goes to the Wiki")
    cmd.add_argument("--provider", choices=("wiki-mcp", "wiki-http"))
    cmd.add_argument("--revision", help="expected Wiki commit@build")
    cmd.add_argument("--full", action="store_true", help="expand the selected attempt and public evidence")


def normalize(value):
    return " ".join(text(value).casefold().split())


def history(args, mode, current, plan):
    requested = args.attempt is not None or args.similar is not None
    if mode == "none":
        check(not requested, "Vault access denied.")
        return dict(status="disabled")
    directory = local(args.project, "vault/history")
    if not directory.exists():
        check(not requested, "No project history.")
        return dict(status="absent")
    with archive(directory, mode) as vault:
        refs = vault.recent(current["id"], -1 if plan else 6)
        prior = dict(status="empty" if not refs else "available", recent=refs[:5], more=len(refs) > 5)
        if args.similar is not None:
            prior["analogies"] = vault.search(args.similar)
        ref = args.attempt if args.attempt is not None else next(iter(refs), None)
        if ref is None:
            return prior
        result = vault.resume(ref, current)
        prior["attempt"] = ref
        prior["recent"] = [r for r in refs[:5] if r != ref]
        prior["status"] = result["status"]
        if result["status"] != "matched":
            prior["changed"] = result["changed"]
        else:
            fields = ("artifact", "mechanism", "observedBreak", "survives", "first", "nextTest", "level")
            prior["checkpoint"] = result if args.full else {k: result[k] for k in fields}
            if plan and not args.new_evidence:
                active = normalize(plan["active"])
                for other in refs:
                    item = vault.read(other)
                    if item["target"] == current and normalize(item["facts"]["mechanism"]) == active:
                        prior["repeat"] = other
                        break
        return prior


def suggest(roles, role, case):
    allowed = roles[role]["skills"]
    if role == "researcher":
        candidates = []
        if case and case.get("unboundedValues"):
            candidates.append("template/finite-certificates")
        candidates.extend(["template/mathematical-research", "template/research-triage"])
    else:
        candidates = {"scout": ["template/research-triage"], "lead": ["template/research-progress"],
                      "formalizer": ["template/lean-formalization", "lean4/draft"]}[role]
    return next((s for s in candidates if s in allowed), None)


def public_view(evidence, full):
    """Keep verbatim MCP result headings, including private markers. Never infer applicability."""
    view = evidence.view(full)
    if full or evidence.provider != "wiki-mcp":
        return view
    parts = view.get("evidence")
    if isinstance(parts, list) and len(parts) == 1 and isinstance(parts[0], dict):
        body = parts[0].get("text")
        if isinstance(body, str):
            headings = [line for line in body.splitlines() if re.match(r"^#[0-9]+ \[", line)]
            if 1 <= len(headings) <= 3:
                del view["evidence"]
                view.update(headings=headings, partial=True)
    return view


def prepare(args, run, transport=None):
    check(args.project is not None, "Use the selected project profile.")
    access = run["permissions"]
    reader = args.source_role or args.role
    check(args.role in access["roles"] and args.role != "reviewer",
          "Use research review for independent work.")
    require_snapshot(access, reader)
    if args.catalogue is not None:
        authorize(run, reader, "sqlite")
    check(not args.hawk_python or args.hawktalk, "Select a Hawktalktech database.")
    if args.hawktalk:
        authorize(run, reader, "hawktalk")
        check(args.local_query and not args.catalogue, "Choose one local query provider.")
    if args.local_query is not None:
        check((args.catalogue or args.hawktalk) and text(args.local_query), "Select a local query provider.")
    if args.skill != "auto":
        select(access, args.role, args.skill)
    check(bool(args.provider) == (args.public_lemma is not None) and (args.provider or not args.revision),
          "Specify both Wiki provider and public lemma query for an external read.")
    if args.provider:
        from .discovery import validate
        validate("lemma.search", args.public_lemma, 3, 0, "next")
        route = access["roles"][args.role]["operations"].get("lemma.search", {})
        check(access["network"] and args.provider in [route.get("primary"), *route.get("fallbacks", [])],
              "No authorized Wiki route.")
    graph, pin = read_snapshot(args.snapshot)
    check(graph.explain(args.id)["eligible"], "Require an eligible target.")
    row = graph.open(args.id)
    current = target(row, pin, args.assumptions)
    case = parse(args.case.read_bytes()) if args.case is not None else None
    check(args.case is None or isinstance(case, dict), "Expected an experiment object.")
    skill = suggest(access["roles"], args.role, case) if args.skill == "auto" else args.skill
    plan = None
    if case is not None:
        plan = experiment(graph, args.id, case, access, args.role, skill)
        if args.new_evidence is not None:
            plan["newEvidence"] = text(args.new_evidence)
    else:
        check(args.new_evidence is None, "Supply the experiment being reconsidered.")
    prior = history(args, access["storage"], current, plan)
    from .shared import brief
    shared = brief(args.project, access, args.id)
    if shared is not None:
        prior["shared"] = shared
    result = dict(target=current, pin=row["pin"], source=row["source"], history=prior, verified=False,
                  reader=reader, role=args.role, execution=False, public=None)
    if plan:
        if prior["status"] in ("analogy", "revalidate"):
            plan["status"] = "revalidate"
        elif "repeat" in prior:
            plan["status"] = "new-evidence-required"
        result["experiment"] = plan
    else:
        result["guide"] = select(access, args.role, skill)
    with Reads() as reads:
        if args.catalogue is not None:
            source = SQLite(args.catalogue)
            search = Search(source, run, reader, "local", reads)
            item = search.call("detail", {"id": args.id})["item"]
            check(source.revision == graph.revision and item.get("record") == row,
                  "A matching target catalogue is required. Discovery listings cannot verify a target.")
            result["catalogue"] = source.pin
            if args.local_query:
                result["related"] = search.call("search", dict(query=args.local_query, size=3))
        if args.hawktalk:
            from .hawktalk import Hawktalk
            with Hawktalk(args.hawktalk, args.hawk_python or sys.executable) as source:
                service = Search(source, run, reader, "local", reads)
                result["related"] = service.call("search", dict(query=args.local_query, size=3))
        if args.provider:
            evidence = Discovery(run, reads, transport).read(args.role, "lemma.search", args.public_lemma,
                                                             provider=args.provider, limit=3, revision=args.revision)
            result["public"] = public_view(evidence, args.full)
        return result
