"""Plan a single lead's native reads. Never start services or relay private inputs."""

from lts_research.lts import mcp_catalog as catalog
from lts_research.config import check, fields
from lts_research.ledger import canonical, digest
from lts_research.mcp_config import official


def plan(root, access, registered, requests):
    check(isinstance(requests, list) and 1 <= len(requests) <= 100, "Expected 1-100 read requests.")
    host = official(root, access)
    by_name = {name: server for server in catalog.READS for name in catalog.tools(server)
               if server != catalog.LOCAL or name not in ("lts_status", "lts_tools")}
    by_name["local_index"] = catalog.LOCAL
    rows = {}
    for item in requests:
        fields(item, ("tool", "scope", "revision", "decision"), ("query", "page", "coverage"))
        name = item["tool"]
        check(isinstance(name, str) and name in by_name, "Unsupported read. Check server and scope.")
        server = by_name[name]
        for key in ("scope", "revision", "decision"):
            check(isinstance(item[key], str) and item[key].strip(), "Specify a nonempty read scope.")
        coverage = item.get("coverage", "missing")
        check(coverage in ("missing", "complete", "pending", "partial"), "Unknown coverage.")
        key = digest(canonical([server, name, item["scope"], item["revision"], item["decision"],
                                item.get("query"), item.get("page")]))
        if server == catalog.OFFICIAL:
            enabled = host["reads"] and name not in host["excluded"]
        else:
            enabled = registered and access["network"]
        priority = ("request", "resolve-gap", "join", "reuse", "unavailable")
        action = dict(missing="request", partial="resolve-gap", pending="join", complete="reuse")[coverage]
        if not enabled:
            action = "unavailable"
        if key in rows:
            previous = rows[key]
            previous["action"] = max(previous["action"], action, key=priority.index)
            continue
        row = dict(key=key, server=server, tool=name, action=action)
        if name == "local_index":
            row.update(tool="lts_status", arguments={"live": False})
        elif server == catalog.LOCAL:
            row.update(via="lts_tools")
        rows[key] = row
    return dict(reads=list(rows.values()), dispatched=False)


def inspect_host(root, access, registered, observations):
    """Compare a host's sanitized inventory to the project. Never invoke a tool."""
    fields(observations, (), catalog.READS)
    host = official(root, access)
    reports = {}
    for server, probe in ((catalog.OFFICIAL, "lts_status"), (catalog.LOCAL, "lts_status"),
                          (catalog.WIKI, "index_info")):
        expected = catalog.tools(server)
        enabled = registered and access["network"]
        if server == catalog.LOCAL:
            expected = {"lts_status", "lts_tools"}
        if server == catalog.OFFICIAL:
            expected = expected.difference(host.get("excluded", []))
            enabled = host["reads"]
        row = dict(enabled=enabled, visible=None, reachable=None)
        if server in observations:
            evidence = observations[server]
            fields(evidence, ("visible",), ("succeeded",))
            names = evidence["visible"]
            check(isinstance(names, list) and all(isinstance(n, str) for n in names)
                  and len(names) == len(set(names)), "Expected distinct tool names per server.")
            surface = set(names)
            if "succeeded" in evidence:
                check(probe in surface and type(evidence["succeeded"]) is bool, "Invalid host probe.")
            unexpected = surface - expected
            if server == catalog.OFFICIAL:
                unexpected -= catalog.tools(server, catalog.RESTRICTED)
            row.update(visible=len(surface), reachable=evidence.get("succeeded"),
                       missing=sorted(expected - surface), unexpected=len(unexpected),
                       restrictedVisible=len(surface & catalog.tools(server, catalog.RESTRICTED)))
        reports[server] = row
    return dict(servers=reports, dispatched=False, actions=False)
