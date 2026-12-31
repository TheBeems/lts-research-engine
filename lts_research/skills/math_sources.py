"""Read-only public literature discovery with an explicitly refreshed local snapshot.

No proof, skill change, research assignment or verification is inferred from a match.
The only remote requests are fixed public repository metadata and revision-pinned files.
"""
import base64
from hashlib import sha1
import html
import re
from pathlib import Path
from time import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.parse import quote

from lts_research import project, journey
from lts_research.config import ConfigError, check, parse
from lts_research.lts.github_backoff import Cooldown, refusal
from lts_research.lts.network import attempt
from lts_research.lts.github_evidence import authorize_read
from lts_research.ledger import canonical, digest
from lts_research.store import Store

REPO = "openai/math"
API = "https://api.github.com/repos/" + REPO + "/"
DIRECTORY = "workspace/openai-math"
CURRENT = DIRECTORY + "/current.json"
FILES = ("CONTENTS.md", "history.md", "lean/formalization.yaml", "README.md")
MAX_BLOB = 2_000_000
MAX_RESPONSE = 3_000_000
MAX_SNAPSHOT = 8_000_000
MAX_AGE = 86400
HEX = re.compile(r"[0-9a-f]{40}")
PAPER = re.compile(r"preprints/[A-Za-z0-9_-][A-Za-z0-9_.()-]*/[A-Za-z0-9_-][A-Za-z0-9_.()-]*\.pdf")
TRACE = re.compile(r"reasoning_traces/[A-Za-z0-9_.-]+\.pdf")
FAMILY = re.compile(r'^\s*(?:<a name="family-\d{3}"></a>)?\*\*(\d{3})\.\s+(.+?)\*\*\s*(.*)$')
PAPER_LINE = re.compile(r"^\s*&emsp;\[([^\]]+)\]\((preprints/[A-Za-z0-9_.()-]+/[A-Za-z0-9_.()-]+\.pdf)\)(?:\s+—\s+(.+))?\s*$")
LEAN_DOC = re.compile(r"\[Lean\]\((lean/docs/\d{3}\.md)\)")
DATE = re.compile(r"^## (.+)$")
STOP_WORDS = {"a", "an", "and", "the", "of", "on", "to", "for", "with", "in", "is",
              "de", "het", "een", "van", "voor", "en", "met", "op"}


def revision(value):
    check(isinstance(value, str) and HEX.fullmatch(value), "Expected a full public Git revision.")
    return value


def plain(value):
    # Treat source contents as untrusted data; never use embedded markup or links as commands.
    value = re.sub(r"<[^>]*>", "", value)
    value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
    return " ".join(html.unescape(value).replace("**", "").split())


def norm(value):
    return " ".join(re.findall(r"[^\W_]+", plain(value).casefold()))


def link(pin, path):
    check(isinstance(path, str) and (PAPER.fullmatch(path) or TRACE.fullmatch(path)
          or re.fullmatch(r"lean/docs/\d{3}\.md", path) or path == "history.md"), "Unsupported public catalogue link.")
    return f"https://github.com/{REPO}/blob/{revision(pin)}/{quote(path, safe='/')}"


def parse_history(text):
    check(text.startswith("# History\n"), "Unrecognized public history format.")
    events, withdrawals = [], {}
    date, section, lines = None, None, []
    for line in text.splitlines():
        match = DATE.fullmatch(line)
        heading = re.fullmatch(r"\*\*([^*]+)\*\*", line.strip())
        if match or heading:
            if date and section and lines:
                events.append(dict(date=date, section=section, summary=plain(" ".join(lines))[:1800]))
            lines = []
            if match:
                date, section = match[1], None
            else:
                section = heading[1]
        elif date and section:
            if line.strip():
                lines.append(line.strip())
            if "withdraw" in section.casefold() and line.startswith("- "):
                title = plain(line[2:]).strip("* ")
                if title:
                    withdrawals[norm(title)] = dict(title=title, date=date)
    if date and section and lines:
        events.append(dict(date=date, section=section, summary=plain(" ".join(lines))[:1800]))
    check(date and events, "No dated public history events; keep the previous snapshot.")
    return events, list(withdrawals.values())


