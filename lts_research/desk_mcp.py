"""Run upstream core in its own stdio process with the official desk workflow."""
import argparse


DESK = (
    "For authorized automatic assignments use tools/oma.sh next first, after official "
    "account checks. No candidate ID or MCP clearance is required before automatic allocation. "
    "Check the full returned ID before proof work. For a named target check before requesting it. "
    "Use current join.txt and official lease, source and exact PR files as authority. "
    "MCP is advisory. claimable and safe_to_attempt describe new claims. live_agents or claimed "
    "can include our own lease. Confirm ownership with the official client, never infer it from "
    "counts. Resolve other conflicts independently. Honor STOP immediately. "
    "If MCP is incomplete use authorized official reads. Hold only the affected target if unresolved. "
    "A direct next HTTP 503 JSON steps_paused is a temporary assignment pause, not an empty or uncertain incident. "
    "Follow the local assignment pause guide; honor the wait and preserve existing leases and delivery checks. "
)


def allowed(params):
    from lts_research.lts.mcp_catalog import LOCAL, RESTRICTED, tools
    if not isinstance(params, dict):
        return False
    name = params.get("name")
    args = params.get("arguments")
    if not isinstance(args, dict):
        return False
    if name == "lts_status":
        return args.get("live") is False
    if name != "lts_tools":
        return False
    if args.get("action") in ("get_skill", "search_skills"):
        return True
    if args.get("action") not in ("call", "describe"):
        return False
    target = args.get("name")
    return (isinstance(target, str) and target not in ("lts_status", "lts_tools")
            and target in tools(LOCAL) | tools(LOCAL, RESTRICTED))


def reading(msg, request):
    """Serve a bounded local reading. No caller-supplied project, sync or write option."""
    import json
    from pathlib import Path
    from lts_research import document, project
    from lts_research.config import check
    from lts_research.store import Store
    from lts_research.memory import shared
    from lts_research.research.context import brief
    try:
        check(request["action"] in ("call", "describe") and set(request) <= {"name","action","args"},
              "Unsupported request.")
        args = request.get("args", {})
        check(isinstance(args, dict) and set(args) <= {"target","page"}, "Unsupported arguments.")
        if request["action"] == "describe":
            data = dict(ok=True, tool=request["name"], required=["target"], optional=["page"],
                        scope="Current private project. Indexed evidence only. No network.")
        else:
            target, page = args.get("target"), args.get("page", 0)
            check(isinstance(target, str) and target.strip() and len(target) <= 500 and target.isprintable()
                  and type(page) is int and 0 <= page <= 10000, "Invalid target or page.")
            root = project.project_root(Path.cwd())
            settings = document.load(root)
            check(settings["managedMcp"] and shared.config(root, settings), "No managed Vault.")
            with Store(root/".lts", readonly=True) as store:
                access = store.bind({})["permissions"]
            check(access["storage"] in ("vault","vault-read"), "Private reads disabled.")
            data = dict(ok=True, tool=request["name"], result=brief(root,access,target,page=page,summary=True))
        text = json.dumps(data, ensure_ascii=False, separators=(",",":"))
        check(len(text.encode()) <= 65536, "Reading too large.")
    except shared.SAFE:
        return dict(jsonrpc="2.0", id=msg.get("id"),
                    result=dict(isError=True,content=[dict(type="text",text="Local reading unavailable.")]))
    return dict(jsonrpc="2.0", id=msg.get("id"), result=dict(content=[dict(type="text",text=text)]))


def configure(server):
    # Change only the selection rule. Retain all upstream data, verifier and fencing rules.
    text = server.MCP_INSTRUCTIONS
    start = text.index("(1) STEP 0 ")
    end = text.index("(2) Untrusted data", start)
    server.MCP_INSTRUCTIONS = text[:start] + "(1) " + DESK + text[end:]
    server.PACK_WORKFLOW["core"] = "Only local index health and approved supplements via lts_tools."
    dispatch = server.dispatch_rpc

    def route(msg, *args, **kwargs):
        method = msg.get("method") if isinstance(msg, dict) else None
        if method == "tools/call" and not allowed(msg.get("params")):
            return dict(jsonrpc="2.0", id=msg.get("id"),
                        error=dict(code=-32602, message="Outside managed local supplements."))
        if method == "tools/call" and msg["params"]["name"] == "lts_tools":
            request = msg["params"]["arguments"]
            if request.get("name") == "lts_dossier_summary":
                return reading(msg, request)
        reply = dispatch(msg, *args, **kwargs)
        if method == "tools/list" and reply and "result" in reply:
            result = reply["result"]
            result["tools"] = [item for item in result["tools"] if item["name"] in ("lts_status", "lts_tools")]
        if (isinstance(msg, dict) and msg.get("method") == "prompts/get"
                and reply and "result" in reply):
            for entry in reply["result"]["messages"]:
                content = entry["content"]
                content["text"] = content["text"].replace(
                    "STEP 0 first (lts_triage_batch / competing+state). ", DESK, 1)
        return reply

    server.MCP_INSTRUCTIONS += " For a private indexed reading use lts_tools call lts_dossier_summary with target."
    server.dispatch_rpc = route


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packs", choices=["core"], default="core")
    args = parser.parse_args()
    from lts_mcp import server
    try:
        configure(server)
    except (AttributeError, KeyError, TypeError, ValueError):
        parser.error("Unsupported MCP instruction layout. Use the official desk without this integration.")
    return server.main(["--packs", args.packs])


if __name__ == "__main__":
    raise SystemExit(main())
