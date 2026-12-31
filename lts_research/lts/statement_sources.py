"""Read complete primary sources for first statements. Never follow user-supplied links."""
from http.client import HTTPException
from time import time
from urllib.parse import urlsplit
import re

from lts_research.lts import intake, screen, statements
from lts_research.config import ConfigError, check, fingerprint
from lts_research.ledger import canonical, digest
from lts_research.lts.public_evidence import DESK, PublicEvidence
from lts_research.lts.targets import Graph, text
from lts_research.lts.verification import UPSTREAM


def same_reference(name, url):
    raw = urlsplit(text(url))
    base = urlsplit(statements.reference(name))
    return (raw.scheme == "https" and raw.netloc == base.netloc and not raw.query and not raw.fragment
            and (raw.path.rstrip("/") == base.path or
                 (not name.startswith("oeis-") and re.fullmatch(re.escape(base.path) + r"/[a-zA-Z0-9_-]+/?", raw.path))))


def original(public, github, name):
    """Return lossless mathematical content without unrelated user profiles or vote counts."""
    family, number = name.split("-")
    if family == "oeis":
        code = number.upper()
        path = f"seq/{code[:4]}/{code}.seq"
        revision = screen.sha(github.read("git/ref/heads/main", "oeis/oeisdata")["object"]["sha"])
        raw = github.oeis_source(revision, path)
        check(raw.startswith("%I "+code+" ") and "\n%N "+code+" " in raw and "\n%O "+code+" " in raw,
              "Missing original sequence, name or offset.")
        return dict(sequence=raw)
    site = "mathoverflow" if family == "mo" else "math"

    def read(suffix):
        page = public.json("api.stackexchange.com", f"/2.3/questions/{number}"+suffix,
                           site=site, filter="withbody", pagesize=100)
        check(page["has_more"] is False and not page.get("backoff") and isinstance(page["items"], list),
              "Incomplete Stack Exchange response or backoff.")
        return page["items"]

    rows = read("")
    check(len(rows) == 1 and rows[0]["question_id"] == int(number), "Original question identity changed.")
    row = rows[0]
    check(row["answer_count"] == 0 and not row.get("closed_date") and not row.get("accepted_answer_id"),
          "Question has answers or was closed. Check its status separately.")
    comments = read("/comments")
    check(all(c["post_id"] == int(number) for c in comments), "Wrong correction thread.")
    check(not any(re.search(r"<(?:img|video|iframe)\b", text(c["body"]), re.I) for c in [row, *comments]),
          "Original needs visual evidence.")
    return dict(title=text(row["title"]), body=text(row["body"]), author=text(row["owner"]["display_name"]),
                license=text(row["content_license"]), comments=[text(c["body"]) for c in comments])


def listing(public, exclude):
    """Scan every listing page before selecting up to five supported, free targets."""
    seen, ranked, total = set(), [], None
    while total is None or len(seen) < total:
        page = public.json(DESK, "/api/problems", kind="unformalized", limit=200, offset=len(seen))
        if total is None:
            total = page["total"]
            check(type(total) is int and 0 <= total <= 100000, "Invalid statement pool.")
            if isinstance(public, PublicEvidence):
                public.require_pages(max(0, (total-1)//200))
        items = page["items"]
        check(page["total"] == total and isinstance(items, list) and len(items) == min(200, total-len(seen)),
              "Changing or incomplete statement pool.")
        for row in items:
            name = text(row["id"])
            check(name not in seen and row["kind"] == "unformalized", "Mixed or duplicate statement page.")
            seen.add(name)
            if (statements.PATTERN.fullmatch(name) and "statements/"+name not in exclude
                    and row["pending"] is False
                    and row["solved"] is False and row["claimed"] is False and row["liveAgents"] == 0):
                ranked.append((row["difficulty"], len(text(row["title"])), name))
    return sorted(ranked)


def rank_statements(rows, revision=None):
    # Titles describe the source, not necessarily the effort. Distribute equal
    # difficulty across revisions without reshuffling a fixed snapshot.
    if revision is not None:
        rows = sorted(rows, key=lambda r: (r[0], digest((revision + "/" + r[2]).encode())))
    return [name for _, _, name in rows]


def candidates(public, exclude):
    return rank_statements(listing(public, exclude))


def check_problem(problem, name, *, leased=False):
    check(problem["id"] == name and problem["kind"] == "unformalized"
          and problem["lean"] == problem["decl"] == problem["file"] == ""
          and type(problem["liveAgents"]) is int and 0 <= problem["liveAgents"] <= int(leased)
          and problem["solution"] is None and problem["steps"] == []
          and not any(problem.get(k) for k in ("pending", "formalizedHere", "solved", "flagged",
                                               "misstated", "editorialHold"))
          and (leased or not problem.get("claimed")) and same_reference(name, problem["ref"]),
          "Wrong source, occupied or already formalized.")


def source_material(public, github, name, problem):
    return canonical(dict(original=original(public, github, name), source=problem["ref"],
                          title=text(problem["title"]), license=text(problem["license"]))).decode()


def collect(public, github, ranked, revision, blobs, started, *, check_root=None, limit=None):
    from lts_research.lts.collector import CAP
    ranked = [name for name in ranked if f"statements/{name}.lean" not in blobs and f"proofs/{name}.lean" not in blobs]
    rejected = []
    if not ranked:
        return None, rejected, 0
    for name in ranked[:CAP if limit is None else limit]:
        key = "statements/" + name
        path = key + ".lean"
        try:
            if check_root:
                check_root(name)
            problem = public.problem(name)
            check_problem(problem, name)
            desk = public.board(name, revision)
            check(desk["complete"] and not desk["matches"],
                  "Desk conflict or notes requiring attribution review.")
            brief = public.request(DESK, "/p/"+name+"/agent.txt").decode()
            check("STATEMENT ONLY" in brief and "FORMALIZE:" in brief and path in brief
                  and statements.reference(name) in brief and not re.search(
                      r"mis-stated|editorial hold|<statement>", brief, re.I), "Incomplete or disputed statement brief.")
            definitions = source_material(public, github, name, problem)
            check(len(definitions.encode()) <= 24000 and len(brief.encode()) <= 32000,
                  "Full original or brief exceeds the automatic review window.")
            statement = text(problem["statement"])
            check(len(statement.encode()) <= 12000 and "<statement>" not in statement, "Missing statement scope.")
            row = dict(id=key, revision=revision, source=dict(path=problem["ref"]),
                       declaration=statements.namespace(name)+".main", statement=statement, definitions=definitions,
                       status="open", origin="original", children=[], signals=[], evidence=problem["ref"])
            pulls = github.pulls(revision, path=path)
            record = dict(revision=revision, repository=UPSTREAM, mainPresent=False, desk=desk,
                          assumptions=statement, coverage=screen.problem_coverage(path),
                          pulls=pulls, total=len(pulls))
            packet = intake.assemble(revision, {1: [row]}, 1, {key: record}, started)
            graph = Graph(packet["snapshot"])
            result = screen.evaluate(graph, key, fingerprint(packet["snapshot"]), packet["inventories"][key])
            check(result["eligible"], "Statement inventory blocked: "+", ".join(result["reasons"]))
        except (ConfigError, KeyError, UnicodeError, HTTPException, OSError) as exc:
            rejected.append(dict(target=key, reasons=[str(exc) if isinstance(exc, ConfigError) else "Source unavailable"]))
            continue
        if time()-started > 300:
            from lts_research.lts.scope import Refresh
            raise Refresh("Refresh statement evidence.")
        return (key, graph, packet, problem, brief), rejected, len(ranked)
    return None, rejected, len(ranked)
