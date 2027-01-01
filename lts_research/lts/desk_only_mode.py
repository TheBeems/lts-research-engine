"""Explicit, preselected desk-only marker. No external I/O or publication grant."""
import re

from lts_research.config import check

# Canonical registered leaf paths only, not aliases, root IDs, statements or
# discovery. Every reduction/hypothesis pair must be identified explicitly.
TARGET = re.compile(r"(?:extra|catalogue)/[A-Za-z0-9_][A-Za-z0-9_.-]*(?:/R[1-9][0-9]*/H[1-4])+")


def target(value):
    check(isinstance(value, str) and len(value) <= 300 and ".." not in value
          and TARGET.fullmatch(value) and value.count("/") <= 25,
          "Desk-only requires one exact registered nonroot mathematics target.")
    return value


def selection(enabled, value, *, subject="math", origin="original", discovery=False):
    check(type(enabled) is bool, "Invalid desk-only selection.")
    if enabled:
        check(subject == "math" and origin == "original" and not discovery,
              "Desk-only does not support discovery, Wiki reuse or other subjects.")
        return target(value)
    return None


def packet_marker(packet, assigned):
    """The exact preselection is part of the screened packet, not a default."""
    if "deskOnly" not in packet:
        check(not any(k in packet for k in ("wikiAdvisory","protocolReporting","observedMain","scopeReceipt")),
              "Missing explicit desk-only packet marker.")
        return None
    marker = target(packet["deskOnly"])
    check(assigned == marker and isinstance(packet.get("inventories"), dict)
          and isinstance(packet.get("desk"), dict) and set(packet["inventories"]) == {marker}
          and set(packet["desk"]) == {marker}
          and packet.get("researchOnly") is True and packet.get("protocolReporting") == "review-required",
          "Desk-only packet requires the same exact assignment and reporting-review private boundary.")
    advisory_marker(packet.get("wikiAdvisory"), marker)
    rev = packet.get("main")
    check(isinstance(rev, str) and re.fullmatch("[0-9a-f]{40}", rev),
          "Missing exact desk-only board revision.")
    observed=packet.get("observedMain",rev) if "scopeReceipt" not in packet else packet.get("observedMain")
    check(isinstance(observed,str) and re.fullmatch("[0-9a-f]{40}",observed),
          "Missing observed main for desk-only packet.")
    if observed!=rev:
        from lts_research.lts.desk_scope import validate
        receipt=packet.get("scopeReceipt")
        check(isinstance(receipt,dict) and receipt.get("observedMain")==observed,
              "Missing exact scoped research receipt.")
        validate(receipt,marker,rev,packet.get("observedAt"),packet=packet)
    else:
        check("scopeReceipt" not in packet,"Unexpected scope receipt at unchanged main.")
    desk = packet["desk"][marker]
    exact_board(desk, rev, clear=True)
    root = marker.split("/")[1]
    node = ".".join(marker.split("/")[1:])
    expected = ancestor_nodes(root, node)
    root_board = desk.get("rootBoard")
    exact_board(root_board, rev, clear=True)
    check(isinstance(desk.get("rootNotes"), list) and desk["rootNotes"] == root_board["notes"],
          "Missing exact root notes in desk-only evidence.")
    boards = desk.get("ancestorBoards")
    check(isinstance(boards, dict) and set(boards) == set(expected[1:]),
          "Incomplete exact desk-only ancestor boards.")
    for board in boards.values():
        exact_board(board, rev, clear=True)
    return marker


def advisory_marker(record, marker):
    """Validate the bounded unpinned receipt; no assertion of source freshness."""
    root = marker.split("/")[1]
    node = ".".join(marker.split("/")[1:])
    expected = {"problem", "frontier", "failures:"+root, "failures:"+node, "search:"+node}
    check(isinstance(record, dict) and set(record) == expected,
          "Missing exact Wiki advisory receipt.")
    for op, item in record.items():
        check(isinstance(item, dict) and item.get("status") in
              ("complete", "partial", "not-indexed", "unconfirmed", "unavailable", "skipped-after-outage"),
              "Invalid Wiki advisory receipt.")
        status = item["status"]
        if status in ("unavailable", "skipped-after-outage"):
            check(set(item) == {"status", "reason"} and isinstance(item["reason"], str) and item["reason"],
                  "Missing Wiki outage reason.")
        elif op == "problem":
            check(set(item) == {"status", "files", "declarations"} and status in ("complete", "partial")
                  and all(type(item[k]) is int and item[k] >= 0 for k in ("files", "declarations")),
                  "Invalid Wiki dossier advisory receipt.")
        elif op == "frontier":
            check(set(item) == {"status"} and status == "complete", "Invalid Wiki frontier receipt.")
        elif op.startswith("failures:"):
            check(set(item) == {"status"} and status in ("complete", "not-indexed", "unconfirmed"),
                  "Invalid Wiki failure receipt.")
        else:
            check(set(item) == {"status", "hits", "hasMore"} and type(item["hits"]) is int
                  and 0 <= item["hits"] <= 10 and type(item["hasMore"]) is bool
                  and status == ("partial" if item["hasMore"] else "complete"),
                  "Invalid Wiki search receipt.")
    outage = False
    for op in ("problem", "frontier", "failures:"+root, "failures:"+node, "search:"+node):
        status = record[op]["status"]
        if outage:
            check(status == "skipped-after-outage", "Wiki receipt resumed after outage.")
        if status in ("unavailable", "skipped-after-outage"):
            outage = True
    return record


