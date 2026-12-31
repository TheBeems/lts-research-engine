"""Normalize one complete, explicitly supplied LTS discovery listing. Never infer proof eligibility."""
from lts_research.lts.catalogue import Catalogue
from lts_research.config import check, parse, fingerprint
from lts_research.ledger import digest
from lts_research.lts.targets import text


def listing(folder):
    """Files named by offset. The upstream commit identifies the library, not live desk state."""
    rows, hashes, upstream, total = [], [], None, None
    while total is None or len(rows) < total:
        offset = len(rows)
        path = folder / f"{offset}.json"
        check(path.is_file() and not path.is_symlink(), "Missing or redirected public page.")
        raw = path.read_bytes()
        page = parse(raw)
        hashes.append(digest(raw))
        if total is None:
            total = page["total"]
            upstream = page["upstream"]
            check(type(total) is int and total > 0 and isinstance(upstream, dict), "Invalid public page.")
            text(upstream["repo"])
            text(upstream["commit"])
        items = page["items"]
        check(type(page["total"]) is int and page["total"] == total and page["upstream"] == upstream
              and page.get("offset", offset) == offset and isinstance(items, list)
              and 0 < len(items) <= min(200, total-offset), "Incomplete or inconsistent public pages.")
        for item in items:
            key = text(item["id"])
            title = text(item.get("title") or key)
            excerpt = item.get("excerpt") or ""
            check(isinstance(excerpt, str), "Invalid excerpt.")
            # A public preview may end midway through a UTF-16 pair. Never repair proof text.
            preview = excerpt.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")
            check(all(type(item[k]) is bool for k in ("solved", "pending", "claimed")),
                  "Unconfirmed discovery metadata.")
            label = next((k for k in ("solved", "pending", "claimed") if item[k]), "listed")
            rows.append(dict(id=key, decl=title, source=text(item.get("source") or upstream["repo"]),
                             status=label, text="\n".join((key, title, preview)), eligible=False,
                             kind=text(item["kind"]), previewAdjusted=preview != excerpt))
    return Catalogue("public-"+fingerprint(hashes), rows)
