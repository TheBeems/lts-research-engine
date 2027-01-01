"""Generate and inspect an isolated Codex project. No login, thread or turn requests."""
from contextlib import contextmanager
from time import sleep
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from difflib import unified_diff
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import tomllib

from .config import ConfigError, check, parse, validated
from .ledger import canonical, digest

BASE = Path(__file__).with_name("templates")
CODEX = BASE / "codex"
SKILLS = BASE.parent / "skill_data"
if not SKILLS.is_dir():
    SKILLS = BASE.parent.parent / ".agents/skills"
CONFIG = ".codex/config.toml"


def generate(team):
    settings = validated("team", team)
    lead, slots = settings["lead"], settings["maxActiveAgents"] - 1
    model, effort = lead["model"], lead["reasoningEffort"]
    base = (CODEX / "config.toml").read_text("utf8")
    defaults = tomllib.loads(base)
    conf = base.replace(f'model = "{defaults["model"]}"', f'model = "{model}"', 1)
    conf = conf.replace(f'model_reasoning_effort = "{defaults["model_reasoning_effort"]}"',
                        f'model_reasoning_effort = "{effort}"', 1)
    if slots:
        field = "max_concurrent_threads_per_session"
        conf = conf.replace(f'{field} = {defaults["agents"][field]}', f'{field} = {slots}')
    else:
        conf = conf.split("[agents]")[0] + "[agents]\nenabled = false\n"
    files = {CONFIG: conf, "AGENTS.md": (CODEX / "AGENTS.md").read_text("utf8")}
    if slots:
        for role, worker in sorted(settings["specialists"].items()):
            path = ".codex/agents/lts_" + role + ".toml"
            raw = (CODEX / "agents" / Path(path).name).read_text("utf8")
            template = tomllib.loads(raw)
            check(template["name"] == "lts_" + role, "Wrong agent template.")
            for key, field in (("model", "model"), ("model_reasoning_effort", "reasoningEffort")):
                raw = raw.replace(f'{key} = "{template[key]}"', f'{key} = "{worker[field]}"', 1)
            if role == "strategist" and not worker["allowOpeningPlan"]:
                raw = raw.replace("Compare distinct routes for an exceptional goal or a concrete blocker.",
                                  "Compare routes only for an assigned concrete blocker.")
            files[path] = raw
    validate(files, settings)
    return files


def validate(files, team):
    config = tomllib.loads(files[CONFIG])
    slots = team["maxActiveAgents"] - 1
    check(config["agents"]["enabled"] is bool(slots)
          and config["agents"].get("max_concurrent_threads_per_session", 0) == slots,
          "Unexpected concurrency.")
    roster = team["specialists"] if slots else {}
    expected = {".codex/agents/lts_" + name + ".toml" for name in roster}
    check(set(files) == expected | {CONFIG, "AGENTS.md"}, "Unexpected project files.")
    for name, worker in {"lead": team["lead"], **roster}.items():
        data = config if name == "lead" else tomllib.loads(files[".codex/agents/lts_" + name + ".toml"])
        check(name == "lead" or data["name"] == "lts_" + name, "Wrong agent name.")
        check(data["model"] == worker["model"] and data["model_reasoning_effort"] == worker["reasoningEffort"],
              "Worker override mismatch.")
        check(not data.get("mcp_servers") and not data.get("tools"), "Inherited tools require isolation.")


def changes(files, existing):
    # Compare digests without printing user settings, secrets or unrelated local instructions.
    def manifest(contents):
        return [k + " " + digest(v.encode()) + "\n" for k, v in sorted(contents.items())]
    previous = {}
    if existing is not None:
        agents = existing / ".codex" / "agents"
        additional = {str(f.relative_to(existing).as_posix()) for f in agents.glob("*.toml")}
        for key in set(files) | additional:
            path = existing / key
            if path.is_file():
                previous[key] = path.read_text("utf8")
    return "".join(unified_diff(manifest(previous), manifest(files), "existing", "staged"))


def stage(files, folder):
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, value in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(value)