def public_marker(public, assigned=None):
    if "deskOnly" not in public:
        check(not public.get("wikiOmitted") and not public.get("wikiUnpinned") and "scopeReceipt" not in public,
              "Missing explicit desk-only evidence marker.")
        return None
    marker = target(public["deskOnly"])
    check((assigned is None or marker == assigned) and public.get("wikiUnpinned") is True
          and not public.get("wikiOmitted") and public.get("wiki") is None
          and public.get("researchOnly") is True and public.get("protocolReporting") == "review-required"
          and isinstance(public.get("guides"), dict) and set(public["guides"]) in
              ({"protocol"}, {"protocol", "wiki"})
          and type(public.get("wikiGuideOffline")) is bool
          and ("wiki" not in public["guides"]) == public["wikiGuideOffline"]
          and public.get("lemmaCoverage") == "advisory-unpinned"
          and public.get("lemmas") == [] and isinstance(public.get("previousAttempts"), dict),
          "Inconsistent unpinned Wiki advisory evidence.")
    binding=public.get("declarationBinding",{})
    check(isinstance(binding,dict),"Invalid desk-only declaration binding.")
    rev=binding.get("revision")
    observed=public.get("observedMain")
    if "scopeReceipt" in public or observed is not None or rev is not None:
        check(isinstance(rev,str) and re.fullmatch("[0-9a-f]{40}",rev)
              and isinstance(observed,str) and re.fullmatch("[0-9a-f]{40}",observed),
              "Missing pinned and observed main for desk-only evidence.")
    if observed!=rev:
        from lts_research.lts.desk_scope import validate
        scoped=public.get("scopeReceipt")
        check(isinstance(scoped,dict),"Missing public scoped research receipt.")
        validate(scoped,marker,rev,scoped.get("startedAt"),public=public)
    else:
        check("scopeReceipt" not in public,"Unexpected scope receipt at unchanged main.")
    receipt = advisory_marker(public.get("wikiAdvisory"), marker)
    check(public.get("wikiUnavailable") is (bool(public.get("wikiGuideOffline")) or any(
          x["status"] in ("unavailable", "skipped-after-outage") for x in receipt.values())),
          "Inconsistent Wiki availability receipt.")
    if public["wikiGuideOffline"]:
        check(all(x["status"] == "skipped-after-outage" for x in receipt.values()),
              "Wiki advisory ran after unavailable guide.")
    else:
        check(receipt["problem"]["status"] != "skipped-after-outage", "Missing initial Wiki advisory.")
    node = ".".join(marker.split("/")[1:])
    root = marker.split("/")[1]
    failure_receipts = {s: receipt["failures:"+s]["status"] for s in (root, node)}
    expected = {s for s, status in failure_receipts.items()
                if status not in ("unavailable", "skipped-after-outage")}
    check(set(public["previousAttempts"]) == expected and all(
          isinstance(v, dict) and isinstance(v.get("pages"), list)
          and {"structured":"complete", "not-indexed":"not-indexed", "unconfirmed":"unconfirmed"}.get(v.get("coverage")) == failure_receipts[s]
          for s, v in public["previousAttempts"].items()), "Inconsistent Wiki failure coverage.")
    search = receipt["search:"+node]
    check(public.get("lemmaSearchHasMore") == search.get("hasMore"),
          "Inconsistent Wiki advisory search coverage.")
    return marker


