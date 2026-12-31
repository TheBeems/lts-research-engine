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