def parse_catalogue(contents, history, formalization, readme):
    check(contents.startswith("# Mathematics manuscript collection\n")
          and "sources:" in formalization and "review:" in formalization
          and readme.startswith("# Readme"), "Unrecognized public catalogue structure.")
    events, withdrawn = parse_history(history)
    withdrawn_names = {norm(row["title"]) for row in withdrawn}
    listed = set(re.findall(r"^    id: \.\./(preprints/[^\n]+)$", formalization, re.M))
    listed = {path.strip().strip('"\'') for path in listed if PAPER.fullmatch(path.strip().strip('"\''))}
    families, papers, traces = {}, [], []
    family = None
    current = None
    paragraphs = []

    def finish():
        if current is not None:
            current["abstract"] = plain(" ".join(paragraphs))[:3200]

    for line in contents.splitlines():
        family_match = FAMILY.fullmatch(line)
        paper_match = PAPER_LINE.fullmatch(line)
        if family_match or paper_match or line.strip() == "</td>":
            finish()
            current = None
            paragraphs = []
        if family_match:
            number, title, summary = family_match.groups()
            check(number not in families, "Duplicate public result family.")
            lean = LEAN_DOC.search(summary)
            families[number] = dict(title=plain(title).rstrip("."), summary=plain(summary)[:1500],
                                    leanScope=lean[1] if lean else None)
            family = number
        elif paper_match:
            title, path, note = paper_match.groups()
            check(family and PAPER.fullmatch(path), "Unexpected paper path in catalogue.")
            current = dict(family=family, title=plain(title).strip("* "), path=path,
                           formalizationListed=path in listed,
                           withdrawn=norm(title) in withdrawn_names, catalogueNote=plain(note) if note else None)
            papers.append(current)
        elif line.lstrip().startswith("&emsp;"):
            raise ConfigError("Unsupported paper record; keep the previous snapshot.")
        elif current is not None and line.strip():
            paragraphs.append(line.strip())
    finish()
    check(families and papers and listed and len({p["path"] for p in papers}) == len(papers),
          "Empty or duplicate public manuscript catalogue.")
    for line in readme.splitlines():
        match = re.match(r"^\|\s*(\d{3})\s*\|\s*\[([^\]]+)\]\(([^)]+)\)\s*\|", line)
        if match:
            number, title, path = match.groups()
            check(TRACE.fullmatch(path), "Unsupported reasoning-summary path.")
            traces.append(dict(family=number, title=plain(title), path=path))
    return dict(families=families, papers=papers, reasoningSummaries=traces,
                history=events, withdrawals=withdrawn)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def public_get(path):
    # No credentials, arbitrary host, redirects, private search query or retry.
    check(path == "git/ref/heads/main" or any(
        re.fullmatch(r"contents/" + re.escape(name) + r"\?ref=[0-9a-f]{40}", path)
        for name in FILES), "Unsupported public source request.")
    req = Request(API + path, headers={"Accept": "application/vnd.github+json",
                                      "User-Agent": "LTS-Research-Engine-public-math"})
    try:
        with attempt("github","read",20) as measured, build_opener(NoRedirect()).open(req, timeout=20) as response:
            measured.http(response)
            raw = response.read(MAX_RESPONSE + 1)
    except HTTPError as exc:
        headers = {k.lower(): v for k, v in exc.headers.items()}
        headers[":status"] = str(exc.code)
        denied = refusal(b"", headers, time())
        if denied:
            raise denied
        raise ConfigError("Public Math source read denied or unavailable; no fallback.") from exc
    except (OSError, URLError) as exc:
        raise ConfigError("Public Math source unavailable; keep the previous snapshot.") from exc
    check(len(raw) <= MAX_RESPONSE, "Oversize public Math response.")
    return parse(raw)


