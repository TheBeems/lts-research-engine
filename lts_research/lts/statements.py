"""Only first statements permit a placeholder, in the body of main."""
import re

from lts_research.config import check, fields, parse
from lts_research.ledger import digest
from lts_research.lts.targets import text

DISCOVER = "statements/"
PATTERN = re.compile(r"(?:mo-[1-9][0-9]{0,9}|mse-[1-9][0-9]{0,9}|oeis-a[0-9]{6})")
COMPARISON = ("locator", "restatement", "backTranslation", "forward", "reverse", "ordinary", "boundary")
SCREEN = (
    "Screen the source for translation risks before starting. Do not draft or prove anything. "
    "Return only JSON with risk (the hardest definition or ambiguity), forecast_success (your probability "
    "of a faithful translation from 0 to 1) and forecast_minutes (your estimate in whole minutes)."
)
TASK = (
    "Formalize the entire original including corrections. Compare prior attempts. Stop for a solved, "
    "ambiguous or incomplete question, unavailable definitions or any translation doubt. No proof. "
    "Return only JSON. If blocked return {\"blocked\":\"reason\"}. Otherwise supply faithful=true, "
    "definitions (a string of complete Mathlib-based def declarations or empty string), proposition "
    "(the Lean type after theorem main : without its body), and English strings locator (exact source "
    "paragraph or formula), restatement, backTranslation, forward, reverse (both implications), ordinary "
    "and boundary (worked checks). Check domains, quantifiers, dependencies, conventions and polarity. "
    "Use fully qualified names. No comments, imports, fences or tactics. The engine supplies the namespace, "
    "credit, source and single sorry."
)
REVIEW = (
    "Derive requirements independently from the full original and corrections. Check ambiguities, "
    "prior solutions, definitions, quantifiers, endpoints, ordinary and boundary cases. Then back-translate "
    "the draft and check both implications. Reject any doubts, vacuity, loose predicates, missing credit "
    "or private data. Require one statement theorem main with body by sorry and no other placeholder."
)


def requested(target):
    return bool(target and target.startswith(DISCOVER))


def screening(answer):
    result = answer.copy() if isinstance(answer, dict) else parse(answer)
    fields(result, ("risk", "forecast_success", "forecast_minutes"))
    risk = text(result.pop("risk"))
    chance, minutes = result["forecast_success"], result["forecast_minutes"]
    check(type(chance) in (int, float) and 0 <= chance <= 1 and type(minutes) is int and 0 < minutes <= 1440,
          "Invalid translation forecast.")
    return risk, result


def node(target):
    name = target[len(DISCOVER):].removesuffix(".lean")
    check(requested(target) and PATTERN.fullmatch(name), "Use statements/<mo-N, mse-N or oeis-aNNNNNN>.lean.")
    return name


def reference(name):
    check(PATTERN.fullmatch(name), "Unsupported original source.")
    family, number = name.split("-")
    if family == "oeis":
        return "https://oeis.org/" + number.upper()
    host = "mathoverflow.net" if family == "mo" else "math.stackexchange.com"
    return f"https://{host}/questions/{number}"


def namespace(name):
    return "OMA.S_" + name.replace("-", "_")


def template(name, owner):
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", owner), "Invalid credit.")
    return f"import Mathlib\n\n-- Source: {reference(name)}\n-- Credit: @{owner}\n\nnamespace {namespace(name)}\n\n"


def require(raw, path, owner=None):
    """Restricted generated form. No Lean or equivalence verdict."""
    name = node(path)
    check(path == f"statements/{name}.lean" and 0 < len(raw) <= 12000, "Invalid statement path or size.")
    body = raw.decode("utf8")
    credit = re.search(r"^-- Credit: @([a-zA-Z0-9-]+)$", body, re.M)
    check(credit and (owner is None or credit[1] == owner), "Wrong statement credit.")
    prefix = template(name, credit[1])
    suffix = f" := by\n  sorry\n\nend {namespace(name)}\n"
    check(body.startswith(prefix) and body.endswith(suffix), "Wrong statement source, namespace or body.")
    code = body[len(prefix):-len(suffix)]
    check(not re.search(
        r'--|/-|-/|["#«»\x60]|@\[|[\x00-\x09\x0b-\x1f\u202a-\u202e\u2066-\u2069]|'
        r'\b(?:sorry\w*|admit|axioms?|unsafe|partial|opaque|native_decide|implemented_by|extern|'
        r'import|namespace|section|end|open|variable|lemma|example|structure|class|inductive|instance|'
        r'attribute|set_option|syntax\w*|macro\w*|notation\w*|elab\w*|run_\w*|initialize|builtin_initialize|'
        r'by|IO|EIO|BaseIO|meta|Lean|dbg\w*|simproc\w*|abbrev|export|True|False|_)\b|'
        r'Nonempty\s*\(?\s*Decidable\b|\?_', code),
        "Unsupported command or placeholder in statement.")
    defs, sep, claim = code.partition("theorem main : ")
    check(sep and len(re.findall(r"\btheorem\b", code)) == 1 and text(claim) == claim.strip()
          and (not defs or defs.endswith("\n\n")) and not re.search(r"\bdef\b", claim)
          and ":=" not in claim and "<statement>" not in claim, "Require a single concrete theorem main.")
    if defs:
        chunks = re.split(r"(?m)(?=^def )", defs)
        check(not chunks[0] and all(re.fullmatch(r"def [A-Za-z][\w']*\b.*?:=\s*\S.*", c, re.S)
                                    for c in chunks[1:]) and len(chunks)-1 == len(re.findall(r"\bdef\b", defs)),
              "Only complete definitions may precede main.")
    tail = claim.rsplit(",", 1)[-1].strip()
    for op in (" → ", " = ", " ↔ "):
        left, mid, right = tail.partition(op)
        check(not mid or left.strip() != right.strip(), "Trivial statement.")
    return digest(raw)


def draft(answer, name, owner):
    """Keep the translation report out of the public file."""
    result = parse(answer)
    fields(result, ("faithful", "definitions", "proposition", *COMPARISON))
    check(result["faithful"] is True and isinstance(result["definitions"], str), "Translation unresolved.")
    comparison = {k: text(result[k]) for k in COMPARISON}
    definitions = result["definitions"].strip()
    claim = text(result["proposition"]).strip()
    body = template(name, owner) + (definitions + "\n\n" if definitions else "")
    raw = (body + f"theorem main : {claim} := by\n  sorry\n\nend {namespace(name)}\n").encode()
    require(raw, f"statements/{name}.lean", owner)
    return raw, comparison


def lease_matches(claim, name):
    from lts_research.lts.preflight import uncomment
    from lts_research.lts.statement_sources import same_reference
    problem = claim["problem"]
    ns = re.escape(namespace(name))
    code = uncomment(text(claim["skeleton"])).strip()
    check(claim["task"] == "formalize" and problem["id"] == name and same_reference(name, problem["ref"])
          and not problem.get("lean") and re.fullmatch(
              rf"import Mathlib\s+namespace {ns}\s+theorem main\s*:\s*sorry\s*:=\s*by\s+sorry\s+end {ns}", code),
          "Desk statement assignment or skeleton changed.")
