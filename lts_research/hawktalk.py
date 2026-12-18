"""Only lts_find_problems over a dedicated, local lts-mcp session."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from contextlib import closing, ExitStack
from hashlib import file_digest
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock

from .config import ConfigError, check, parse
from .ledger import canonical


class Hawktalk:
    name = "hawktalk"
    detail_available = False

    def __init__(self, path, python=sys.executable):
        self.path, self.python = Path(path), Path(python).resolve()
        self.lock, self.serial = Lock(), 0

    def __enter__(self):
        with ExitStack() as stack:
            folder = Path(stack.enter_context(TemporaryDirectory()))
            copy = folder / "provider.sqlite"
            with closing(sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True)) as src:
                check(src.execute("SELECT 1 FROM sqlite_schema WHERE name='problems'").fetchone(),
                      "Expected a prepared Hawktalktech database.")
                with closing(sqlite3.connect(copy)) as dest:
                    src.backup(dest)
            with copy.open("rb") as f:
                self.pin = file_digest(f, "sha256").hexdigest()
            self.revision = "backup-" + self.pin
            env = {k: v for k, v in os.environ.items()
                   if k.upper() in ("SYSTEMROOT", "WINDIR", "TMP", "TEMP", "PATH", "SYSTEMDRIVE")}
            env.update(LTS_DB=str(copy), LTS_TEAM_DIR=str(folder), USERPROFILE=str(folder), HOME=str(folder),
                       LTS_SITE="http://127.0.0.1:1", LTS_WIKI="http://127.0.0.1:1")
            self.reader = stack.enter_context(ThreadPoolExecutor(max_workers=1))
            self.process = subprocess.Popen([str(self.python), "-I", "-B", "-m", "lts_mcp.server",
                                             "--role", "solver"], stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                            env=env, cwd=folder)
            stack.callback(self._stop)
            info = self._call("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                                 clientInfo=dict(name="lts-research", version="1")))
            server = info["serverInfo"]
            check(server["name"] == "lts-mcp" and server["version"] in ("0.1.4", "0.1.9"),
                  "Unsupported lts-mcp.")
            self._call("notifications/initialized", {}, notify=True)
            tools = self._call("tools/list", {})["tools"]
            check(any(t["name"] == "lts_find_problems" for t in tools), "Search unavailable.")
            self.stack = stack.pop_all()
        return self

    def _stop(self):
        p = self.process
        try:
            p.stdin.close()
            p.wait(timeout=3)
        except (BrokenPipeError, subprocess.TimeoutExpired):
            p.kill()
            p.wait()
        finally:
            p.stdout.close()

    def __exit__(self, *exc):
        self.stack.close()

    def _call(self, method, params, notify=False):
        with self.lock:
            self.serial += 1
            msg = dict(jsonrpc="2.0", method=method, params=params)
            if not notify:
                msg["id"] = self.serial
            self.process.stdin.write(canonical(msg) + b"\n")
            self.process.stdin.flush()
            if notify:
                return
            try:
                line = self.reader.submit(self.process.stdout.readline, 8 << 20).result(timeout=15)
            except TimeoutError as exc:
                self.process.kill()
                raise ConfigError("Local provider timeout.") from exc
            reply = parse(line)
            check(reply["id"] == self.serial and "result" in reply and not reply["result"].get("isError"),
                  "Local provider rejected the request.")
            return reply["result"]

    def current(self):
        return self.pin

    def search(self, query, offset, size):
        if not query.strip():
            return dict(rows=[], total=0, more=False)
        check(offset + size <= 100, "Hawktalktech exposes only the first 100 rows.")
        args = dict(query=query, kind="all", unflagged_only=False, unclaimed_only=False,
                    unsolved_only=False, limit=offset + size)
        result = self._call("tools/call", dict(name="lts_find_problems", arguments=args))
        data = parse(result["content"][0]["text"])
        total = data["total_matched"]
        items = data["items"]
        check(type(total) is int and total >= 0 and len(items) == min(total, offset + size)
              and data["count"] == len(items), "Incomplete provider page.")
        rows = [dict(id=r["id"], decl=None, source=r["source"], status=r["kind"],
                     record=r) for r in items[offset:]]
        return dict(rows=rows, total=total, more=offset + size < total)