def get_blob(get, pin, name):
    row = get(f"contents/{name}?ref={pin}")
    check(isinstance(row, dict) and row.get("path") == name and row.get("type") == "file"
          and row.get("encoding") == "base64" and type(row.get("size")) is int
          and 0 < row["size"] <= MAX_BLOB, "Invalid public Math file metadata.")
    try:
        raw = base64.b64decode("".join(row["content"].split()), validate=True)
    except (ValueError, TypeError) as exc:
        raise ConfigError("Invalid public Math file bytes.") from exc
    check(len(raw) == row["size"] and sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
          == revision(row.get("sha")), "Public Math file hash mismatch.")
    return raw.decode("utf-8"), dict(blob=row["sha"], sha256=digest(raw))


def snapshot_path(root, pin):
    return project.local(root, DIRECTORY + "/" + revision(pin) + ".json")


def pointer(root):
    path = project.local(root, CURRENT)
    if not path.is_file():
        return None
    check(path.stat().st_size < 100_000, "Oversize Math pointer.")
    row = parse(path.read_bytes())
    check(row.get("version") == 1 and type(row.get("checkedAt")) is int
          and row["checkedAt"] >= 0 and isinstance(row.get("sha256"), str)
          and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]), "Invalid Math pointer.")
    revision(row.get("revision"))
    return row


def read_snapshot_file(path, pin, expected=None):
    check(path.is_file() and path.stat().st_size <= MAX_SNAPSHOT, "Missing or oversized Math snapshot.")
    envelope = parse(path.read_bytes())
    check(isinstance(envelope, dict) and isinstance(envelope.get("snapshot"), dict),
          "Damaged Math snapshot; refresh from the public source.")
    payload = envelope["snapshot"]
    check(payload.get("version") == 1 and payload.get("repository") == REPO
          and payload.get("revision") == pin and envelope.get("sha256") == digest(canonical(payload))
          and (expected is None or expected == envelope["sha256"]),
          "Damaged Math snapshot; refresh from the public source.")
    return payload


def read_snapshot(root, pin=None):
    ptr = pointer(root)
    if pin is None and ptr is None:
        return None
    pin = revision(pin or ptr["revision"])
    expected = ptr["sha256"] if ptr and ptr["revision"] == pin else None
    return read_snapshot_file(snapshot_path(root, pin), pin, expected)


def changes(old, new):
    before = {p["path"]: p for p in old["papers"]} if old else {}
    after = {p["path"]: p for p in new["papers"]}
    added = sorted(after.keys()-before.keys())
    removed = sorted(before.keys()-after.keys())
    modified = sorted(p for p in before.keys() & after.keys() if before[p] != after[p]
                      or old["families"][before[p]["family"]] != new["families"][after[p]["family"]])
    return dict(added=len(added), removed=len(removed), modified=len(modified),
                addedTitles=[after[p]["title"] for p in added[:8]],
                removedTitles=[before[p]["title"] for p in removed[:8]],
                historyChanged=not old or old["sourceFiles"]["history.md"] != new["sourceFiles"]["history.md"])


def status(root, now=None):
    now = int(time()) if now is None else now
    ptr = pointer(root)
    if not ptr:
        return dict(status="absent", next="Run math-sources refresh explicitly.", networkUsed=False)
    snap = read_snapshot(root)
    age = max(0, now - ptr["checkedAt"])
    return dict(status="cached" if age < MAX_AGE else "stale", revision=snap["revision"],
                checkedAt=ptr["checkedAt"], ageSeconds=age, papers=len(snap["papers"]),
                families=len(snap["families"]), reasoningSummaries=len(snap["reasoningSummaries"]),
                withdrawals=len(snap["withdrawals"]), changes=ptr["changes"],
                latestHistory=snap["history"][:3], independentVerification=False, networkUsed=False)


