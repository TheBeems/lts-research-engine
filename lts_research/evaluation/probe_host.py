"""Isolated stdio adapter for tool-free effort experiments."""
from contextlib import contextmanager
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
from threading import Thread
from time import monotonic
import tomllib

from lts_research.codex_preview import runtime_binary, temporary_home
from lts_research.config import ConfigError, check, parse
from lts_research.host import catalogue, command
from lts_research.ledger import canonical, digest
from lts_research.research.meter import counters, values


class ProbeHost:
    turn_timeout = 90
    deadline = None
    on_usage = None
    on_event = None

    def __init__(self, process, folder):
        self.proc, self.cwd = process, str(folder)
        self.messages = Queue()
        self.number = 0
        self.active = None

    def read(self):
        try:
            for line in self.proc.stdout:
                self.messages.put(parse(line))
        finally:
            self.messages.put(None)

    def send(self, method, params, notify=False):
        body = dict(jsonrpc="2.0", method=method, params=params)
        if not notify:
            self.number += 1
            body["id"] = self.number
        self.proc.stdin.write(canonical(body) + b"\n")
        self.proc.stdin.flush()

    def receive(self, deadline, *, drain=False):
        try:
            if self.deadline is not None:
                deadline = min(deadline, self.deadline)
            delay = deadline - monotonic()
            check(delay > 0, "Expired probe.")
            msg = self.messages.get(timeout=delay)
        except Empty as exc:
            if drain and (self.deadline is None or monotonic() < self.deadline):
                return False
            raise ConfigError("Host timeout.") from exc
        check(msg and "error" not in msg, "Host unavailable.")
        method = msg.get("method")
        if not method:
            check(msg.get("id") == self.number and "result" in msg, "Unknown host reply.")
            return msg["result"]
        check("id" not in msg and method not in ("model/rerouted", "model/changed", "turn/failed", "error",
                                                "thread/compacted"),
              "Unexpected request or host error.")
        if method in ("item/started", "item/completed", "turn/started", "turn/completed",
                      "thread/tokenUsage/updated"):
            self.observe(method, msg["params"])

    def call(self, method, params):
        check(self.deadline is None or monotonic() < self.deadline, "Expired probe.")
        self.send(method, params)
        deadline = monotonic() + 30
        while (result := self.receive(deadline)) is None:
            pass
        return result

    def initialize(self, home, models, efforts, roster=None):
        init = self.call("initialize", dict(clientInfo=dict(name="lts_effort", version="1"),
                                            capabilities=dict(experimentalApi=True)))
        check(Path(init["codexHome"]).resolve() == home, "Unexpected Codex home.")
        def rpc(n, method, params):
            if n:
                return self.call(method, params)
            self.send(method, params, True)
        team = [dict(model=m, reasoningEffort=efforts[0]) for m in models]
        result = catalogue(roster or dict(lead=team[0], specialists={str(i): w for i, w in enumerate(team[1:])}), rpc)
        self.available_models = result["models"]
        check(all(set(efforts) <= set(result["models"].get(m, []))
                  for m in models), "Required effort unavailable.")

    def limits(self):
        return self.call("account/rateLimits/read", {})

    def start(self, model, effort, instructions):
        r = self.call("thread/start", dict(model=model, cwd=self.cwd, ephemeral=True,
            config={"model_reasoning_effort": effort}, sandbox="read-only", approvalPolicy="never",
            developerInstructions=instructions, allowProviderModelFallback=False,
            serviceTier="default", useSearchMcp=False))
        thread = r["thread"]
        check(r["sandbox"] == dict(type="readOnly", networkAccess=False) and
              r["approvalPolicy"] == "never" and r["serviceTier"] == "default" and
              thread["ephemeral"] is True and not any(thread.get(k) for k in (
                  "parentThreadId", "attachedToThreadId", "forkedFromId", "turns", "preview")),
              "Unexpected thread access or prior context.")
        check(r["model"] == model and r["reasoningEffort"] == effort and
              r["thread"]["model"] == model and r["thread"]["reasoningEffort"] == effort,
              "Start mismatch.")
        return r["thread"]["id"]

    def observe(self, method, data):
        turn = self.active
        check(turn and data["threadId"] == turn["thread"], "Unbound event.")
        if self.on_event and not method.startswith("item/"):
            self.on_event(dict(method=method, params=data))
        if method == "turn/started":
            check(not turn.get("started"), "Duplicate turn.")
            turn.update(started=data["turn"]["id"])
            return
        tid = data["turn"]["id"] if method == "turn/completed" else data["turnId"]
        check(tid and tid == turn.get("started"), "Wrong turn.")
        if method.startswith("item/"):
            item = data["item"]
            check(item["type"] in ("reasoning", "agentMessage", "userMessage"), "Unexpected item.")
            if item["type"] == "agentMessage" and method == "item/completed":
                turn["answer"] += item["text"]
                turn["terminalUsage"] = False
        elif method == "turn/completed":
            check(data["turn"]["status"] == "completed", "Unfinished turn.")
            turn["done"] = True
        else:
            raw = data["tokenUsage"]["total"]
            u = counters(raw)
            if "last" in turn:
                u.delta(turn["last"])
            turn.update(last=u, totals=dict(**values(u), reasoning=raw["reasoningOutputTokens"]))
            if self.on_usage:
                self.on_usage(dict(turn=digest(canonical([turn["thread"], tid])),
                                   cumulative=turn["totals"].copy()))
            # Only a receipt after the last answer or completion can close this tool-free turn.
            turn["terminalUsage"] = bool(turn.get("done") or turn.get("answer"))
            if turn["limit"] is not None and u.input - u.cached + u.output > turn["limit"]:
                self.interrupt()
                raise ConfigError("Token ceiling exceeded.")

    def interrupt(self):
        row = self.active
        if row and row.get("started") and not row.get("done") and not row.get("cancelled"):
            row["cancelled"] = True
            self.send("turn/interrupt", dict(threadId=row["thread"], turnId=row["started"]))

    def turn(self, thread, model, effort, prompt, limit):
        check(self.active is None, "Close the interrupted host before another turn.")
        self.active = row = dict(thread=thread, answer="", limit=limit)
        params = dict(threadId=thread, model=model, input=[dict(type="text", text=prompt)])
        if effort is not None:
            params["effort"] = effort
        tid = self.call("turn/start", params)["turn"]["id"]
        deadline = monotonic() + self.turn_timeout
        while not row.get("done"):
            check(self.receive(deadline) is None, "Stray reply.")
        r = self.call("thread/read", dict(threadId=thread, includeTurns=False))["thread"]
        check(r["id"] == thread and row["started"] == tid, "Thread or turn mismatch.")
        # A settings reply is not a usage barrier. Keep the turn bound while draining.
        deadline = monotonic() + 5
        while not row.get("terminalUsage"):
            check(self.receive(deadline) is None, "Missing terminal usage.")
        while True:
            check(monotonic() + 0.25 < deadline, "Unsettled host stream.")
            if self.receive(monotonic() + 0.25, drain=True) is False:
                break
        check(self.deadline is None or monotonic() < self.deadline, "Expired probe.")
        self.active = None
        return dict(id=tid, model=r["model"], effort=r["reasoningEffort"],
                    answer=row["answer"], totals=row["totals"])


@contextmanager
def connect(models, efforts=("high", "medium", "low", "max"), *, roster=None):
    binary = runtime_binary()
    home = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex").resolve()
    conf = home/"config.toml"
    config = tomllib.loads(conf.read_text("utf-8-sig")) if conf.is_file() else {}
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CODEX_", "OPENAI_"))}
    env["CODEX_HOME"] = str(home)
    with temporary_home() as folder:
        proc = subprocess.Popen(command(binary, config) + ["-c", 'service_tier="default"'],
            cwd=folder, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            host = ProbeHost(proc, folder)
            Thread(target=host.read, daemon=True).start()
            host.initialize(home, models, efforts, roster)
            yield host
        finally:
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            proc.stdout.close()
