"""Browser UI bound to one loopback address, one process and a private URL."""
from argparse import ArgumentTypeError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import secrets
import sqlite3

from .config import HOST_LIMIT
from .config import MODELS, ConfigError, check, fields, parse
from .editor import positive
from .ledger import canonical
from .store import Store, config_home
from .workspace import Workspace

ASSETS = {"/":"index.html", "/app.js":"app.js", "/ui.css":"ui.css", "/labels.js":"labels.js",
          "/teams.js":"teams.js", "/views.js":"views.js", "/shared.js":"shared.js"}
TYPES = {".html":"text/html", ".js":"text/javascript", ".css":"text/css"}
MAX_BODY = 128 * 1024


class Browser(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, *args):
        pass

    def send(self, code, payload=b"", kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind+"; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; "
                         "connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
                         "form-action 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.headers.get_all("Host") != [self.server.host] or self.path not in ASSETS:
            return self.send(404)
        path = Path(__file__).with_name("web")/ASSETS[self.path]
        self.send(200, path.read_bytes(), TYPES[path.suffix])

    def do_POST(self):
        if (self.path != "/api" or self.headers.get_all("Host") != [self.server.host]
                or self.headers.get_all("Origin") != [self.server.origin]
                or self.headers.get_all("Content-Type") != ["application/json"]
                or self.headers.get("Transfer-Encoding") is not None
                or not secrets.compare_digest(self.headers.get("X-Session", "").encode(), self.server.key.encode())):
            return self.send(403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                return self.send(413)
            request = parse(self.rfile.read(length))
            fields(request, ("action", "data"))
            check(isinstance(request["data"], dict), "Invalid input.")
            with Store(self.server.directory) as db:
                response = self.server.workspace.call(db, request["action"], request["data"])
            payload = canonical(response)
        except ConfigError as exc:
            return self.send(400, canonical({"error": str(exc)}))
        except (ValueError, KeyError, TypeError, RecursionError, OSError, sqlite3.Error):
            return self.send(400, canonical({"error": "Check the selected settings and data."}))
        self.send(200, payload)


def create(directory, port=0, workspace=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), Browser)
    server.directory = directory
    server.workspace = workspace or Workspace()
    server.key = secrets.token_urlsafe(32)
    server.host = "127.0.0.1:" + str(server.server_port)
    server.origin = "http://" + server.host
    return server


def port_number(raw):
    value = int(raw)
    if not 0 <= value <= 65535:
        raise ArgumentTypeError("Port must be 0–65535.")
    return value


def commands(groups):
    cmd = groups.add_parser("ui", help="open a private, local browser workspace")
    cmd.add_argument("--port", type=port_number, default=0)
    cmd.add_argument("--snapshot", type=Path, help="pinned local JSON, default synthetic demo")
    cmd.add_argument("--vault", type=Path, help="read-only history directory")
    cmd.add_argument("--evidence", type=Path, help="offline verification replay document")
    cmd.add_argument("--limit", type=positive, default=HOST_LIMIT, help="simulated host capacity")
    cmd.add_argument("--unavailable-model", choices=MODELS, action="append", default=[])


def execute(args):
    workspace = Workspace(snapshot=args.snapshot, vault=args.vault, evidence=args.evidence,
                          limit=args.limit, unavailable=args.unavailable_model)
    with create(args.config_dir or config_home(), args.port, workspace) as server:
        print(server.origin+"/#"+server.key, flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
