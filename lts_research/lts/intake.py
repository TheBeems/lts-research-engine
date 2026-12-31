"""Agent API for verified provider data. No fabricated coverage, status, timestamps or pins."""
from pathlib import Path
import tempfile
from time import time

from lts_research import project
from lts_research.lts import screen
from lts_research.config import check, fields, fingerprint
from lts_research.ledger import canonical, digest
from lts_research.onboarding import require_closed
from lts_research.lts.targets import Graph, path_parts, row_pin, text
from lts_research.lts.verification import UPSTREAM


def assemble(revision, pages, page_count, records, observed_at, *, context=None):
    """Build the packet from primary statements and the caller's checked public inventory.

    pages maps one-based page numbers to rows. records maps exact target paths to complete
    upstream inventories, explicit desk checks and the verbatim current assumptions.
    """
    screen.sha(revision)
    check(0 <= time()-observed_at <= 300, "Refresh public status before intake.")
    index = {}
    document = dict(v=1, revision=revision, pageCount=page_count, pages=[])
    for number, rows in sorted(pages.items()):
        page = dict(number=number, rows=[])
        document["pages"].append(page)
        for raw in rows:
            row = dict(raw)
            key = row["id"]
            parts = path_parts(key)
            check(row["revision"] == revision and key not in index, "Mixed or duplicate input.")
            if len(parts) == 2 and parts[0] in ("extra", "statements"):
                source = dict(row["source"])
                expected = digest(text(row["statement"]).encode())
                check(source.get("sha256",expected) == expected, "Statement bytes changed.")
                row["source"] = dict(source, sha256=expected)
            index[key] = row
            page["rows"].append(row)
    for key in sorted(index, key=lambda x:x.count("/")):
        row = index[key]
        if key.count("/") > 1:
            parent = index.get(key.rsplit("/",1)[0])
            check(parent and key in parent["children"], "Missing parent dependency.")
            source = dict(parent=parent["id"],parentPin=parent["pin"])
            check(row.get("source", source) == source, "Parent source changed.")
            row["source"] = source
        pin = row_pin(row)
        check(row.get("pin",pin) == pin, "Stale target pin.")
        row["pin"] = pin
    graph = Graph(document)
    check(graph.complete and graph.rows and not any(graph.problems.values()), "Incomplete target input.")
    result = dict(snapshot=document,main=revision,observedAt=observed_at,inventories={},desk={},assumptions={})
    if context is not None:
        fields(context, (), ("owner", "priority"))
        result["context"] = context
    pin = fingerprint(document)
    for key,r in records.items():
        fields(r, ("revision","repository","mainPresent","coverage","total","pulls","desk","assumptions"), ("reuse",))
        check(r["revision"] == revision and r["repository"] == UPSTREAM and key in index, "Wrong upstream scope.")
        inventory = {k:v for k,v in r.items() if k not in ("desk","assumptions")}
        inventory.update(snapshot=pin,target=key,path=screen.contribution_path(key))
        screen.evaluate(graph,key,pin,inventory)
        result["inventories"][key] = inventory
        result["desk"][key] = r["desk"]
        result["assumptions"][key] = text(r["assumptions"])
    check(records, "No screened candidate evidence.")
    return result


def stage(directory, *args, **kwargs):
    root = project.project_root(Path(directory))
    project.settings(root)
    require_closed(root)
    data = assemble(*args, **kwargs)
    write(root, data)
    return dict(revision=data["main"], snapshot=fingerprint(data["snapshot"]), candidates=len(data["inventories"]))


def write(root, data):
    """Atomically stage an already assembled packet in the private project."""
    dest = project.local(root,"workspace/current.json")
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as out:
        out.write(canonical(data))
    Path(out.name).replace(dest)