def refresh(root, permissions, *, get=public_get, now=None, if_stale=False):
    now = int(time()) if now is None else now
    ptr = pointer(root)
    if if_stale and ptr and 0 <= now - ptr["checkedAt"] < MAX_AGE:
        return status(root, now)
    authorize_read(permissions)
    # Fixed, public metadata only, serialized with rate-limit handling.
    project.local(root, DIRECTORY).mkdir(mode=0o700, exist_ok=True)
    def fetch_and_save():
        # Re-read the pointer inside the serialized refresh so a slower
        # concurrent refresh cannot overwrite a newer successfully pinned main.
        ptr = pointer(root)
        if if_stale and ptr and 0 <= now - ptr["checkedAt"] < MAX_AGE:
            return status(root, now)
        old = None
        if ptr:
            # Only invalid cache contents are recoverable, not redirected or
            # non-regular paths. Resolve the path before handling corruption.
            previous = snapshot_path(root, ptr["revision"])
            check(not previous.exists() or previous.is_file(), "Invalid Math snapshot path.")
            try:
                old = read_snapshot_file(previous, ptr["revision"], ptr["sha256"])
            except ConfigError:
                # An explicit refresh reconstructs from verified public bytes.
                # Keep damaged evidence untouched if the fetch fails.
                pass
        ref = get("git/ref/heads/main")
        check(ref.get("ref") == "refs/heads/main" and ref.get("object", {}).get("type") == "commit",
              "Unexpected public Math ref.")
        pin = revision(ref["object"]["sha"])
        if old and old["revision"] == pin:
            result = old
        else:
            texts, sources = {}, {}
            for name in FILES:
                texts[name], sources[name] = get_blob(get, pin, name)
            value = parse_catalogue(*(texts[name] for name in FILES))
            result = dict(version=1, repository=REPO, revision=pin, sourceFiles=sources, **value)
        checksum = digest(canonical(result))
        path = snapshot_path(root, result["revision"])
        existing = None
        if path.exists():
            check(path.is_file(), "Invalid Math snapshot path.")
            try:
                existing = read_snapshot_file(path, result["revision"])
            except ConfigError:
                pass
        if existing is not None:
            check(existing == result, "Conflicting immutable Math revision.")
        else:
            envelope = dict(sha256=checksum, snapshot=result)
            check(len(canonical(envelope)) <= MAX_SNAPSHOT, "Math snapshot too large.")
            journey.write(root, DIRECTORY+"/"+result["revision"]+".json", envelope)
        delta = changes(old, result)
        checked = max(now, ptr["checkedAt"] if ptr else 0)
        journey.write(root, CURRENT, dict(version=1, revision=result["revision"], sha256=checksum,
                                         checkedAt=checked, changes=delta))
        return status(root, checked) | dict(networkUsed=True)

    return Cooldown(project.local(root, DIRECTORY+"/wait.sqlite")).call(fetch_and_save)


def tokens(value):
    return set(norm(value).split()) - STOP_WORDS


def theorem_scope(pin, row, family):
    """Only a reviewed paper and scope pair can supply a result-level card."""
    from lts_research.skills.theorem_cards import knowledge, paper
    data = knowledge("papers")
    item = data["papers"].get(row["path"])
    if not item or data["revision"] != pin or row["family"] != item["family"]:
        return None
    scope = "lean/docs/" + item.pop("family") + ".md"
    if family.get("leanScope") != scope:
        return None
    return dict(scopeDocument=link(pin, scope), lean="4.34.1",
                coverage=item.pop("coverage"), formalizedHere=False,
                locator=link(pin, row["path"]).removesuffix("paper.pdf") + "build/main.tex",
                label=item.pop("label"), theorem=paper(row["path"], pin, **item))


