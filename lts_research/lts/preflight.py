"""Cheap static triage only. No Lean execution and no verdict."""
import re

from lts_research.config import check, fields
from lts_research.ledger import digest
from lts_research.project import local
from lts_research.lts.targets import text

LIMIT = 2000
HEADER = re.compile(r"^def\s+H([1-9])\s*:\s*Prop\s*:=[ \t]*", re.M)
DECLARATION = re.compile(
    r"^[ \t]*(?:(?:private|protected|noncomputable|unsafe|partial|local|scoped)\s+)*"
    r"(?:theorem|lemma|def|abbrev|instance|example|structure|class|axiom|opaque|inductive|"
    r"namespace|end|open|section|variable|attribute|set_option)\b|^[ \t]*@\[", re.M)
BOUNDARY = re.compile(r"^[ \t]*(?:(?:def|theorem|lemma|end|namespace|open|section|variable)\b|@\[)", re.M)
# A command-scoped Lean option wraps the immediately following command.
# Lean accepts boolean, numeral and string option values.
OPTION_NAME = r"(?:[^\W\d][\w']*|«[^»\n]+»)(?:\.(?:[^\W\d][\w']*|«[^»\n]+»))*"
SCOPED_OPTION = re.compile(
    rf'[ \t]*set_option[ \t]+{OPTION_NAME}[ \t]+'
    r'(?:true|false|[0-9]+|"(?:\\.|[^"\\\n])*")[ \t]+in[ \t]*')
BLOCK = re.compile(r"/-|-/")
TOKEN = re.compile(r'--[^\n]*|/-|"(?s:(?:\\.|[^"\\])*)"|«[^»]*»|["«]')


def uncomment(source, *, preserve_separators=False):
    """Drop nested comments; optionally preserve lexical boundaries and offsets."""
    pieces, pos = [], 0
    while match := TOKEN.search(source, pos):
        pieces.append(source[pos:match.start()])
        value = match[0]
        pos = match.end()
        if value == "/-":
            depth = 1
            for mark in BLOCK.finditer(source, pos):
                depth += 1 if mark[0] == "/-" else -1
                if not depth:
                    pos = mark.end()
                    break
            check(not depth, "Unterminated block comment.")
            if preserve_separators:
                pieces.append(re.sub(r"[^\n]", " ", source[match.start():pos]))
        elif value.startswith("--"):
            if preserve_separators:
                pieces.append(" " * len(value))
        else:
            check(len(value) > 1, "Unterminated quoted token.")
            pieces.append(value)
    return "".join(pieces) + source[pos:]


def main_boundary(code, offset):
    """Exclude only the contiguous scoped option lines attached to theorem main."""
    for line in reversed(code[:offset].splitlines(keepends=True)):
        if not line.strip() or SCOPED_OPTION.fullmatch(line.rstrip("\n")):
            offset -= len(line)
        else:
            break
    return offset


def inspect(body, reduction=False):
    check(0 < len(body) <= 524288, "Unsupported draft size.")
    code = uncomment(body.decode("utf-8-sig").replace("\r\n", "\n"))
    headers = list(HEADER.finditer(code))
    issues, lengths = [], {}
    if reduction or headers:
        numbers = [int(h[1]) for h in headers]
        if not 2 <= len(numbers) <= 4 or numbers != list(range(1, len(numbers)+1)):
            issues.append("Expected two to four consecutive definitions starting at H1.")
        main = re.search(r"^theorem\s+main\b", code, re.M)
        stop_at_main = main_boundary(code, main.start()) if main else None
        for h in headers:
            end = BOUNDARY.search(code, h.end())
            stop = end.start() if end else len(code)
            if stop_at_main is not None and h.end() <= stop_at_main < stop:
                stop = stop_at_main
            block = code[h.end():stop].strip()
            key = "H"+h[1]
            lengths[key] = len(block)
            if not block:
                issues.append(key+" has no body.")
            if len(block) > LIMIT:
                issues.append(f"{key} spans {len(block)} characters (limit {LIMIT}). "
                              "Move intervening private helpers above H1 or shorten the hypothesis.")
        if not main:
            issues.append("Missing reduction theorem main.")
        elif headers and main.start() < headers[-1].start():
            issues.append("Place theorem main after all hypotheses.")
        elif headers:
            # A short private helper also leaks into the upstream displayed step.
            for h, stop in zip(headers, [x.start() for x in headers[1:]] + [stop_at_main]):
                if DECLARATION.search(code, h.end(), stop):
                    issues.append(f"H{h[1]} contains an intervening declaration. Move helpers above H1.")
    elif not re.search(r"\btheorem\b", code):
        issues.append("Missing proof theorem.")
    if re.search(r"\b(?:sorry|admit)\b", code):
        issues.append("Unfinished proof placeholder.")
    return dict(sha256=digest(body), lengths=lengths, issues=issues, passed=not issues, verified=False)


def require(body, reduction=False):
    result = inspect(body, reduction)
    check(result["passed"], " ".join(result["issues"]))
    return result["sha256"]


def require_path(raw, path, owner=None):
    if path.startswith("statements/"):
        from lts_research.lts.statements import require as statement
        return statement(raw, path, owner)
    return require(raw, path.startswith("reductions/"))


def proposal_bytes(root, state, data):
    """Keep the proposed answer and its filename out of the blind review message."""
    check(isinstance(data, dict), "Defer review until a screened candidate is available.")
    fields(data, ("file", "pin", "sha256"))
    check(data["pin"] == state["pin"], "Review candidate targets a different declaration.")
    path = local(root, text(data["file"]))
    check(path.is_file() and path.suffix in (".lean", ".md") and 0 < path.stat().st_size <= 524288,
          "Use a bounded project-local proposal.")
    raw = path.read_bytes()
    check(data["sha256"] == digest(raw), "Review candidate changed.")
    if path.suffix == ".lean" and (state.get("target") or "").startswith("statements/"):
        require_path(raw, state["target"] + ".lean")
    elif path.suffix == ".lean":
        require(raw, bool(re.search(r"\.R[1-9][0-9]*\.lean$", path.name)))
    else:
        text(raw.decode("utf-8"))
    return raw


def candidate(root, state, data):
    proposal_bytes(root, state, data)
    return data["sha256"]
