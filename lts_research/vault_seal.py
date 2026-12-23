"""Private contribution handoff. A receipt grants no public delivery authority."""
import re

from . import archive_cli, shared
from .archive_remote import LEAN, MAIN, blob_id
from .config import check, parse
from .ledger import canonical, digest
from .vault_publish import publish


def approved(path, body, metadata):
    from .preflight import uncomment
    from .research_notes import safe
    check(LEAN.fullmatch(path) and 0 < len(body) <= 524288, "Expected one upstream file.")
    archive_cli.review(metadata, path, body)
    safe(body.decode())
    check(not re.search(rb"(?i)\b[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\b", body),
          "Remove local identifiers before archiving.")
    code = uncomment(body.decode())
    if path.startswith("statements/"):
        check(len(re.findall(r"\btheorem\b", code)) == 1
              and re.search(r"\btheorem\s+main\b[\s\S]*?:=\s*by\s+sorry\s*(?:end(?:\s+\S+)?\s*)*$", code)
              and len(re.findall(r"\b(?:sorry|admit)\b", code)) == 1, "Invalid first statement.")
    else:
        from .preflight import require_path
        require_path(body, path)
    # Never serialize host identities or raw review transcripts.
    return dict(path=path, sha256=digest(body), revision=metadata["revision"], review="approved",
                author="Research lead", reviewer="Independent reviewer", status="reviewed",
                scope="Exact source bytes", verification="Independent static review")


def seal(root, access, path, body, metadata):
    meta = approved(path, body, metadata)
    cfg = shared.config(root)
    check(cfg and cfg.get("autoPR") and cfg.get("autoMerge"), "Require private auto-merge authority.")
    source = shared.remote(cfg, access)
    base = source.head(MAIN)
    tree = source.tree(base)
    code = "contributions/" + path
    record = "evidence/" + path[:-5] + "/archive.json"
    if code in tree or record in tree:
        check(code in tree and record in tree, "Reconcile incomplete private archive.")
        prev = parse(source.blob(tree[record]))
        check((prev.get("status") == "reviewed" or
               (prev.get("status") == "historical" and prev.get("submission", {}).get("github") == "open"
                and prev["sha256"] != meta["sha256"])) and prev["path"] == path
              and blob_id(source.blob(tree[code])) == tree[code]
              and digest(source.blob(tree[code])) == prev["sha256"], "Reconcile historical artifact.")
        if prev["sha256"] == meta["sha256"]:
            if "supersedes" in prev:
                meta["supersedes"] = prev["supersedes"]
            if prev == meta:
                return dict(verify(source, path, body, meta["revision"]), merge=base, unchanged=True)
            check(dict(prev, revision=meta["revision"]) == meta, "Unexpected review metadata.")
        else:
            meta["supersedes"] = prev["sha256"]
        if prev["status"] == "historical":
            from .vault_events import github
            earlier = prev["submission"]
            live = github(earlier["pr"])
            check(live["github"] == "open" and live["path"] == path and live["head"] == earlier["head"]
                  and live["blob"] == tree[code], "Reconcile the earlier PR before a correction.")
    files = {code: body, record: canonical(meta)+b"\n"}
    for index in ("contributions/README.md", "solutions/README.md"):
        raw = source.blob(tree[index])
        link = f"](../{code})"
        if link.encode() not in raw:
            files[index] = raw + f"\n- [{path}{link} · [Private review](../{record}) · Verification pending.\n".encode()
    check(shared.config(root) == cfg, "Archive binding changed.")
    result = publish(source, MAIN, base, files, "docs(vault): archive " + path)
    return dict(verify(source, path, body, meta["revision"]), pr=result["pr"], merge=result["merge"])


def verify(source, path, body, revision):
    check(LEAN.fullmatch(path), "Invalid path.")
    base = source.head(MAIN)
    tree = source.tree(base)
    code, record = "contributions/" + path, "evidence/" + path[:-5] + "/archive.json"
    check(tree.get(code) == blob_id(body) and record in tree, "Missing or stale private file.")
    saved = parse(source.blob(tree[record]))
    check(saved.pop("status") == "reviewed" and saved["revision"] == revision, "Stale review.")
    saved.pop("supersedes", None)
    archive_cli.review(saved, path, body)
    check(source.head(MAIN) == base, "Private main advanced during verification.")
    return dict(archiveVerified=True, path=path, sha256=digest(body), privateMain=base, publicAuthorized=False)


def require_record(root, cfg, access, item):
    """The native postflight also checks the public PR and the archived candidate."""
    from .vault_events import github
    from .desk_observer import is_statement
    from .verification import UPSTREAM
    m = re.search(r"https://github\.com/"+re.escape(UPSTREAM)+r"/pull/([1-9]\d*)\b", item["receipt"])
    check(m and access["network"] and access["providers"].get("github-evidence") == "eligible",
          "Supply the exact upstream PR receipt.")
    work = item["report"]["work"]
    raw = work.get("candidate", "").encode()
    check(raw and digest(raw) in work.get("review", "").lower(), "Include independent review of the exact bytes.")
    pr = github(int(m[1]))
    target = re.escape(item["target"])
    expected = ("statements/"+target if is_statement(item) else
                f"(?:proofs/{target}|reductions/{target}\\.R[1-9][0-9]*)")
    check(re.fullmatch(expected+r"\.lean", pr["path"]) and pr["blob"] == blob_id(raw)
          and pr["head"] in item["receipt"], "Wrong public target, head or bytes.")
    return verify(shared.remote(cfg, access), pr["path"], raw, item["revision"])