def search(root, query, limit=5, pin=None, now=None):
    check(isinstance(query, str) and 1 <= len(query) <= 300 and query.strip()
          and type(limit) is int and 1 <= limit <= 10, "Use a short local query and limit 1–10.")
    words = tokens(query)
    check(words, "Use at least one meaningful search term.")
    ptr = pointer(root)
    snap = read_snapshot(root, pin)
    if snap is None:
        return dict(status="absent", candidates=[], withdrawn=[], removed=[], reviewRequired=True, networkUsed=False)
    latest = read_snapshot(root) if ptr else snap
    retired = {norm(r["title"]) for r in latest["withdrawals"]}
    active_paths = {row["path"] for row in [*latest["papers"], *latest["reasoningSummaries"]]}
    now = int(time()) if now is None else now
    historical = not ptr or ptr["revision"] != snap["revision"]
    stale = not ptr or now - ptr["checkedAt"] >= MAX_AGE
    candidates, excluded = [], []
    for row in [*snap["papers"], *snap["reasoningSummaries"]]:
        family = snap["families"].get(row["family"], {})
        title_words = tokens(row["title"])
        family_words = tokens(family.get("title", ""))
        body_words = tokens(row.get("abstract", "")) | tokens(family.get("summary", ""))
        matched = words & (title_words | family_words | body_words)
        score = 6*len(words & title_words) + 3*len(words & family_words) + len(words & body_words)
        if not matched:
            continue
        is_trace = TRACE.fullmatch(row["path"]) is not None
        withdrawn = bool(row.get("withdrawn") or norm(row["title"]) in retired)
        removed = row["path"] not in active_paths
        result = dict(title=row["title"], family=row["family"], url=link(snap["revision"], row["path"]),
                      kind="reasoning-summary" if is_trace else "manuscript",
                      formalizationListed=row.get("formalizationListed", False),
                      leanScope=link(snap["revision"], family["leanScope"]) if family.get("leanScope") else None,
                      independentVerification=False, withdrawn=withdrawn, removedFromCurrent=removed,
                      matchedTerms=sorted(matched), match="all-terms" if matched == words else "partial",
                      catalogueNote=row.get("catalogueNote"))
        result["formalScope"] = None
        if not (historical or stale or is_trace or withdrawn or removed):
            result["formalScope"] = theorem_scope(snap["revision"], row, family)
        (excluded if withdrawn or removed else candidates).append((-len(matched), -score, row["path"], result))
    # Explicit withdrawals may have disappeared from the current contents altogether.
    for row in latest["withdrawals"]:
        if words & tokens(row["title"]) and not any(norm(item[3]["title"]) == norm(row["title"]) for item in excluded):
            excluded.append((-len(words & tokens(row["title"])), -6*len(words & tokens(row["title"])), row["title"],
                             dict(title=row["title"], kind="withdrawal-notice", withdrawn=True,
                                  date=row["date"], url=link(latest["revision"], "history.md"),
                                  independentVerification=False)))
    return dict(status="historical" if historical else "stale" if stale else "cached",
                revision=snap["revision"], checkedAt=ptr["checkedAt"] if ptr else None,
                candidates=[r for _, _, _, r in sorted(candidates)[:limit]],
                withdrawn=[r for _, _, _, r in sorted(excluded)[:limit] if r.get("withdrawn")],
                removed=[r for _, _, _, r in sorted(excluded)[:limit] if r.get("removedFromCurrent") and not r.get("withdrawn")],
                historyUrl=link(latest["revision"], "history.md"),
                reviewRequired=True, networkUsed=False,
                note="Metadata only. Read the pinned source and exact formal scope; no proof or method approval.")


def commands(groups):
    actions = groups.add_parser("math-sources", help="optional public OpenAI Math literature index").add_subparsers(
        dest="action", required=True)
    actions.add_parser("status")
    actions.add_parser("refresh").add_argument("--if-stale", action="store_true")
    cmd = actions.add_parser("search")
    cmd.add_argument("query")
    cmd.add_argument("--limit", type=int, default=5)
    cmd.add_argument("--revision")


def execute(args):
    check(args.project is not None and args.config_dir is None, "Select a private project with --project.")
    root = project.project_root(Path(args.project))
    folder = project.settings(root)
    if args.action == "status":
        return status(root)
    if args.action == "search":
        return search(root, args.query, args.limit, args.revision)
    with Store(folder, readonly=True) as db:
        access = db.bind({})["permissions"]
    return refresh(root, access, if_stale=args.if_stale)
