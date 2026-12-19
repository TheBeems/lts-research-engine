"""Opt-in signed-in model discovery. Never request a login, thread, turn or tool call."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tomllib

from .codex_preview import communicate, temporary_home
from .config import ConfigError, check


def command(binary, config):
    flags = {"features.plugins": "false", "features.skip_host_skill_discovery": "true",
             "features.plugin_hooks": "false", "features.apps": "false", "features.memories": "false",
             "features.js_repl": "false", "features.shell_tool": "false", "agents.enabled": "false",
             "web_search": '"disabled"', "sandbox_mode": '"read-only"', "approval_policy": '"never"'}
    for key in config.get("mcp_servers", {}):
        check(re.fullmatch(r"[a-zA-Z0-9_-]+", key), "Unsupported server key. Use isolated preview.")
        flags[f"mcp_servers.{key}.enabled"] = "false"
    return [binary, "app-server", *[v for k, value in flags.items() for v in ("-c", k+"="+value)]]


def catalogue(team, call):
    call(0, "initialized", {})
    account = call(2, "account/read", {"refreshToken": False}).get("account")
    check(account and account.get("type") == "chatgpt", "A signed-in ChatGPT runtime is required.")
    servers = call(3, "mcpServerStatus/list", {})
    check(not servers.get("nextCursor") and all(s["tools"] == {} for s in servers["data"]),
          "Unexpected or incomplete tool inventory.")
    available = {}
    params = {"includeHidden": False}
    cursors = set()
    for page in range(8):
        result = call(4+page, "model/list", params.copy())
        for model in result["data"]:
            key = model["id"]
            check(isinstance(key, str) and key and key not in available, "Invalid model catalogue.")
            available[key] = [e["reasoningEffort"] for e in model["supportedReasoningEfforts"]]
        cursor = result.get("nextCursor")
        if cursor is None:
            break
        check(isinstance(cursor, str) and cursor and cursor not in cursors, "Invalid model cursor.")
        cursors.add(cursor)
        params["cursor"] = cursor
    else:
        raise ConfigError("Incomplete model catalogue.")
    roster = {"lead": team["lead"], **team["specialists"]}
    blocked = [role for role, w in roster.items() if w["reasoningEffort"] not in available.get(w["model"], [])]
    selected = {w["model"] for w in roster.values()}
    return dict(source="signed-in", modelCount=len(available), launch=False, runtimeIsolation="unverified",
                models={k: v for k, v in available.items() if k in selected}, unsupported=blocked,
                catalogueMatch=not blocked, activeMcpTools=0)


def signed_in(team, *, read_limits=False):
    binary = os.environ.get("CODEX_APP_RUNTIME_CLI_PATH") or shutil.which("codex")
    check(binary and Path(binary).is_absolute() and Path(binary).is_file(), "Select a trusted Codex runtime.")
    home = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex").resolve()
    path = home/"config.toml"
    settings = tomllib.loads(path.read_text("utf-8-sig")) if path.is_file() else {}
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CODEX_", "OPENAI_"))}
    env["CODEX_HOME"] = str(home)

    def inspect(call, init):
        check(Path(init["codexHome"]).resolve() == home, "Unexpected Codex home.")
        result = catalogue(team, call)
        if read_limits:
            try:
                result["rateLimits"] = call(12, "account/rateLimits/read", {})
            except ConfigError:
                result["rateLimits"] = None
        return result

    with temporary_home() as folder:
        proc = subprocess.Popen(command(binary, settings), cwd=folder, env=env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        return communicate(proc, inspect)