def assess(files, team, actual, available, inherited):
    validate(files, team)
    desired = tomllib.loads(files[CONFIG])
    reasons = []
    for field in ("model", "model_reasoning_effort"):
        if actual.get(field) != desired[field]:
            reasons.append("lead " + field + " mismatch")
    for field, value in desired["agents"].items():
        if (actual.get("agents") or {}).get(field) != value:
            reasons.append("agent " + field + " mismatch")
    if inherited or actual.get("mcp_servers") or actual.get("tools"):
        reasons.append("inherited tools")
    for role, worker in {"lead": team["lead"], **team["specialists"]}.items():
        if worker["reasoningEffort"] not in available.get(worker["model"], ()):
            reasons.append("unsupported " + role)
    return dict(blockers=reasons, settingsMatch=not reasons, launch=False,
                namedAgents="staged overrides only", runtimeIsolation="unverified")


@contextmanager
def temporary_home():
    # Windows may retain a directory handle briefly after the app-server exits.
    directory = TemporaryDirectory()
    try:
        yield directory.name
    finally:
        for i in range(48):
            try:
                directory.cleanup()
                break
            except PermissionError:
                if i == 47:
                    raise
                sleep(0.25)


def runtime_binary():
    """Resolve the same executable for isolated, signed-in and metered requests."""
    binary = os.environ.get("CODEX_APP_RUNTIME_CLI_PATH")
    if binary is None:
        binary = shutil.which("codex")
    check(binary and Path(binary).is_absolute() and Path(binary).is_file(), "Select a trusted Codex runtime.")
    return binary


def probe(files, team):
    """Ask the installed host to parse only a temporary home. Fail closed on uncertainty."""
    binary = runtime_binary()
    with temporary_home() as tmp:
        folder = Path(tmp) / "stage"
        stage(files, folder)
        home = folder / ".codex"
        env = {k: v for k, v in os.environ.items()
               if k.upper() in ("SYSTEMROOT", "WINDIR", "TMP", "TEMP", "PATH", "SYSTEMDRIVE", "COMSPEC")}
        env.update(CODEX_HOME=str(home), HOME=tmp, USERPROFILE=tmp)
        proc = subprocess.Popen([binary, "app-server", "--strict-config", "--listen", "stdio://"],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                cwd=Path(tmp).parent, env=env)

        def inspect(call, init):
            check(Path(init["codexHome"]).resolve() == home.resolve(), "Unisolated host.")
            call(0, "initialized", {})
            config = call(2, "config/read", {"includeLayers": False})["config"]
            models = call(3, "model/list", {"includeHidden": False})
            available = {m["id"]: [e["reasoningEffort"] for e in m["supportedReasoningEfforts"]]
                         for m in models["data"]}
            result = assess(files, team, config, available, config.get("mcp_servers"))
            return dict(result, modelCount=len(available), moreModels=bool(models.get("nextCursor")),
                        configuredServers=len(config.get("mcp_servers") or {}))
        return communicate(proc, inspect)


def communicate(proc, inspect):
    """Bound each read-only RPC and reap the host, including on invalid replies."""
    def rpc(number, method, params):
        body = dict(jsonrpc="2.0", method=method, params=params)
        if number:
            body["id"] = number
        proc.stdin.write(canonical(body) + b"\n")
        proc.stdin.flush()
        if not number:
            return
        while raw := proc.stdout.readline():
            reply = parse(raw)
            if reply.get("id") == number:
                check("result" in reply, "Codex capability request failed.")
                return reply["result"]
        raise ConfigError("Host closed during discovery.")

    with ThreadPoolExecutor(1) as pool:
        def call(*args):
            return pool.submit(rpc, *args).result(timeout=12)
        try:
            init = call(1, "initialize", dict(clientInfo=dict(name="lts_research", title="LTS", version="1"),
                                              capabilities=dict(experimentalApi=True)))
            return inspect(call, init)
        except TimeoutError as exc:
            proc.kill()
            raise ConfigError("Codex capability timeout.") from exc
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            proc.stdout.close()
