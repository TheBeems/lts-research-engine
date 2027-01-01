"""Transport-independent, permission-scoped search and explicit expansion."""
from lts_research.config import check, fields, fingerprint
from lts_research.lts.targets import text

COLUMNS = ["id", "decl", "source", "status"]


def authorize(run, role, provider):
    access = run["permissions"]
    grants = access["roles"].get(role, {})
    route = grants.get("operations", {}).get("problem.search", {})
    check(access["providers"].get(provider) == "eligible"
          and provider in [route.get("primary"), *route.get("fallbacks", [])],
          "No eligible search route for this role and provider.")
    return access["performance"]


class Search:
    def __init__(self, provider, run, role, scope, reads):
        self.prefs = authorize(run, role, provider.name)
        self.output = run["permissions"]["output"]
        self.provider, self.reads = provider, reads
        self.boundary = (provider.name, provider.revision, provider.pin, text(scope),
                         run["moduleDigest"], role, run["profileId"], run["profileRevision"])

    def submit(self, op, args):
        src = self.provider
        check(op in ("search", "detail"), "Unsupported read.")
        if op == "detail":
            check(src.detail_available, "Detail unavailable for this provider.")
            fields(args, ("id",))
            key = text(args["id"])
            def fetch():
                return dict(provider=src.name, revision=src.revision, pin=src.pin, item=src.detail(key))
        else:
            fields(args, ("query",), ("offset", "size", "details"))
            q = args["query"]
            offset, size, details = (args.get(k, v) for k, v in
                                     (("offset", 0), ("size", 5), ("details", 0)))
            check(isinstance(q, str) and "\0" not in q and len(q) <= 1024, "Invalid query.")
            check(all(type(n) is int for n in (offset, size, details)) and 0 <= offset < 2**63
                  and 1 <= size <= 100 and 0 <= details <= size, "Invalid page parameters.")
            def fetch():
                page = src.search(q, offset, size)
                result = dict(provider=src.name, revision=src.revision, pin=src.pin,
                              total=page["total"], more=page["more"], offset=offset,
                              detail=src.detail_available)
                rows = page["rows"]
                full = self.output in ("full", "native") or not src.detail_available
                if self.output == "adaptive" and rows:
                    full = details >= max(1, len(rows) - 1)
                if full or not src.detail_available:
                    return dict(result, rows=rows)
                return dict(result, columns=COLUMNS, rows=[[r[c] for c in COLUMNS] for r in rows])
        check(src.current() == src.pin, "Source revision changed. Reopen it.")
        return self.reads.subscribe((*self.boundary, op, fingerprint(args)), fetch,
                                    cache=self.prefs["cache"], share=self.prefs["shareReads"])

    def call(self, op, args):
        return self.submit(op, args).result()