def advisory(public, marker, guides):
    """Fixed public IDs only; never fetch a reusable declaration or compare Wiki trees."""
    from lts_research.lts.public_evidence import WikiOffline, WikiDossierIncomplete, metadata_missing_preview
    from lts_research.ledger import canonical
    root = marker.split("/")[1]
    node = ".".join(marker.split("/")[1:])
    receipts, failures = {}, {}
    exact_proofs = {"proofs/"+n+".lean" for n in (*ancestor_nodes(root,node), node)}
    def proof_hit(row):
        return (row.get("status") in ("proved", "solved") and row.get("private") is not True
                and isinstance(row.get("file"), str) and row["file"] in exact_proofs)
    unavailable = None
    # A missing optional guide is already a genuine unavailability event.
    if "wiki" not in guides:
        unavailable = "Wiki guide unavailable."
    def read(op, action):
        nonlocal unavailable
        if unavailable:
            receipts[op] = dict(status="skipped-after-outage", reason=unavailable)
            return None
        try:
            return action()
        except WikiDossierIncomplete:
            raise
        except WikiOffline as exc:
            unavailable = str(exc)
            receipts[op] = dict(status="unavailable", reason=unavailable)
            return None
    dossier = read("problem", lambda: public.dossier(root, preview_only=True))
    if dossier is not None:
        missing_metadata = metadata_missing_preview(dossier, root)
        metadata = dossier.get("problem") if isinstance(dossier, dict) else None
        check(missing_metadata or (isinstance(metadata, dict) and metadata.get("id") == root),
              "Wrong advisory Wiki problem.")
        for rows, total in (("files", "totalFiles"), ("decls", "totalDecls")):
            check(isinstance(dossier.get(rows), list) and type(dossier.get(total)) is int
                  and 0 <= len(dossier[rows]) <= dossier[total]
                  and all(isinstance(r, dict) for r in dossier[rows]), "Malformed Wiki advisory dossier.")
        check(all(isinstance(r.get("path"), str) for r in dossier["files"]), "Missing advisory Wiki file identity.")
        check(not any(r["path"] in exact_proofs for r in dossier["files"])
              and not any(proof_hit(r) or (missing_metadata and r.get("file") in exact_proofs)
                          for r in dossier["decls"]),
              "Wiki advisory reports an exact target or ancestor proof path. Resolve conflict before proceeding.")
        progress = dossier.get("progress")
        check(not (isinstance(progress, dict) and progress.get("closed") is True)
              and (missing_metadata or (
                  not any(metadata.get(k) for k in ("closed", "solved", "settled", "disproved", "refuted", "solution"))
                  and metadata.get("status") not in ("closed", "solved", "settled", "disproved", "refuted", "proved"))),
              "Wiki advisory reports a closed root. Resolve conflict before proceeding.")
        receipts["problem"] = dict(status="complete" if not missing_metadata and len(dossier["files"]) == dossier["totalFiles"]
              and len(dossier["decls"]) == dossier["totalDecls"] else "partial",
              files=len(dossier["files"]), declarations=len(dossier["decls"]))
    frontier = read("frontier", lambda: public.frontier(root))
    if frontier is not None:
        check(isinstance(frontier, dict) and frontier.get("problemId") == root
              and all(type(frontier.get(k)) is bool for k in ("settled", "disproved"))
              and isinstance(frontier.get("leaves"), list)
              and all(isinstance(r, dict) and isinstance(r.get("node"), str) and "claim" in r and type(r.get("ready")) is bool
                      and (r["node"] == root or r["node"].startswith(root+"."))
                      for r in frontier["leaves"])
              and len({r["node"] for r in frontier["leaves"]}) == len(frontier["leaves"]), "Malformed Wiki advisory frontier.")
        check(not (frontier["settled"] or frontier["disproved"])
              and not any(r["node"] == node and (r["claim"] or r["ready"]) for r in frontier["leaves"]),
              "Wiki advisory reports settlement or an exact active claim. Resolve conflict before proceeding.")
        receipts["frontier"] = dict(status="complete")
    for subject in (root, node):
        op = "failures:"+subject
        prior = read(op, lambda: public.previous(subject))
        if prior is not None:
            check(isinstance(prior, dict) and prior.get("coverage") in
                  ("structured", "not-indexed", "unconfirmed") and isinstance(prior.get("pages"), list)
                  and len(canonical(prior)) <= 500_000, "Malformed or oversized Wiki failure advisory.")
            failures[subject] = prior
            receipts[op] = dict(status={"structured":"complete","not-indexed":"not-indexed",
                                      "unconfirmed":"unconfirmed"}[prior["coverage"]])
    found = read("search:"+node, lambda: public.lemmas(node))
    if found is not None:
        check(isinstance(found, dict) and isinstance(found.get("hits"), list) and len(found["hits"]) <= 10
              and type(found.get("hasMore")) is bool and all(isinstance(r, dict) for r in found["hits"]),
              "Malformed Wiki advisory search.")
        check(not any(proof_hit(r) for r in found["hits"]),
              "Wiki search reports an exact target or ancestor proof. Resolve conflict before proceeding.")
        receipts["search:"+node] = dict(status="partial" if found["hasMore"] else "complete",
                                       hits=len(found["hits"]), hasMore=found["hasMore"])
    return dict(deskOnly=marker, wikiUnpinned=True, researchOnly=True, protocolReporting="review-required",
                wikiGuideOffline="wiki" not in guides, wikiUnavailable=unavailable is not None,
                wikiAdvisory=advisory_marker(receipts, marker), previousAttempts=failures, lemmas=[],
                lemmaSearchHasMore=receipts["search:"+node].get("hasMore"), lemmaCoverage="advisory-unpinned")


def exact_board(board, revision, *, clear=False):
    check(isinstance(board, dict) and board.get("revision") == revision and board.get("complete") is True
          and isinstance(board.get("matches"), list) and isinstance(board.get("notes"), list)
          and (not clear or board["matches"] == []),
          "Incomplete or conflicting exact desk-only board.")


def ancestor_nodes(root, node):
    parts = node[len(root)+1:].split(".")
    check(node.startswith(root+".") and len(parts) % 2 == 0, "Malformed exact desk lineage.")
    return [root] + [root+"."+".".join(parts[:i]) for i in range(2, len(parts), 2)]
