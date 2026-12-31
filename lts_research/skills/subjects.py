"""Subject discovery. No project writes, credentials or assignment requests."""
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import HTTPRedirectHandler, Request, build_opener
from lts_research.lts.network import attempt

BASE = "https://lefttosolve.com"
NAMES = dict(math="Mathematics", physics="Physics", biology="Biology",
             cs="Computer science", chemistry="Chemistry", neurology="Neurology")
SUBJECTS = tuple(NAMES)


def guide(key):
    if key not in NAMES:
        raise ValueError("Unknown subject")
    return BASE + ("/neurology" if key == "neurology" else f"/{key}.txt")


def contract(key):
    return BASE + f"/{key}/verify" if key in ("physics", "biology") else guide(key)


class Sections(HTMLParser):
    def __init__(self):
        super().__init__()
        self.keys = set()

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "a" and "domain" in (data.get("class") or "").split():
            path = data.get("href") or ""
            if path in ("/", "/#problems", "#problems"):
                self.keys.add("math")
            elif re.fullmatch("/[a-z][a-z0-9-]{0,47}", path):
                self.keys.add(path[1:])


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    request = Request(url, headers={"User-Agent": "lts-research-engine/0.1 (public subject discovery)"})
    with attempt("desk","read",10) as measured, build_opener(NoRedirect).open(request, timeout=10) as response:
        measured.http(response)
        body = response.read(4_000_001)
        if len(body) > 4_000_000 or not body.strip():
            raise ValueError("Invalid response")
        return body.decode()


def discover(read=fetch, previous=None, disabled=()):
    previous = previous or {}
    disabled = set(disabled) | {k for k, v in previous.items() if v.get("status") == "disabled"}
    page = Sections()
    try:
        page.feed(read(BASE + "/"))
    except (OSError, ValueError):
        page.keys.clear()
    now = datetime.now(timezone.utc).isoformat()
    result = {}
    for key in sorted(page.keys | set(previous) | set(NAMES)):
        if not re.fullmatch("[a-z][a-z0-9-]{0,47}", key):
            raise ValueError("Invalid subject")
        old = previous.get(key, {})
        row = dict(name=NAMES.get(key, key), lastSeen=old.get("lastSeen"),
                   digest=old.get("digest"), source=BASE + ("/" if key == "math" else "/" + key))
        status = "blocked"
        if key in page.keys:
            row["lastSeen"] = now
            status = "discovered"
            if key in NAMES and key not in disabled:
                row["guide"] = guide(key)
                row["contract"] = contract(key)
                try:
                    data = read(guide(key))
                    if contract(key) != guide(key):
                        data += "\n" + read(contract(key))
                    if key != "neurology" and not data.startswith("YOUR FOCUS: " + NAMES[key].upper()):
                        raise ValueError("Unexpected guide")
                    if key == "neurology" and "tools/oma.sh next --problem" not in data:
                        raise ValueError("Unknown procedure")
                    digest = sha256(data.encode()).hexdigest()
                    if old.get("digest") and digest != old["digest"]:
                        row["pendingDigest"] = digest
                        status = "validating"
                    else:
                        row["digest"] = digest
                        status = "ready" if key == "math" else "limited"
                except (OSError, ValueError):
                    status = "blocked"
        row["status"] = "disabled" if key in disabled else status
        result[key] = row
    return result


def check_refresh(args):
    """A public registry refresh must not override an offline profile."""
    from lts_research import project
    from lts_research.config import check
    from lts_research.store import Store
    if not args.refresh:
        return
    root = args.project or Path.cwd()
    if args.project or (root / ".lts/project.json").exists():
        settings = project.settings(project.project_root(root))
    elif args.config_dir:
        settings = args.config_dir
    else:
        return
    with Store(settings, readonly=True) as db:
        check(db.bind({})["permissions"]["network"] is True, "Public network access is disabled.")


def commands(groups):
    actions = groups.add_parser("subjects").add_subparsers(dest="action", required=True)
    registry = actions.add_parser("registry", help="preview or explicitly refresh public guides")
    registry.add_argument("--refresh", action="store_true")
    registry.add_argument("--previous", type=Path)
    registry.add_argument("--disable", action="append", default=[])
    actions.add_parser("handoff").add_argument("input", type=Path)
    actions.add_parser("file-package", help="identify a CS answer folder without executing it").add_argument("folder")
    for action in ("plan", "record", "screen", "evaluate", "shadow", "cycle"):
        actions.add_parser(action).add_argument("input", type=Path)
    actions.add_parser("search").add_argument("tag")
    actions.add_parser("report")
    return actions


def execute(args):
    from lts_research.config import check, parse
    if args.action == "file-package":
        from lts_research.lts.file_witness import describe
        return describe(args.project, args.folder)
    if hasattr(args, "input"):
        data = parse(args.input.read_text(encoding="utf-8-sig"))
        check(isinstance(data, dict), "Expected an object.")
    if args.action == "shadow":
        from lts_research.evaluation.subject_evolve import shadow
        return shadow(data["primary"], data["alternative"])
    if args.action in ("record", "screen", "report", "search", "evaluate", "cycle") or (args.action == "plan" and args.project):
        from lts_research.memory.subject_vault import execute as vault_action
        return vault_action(args, data if hasattr(args, "input") else {})
    if args.action == "plan":
        from lts_research.skills.subject_planner import plan
        return plan(data)
    if args.action == "handoff":
        from lts_research.skills.procedures import handoff
        return handoff(data)
    check_refresh(args)
    prior = parse(args.previous.read_text(encoding="utf-8-sig")) if args.previous else {}
    check(isinstance(prior, dict) and all(isinstance(row, dict) for row in prior.values()),
          "Invalid registry snapshot.")
    result = discover(fetch if args.refresh else lambda _: "", prior, args.disable)
    from lts_research.skills.procedures import PROCEDURES
    for key, spec in PROCEDURES.items():
        result[key].update(routes=spec.routes, checks=spec.checks, skill=spec.skill,
                           methods=spec.methods, required=spec.required,
                           dependencies=["official desk", "assigned verifier"])
    return result
