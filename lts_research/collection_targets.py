"""Normalize rooted declarations and their exact pinned reduction files."""
import re
from hashlib import sha1

from .catalogue import Catalogue
from .config import check, parse
from .preflight import DECLARATION, uncomment
from .screen import sha
from .targets import path_parts, text
from .verification import UPSTREAM

NAME = r"[A-Za-z0-9_][A-Za-z0-9_.-]*"
STEP = r"(?:\.R[1-9][0-9]*\.H[1-9][0-9]*)*"
HYP = re.compile(r"^def\s+(H[1-9][0-9]*)\s*:\s*Prop\s*:=", re.M)
MAIN = re.compile(r"^theorem\s+main\b", re.M)


HELPER = re.compile(
    r"^(?:private[ \t]+)?(?:theorem|lemma)[ \t]+([A-Za-z_][A-Za-z0-9_']*)"
    r"(?=[ \t\n:(\[{])", re.M)


def pinned_statements(code):
    """Extract registered statements, never a Wiki display signature. No Lean execution."""
    mains = list(MAIN.finditer(code))
    check(len(mains) == 1, "Missing or ambiguous pinned theorem main.")
    main = mains[0]
    headers = list(HYP.finditer(code))
    bodies = {}
    for header, following in zip(headers, headers[1:] + [main]):
        check(header.end() < following.start() and header[1] not in bodies,
              "Ambiguous pinned hypothesis boundary.")
        boundaries = list(DECLARATION.finditer(code, header.end(), following.start()))
        # A legacy accepted reduction can contain top-level helper proofs
        # between exported declarations. Do not include them in the Prop.
        helpers = set()
        for command in boundaries:
            helper = HELPER.match(code, command.start(), following.start())
            check(helper and helper[1] != "main" and not re.fullmatch(r"H[0-9]+", helper[1])
                  and helper[1] not in helpers, "Ambiguous pinned hypothesis boundary.")
            helpers.add(helper[1])
        end = boundaries[0].start() if boundaries else following.start()
        body = text(code[header.end():end].strip())
        if boundaries:
            tokens = re.sub(r'"(?:\\.|[^"\\])*"|«[^»]*»', "", body, flags=re.S)
            check(not re.search(r"(?:[,:;=+]|→|↔|∧|∨)\s*$", tokens)
                  and all(tokens.count(a) == tokens.count(b) for a, b in ("()", "[]", "{}", "⟨⟩")),
                  "Ambiguous pinned hypothesis before helper.")
        bodies[header[1]] = body
    # Preserve binders. Only the registered proof and placeholder forms are supported.
    # A nested assignment to a tactic block is ambiguous without a Lean parser.
    tail = code[main.end():]
    stop = re.search(r":=\s*(?:by|sorry|admit)\b", tail)
    check(stop and not DECLARATION.search(tail, 0, stop.start()),
          "Unsupported pinned theorem boundary.")
    signature = tail[:stop.start()].strip()
    check(not re.search(r"\b(?:let|have)\s+[^;\n]*$", signature) and
          not any(signature.count(a) != signature.count(b) for a, b in ("()", "[]", "{}", "⟨⟩")),
          "Ambiguous pinned theorem body.")
    bodies["main"] = text(signature.removeprefix(":").strip())
    return bodies


def exact(value):
    check(re.fullmatch(NAME, text(value)) and ".." not in value, "Invalid public target ID.")
    return value


def split_id(value):
    prefix, *tail = value.split("/")
    if tail:
        if prefix == "proofs" and len(tail) == 1 and tail[0].endswith(".lean"):
            return None, exact(tail[0][:-5])
        path_parts(value)
        return prefix, exact(".".join(tail))
    return None, exact(value)


def catalogue(github, revision, blobs):
    data = parse(github.source(revision, "data/catalog.json"))
    entries, meta = data["problems"], data["meta"]
    check(isinstance(entries, list) and type(meta["total"]) is int and len(entries) == meta["total"],
          "Incomplete pinned upstream catalogue.")
    rows = [dict(id=exact(item["id"]), decl=text(item["decl"]), text=text(item["lean"]),
                 source=text(item["file"]), status=text(item["kind"]), original=item)
            for item in entries]
    known = Catalogue(revision, rows)
    extras = {exact(path.removeprefix("statements/").removesuffix(".lean"))
              for path in blobs if re.fullmatch(r"statements/" + NAME + r"\.lean", path)}
    check(not extras.intersection(known.index), "Ambiguous extra and catalogue root.")
    return known, extras, sha(meta["upstreamCommit"])


def exact_extra_catalogue(value, revision, blobs):
    """Explicit extra assignments need their registered root, not the global catalogue."""
    prefix, node = split_id(value)
    check(prefix == "extra", "Select an explicit registered extra target.")
    parts = path_parts(value)
    root = exact(parts[1])
    check(re.fullmatch(re.escape(root) + STEP, node)
          and f"statements/{root}.lean" in blobs, "Missing or ambiguous registered extra target.")
    return Catalogue(revision, []), {root}, None


def locate(key, known, extras):
    requested, node = split_id(key)
    matches = set()
    for root in (*known.index, *extras):
        if re.fullmatch(re.escape(root) + STEP, node) and (requested is None or
                requested == ("catalogue" if root in known.index else "extra")):
            matches.add((root, node))
    if requested is None:
        matches.update((row["id"], row["id"]) for row in known.rows if row["decl"] == node)
    check(len(matches) == 1, "Missing or ambiguous exact target.")
    return matches.pop()


def key_for(root, node, known):
    prefix = "catalogue" if root in known.index else "extra"
    tail = node[len(root):].replace(".", "/")
    return f"{prefix}/{root}{tail}"


def rank_pool(run, atlas, known, blobs, extras):
    strategy = run["searchStrategy"]
    check(not run["missingInputs"], "The saved strategy requires additional verified ranking evidence.")
    check(strategy in ("one-proof-away", "quick-wins"),
          "Automatic discovery coverage is unavailable for this strategy. Assign an exact target.")
    candidates = {}
    seen = set()
    for item in atlas:
        root, node = exact(item["problemId"]), exact(item["node"])
        check(root in known.index or root in extras, "Atlas target missing from pinned upstream.")
        check(node != root and re.fullmatch(re.escape(root) + STEP, node), "Unrecognized atlas reduction path.")
        check(node not in seen, "Duplicate atlas target.")
        seen.add(node)
        if item["proof"] is None and f"proofs/{node}.lean" not in blobs and f"proofs/{root}.lean" not in blobs:
            candidates[node] = (0 if strategy == "one-proof-away" else 1, len(text(item["nodeStatement"])), root, node)
    if strategy == "quick-wins":
        # Short declarations can have large reduction trees. Prefer roots
        # without that extra verification work within the catalogue tier.
        reduced = {m[1] for path in blobs if (m := re.fullmatch(r"reductions/(.+)\.R[1-9][0-9]*\.lean", path))}
        for row in known.rows:
            node = row["id"]
            if row["status"] in ("known", "warmup") and f"proofs/{node}.lean" not in blobs:
                candidates[node] = (0, (node in reduced, len(row["text"])), node, node)
    ordered = sorted(candidates.values(), key=lambda row: (row[0], row[1], row[3]))
    return [(root, node) for _, _, root, node in ordered]


def pinned_url(revision, path):
    return f"https://github.com/{UPSTREAM}/blob/{revision}/{path}"


def _registry_namespace(path, node, code):
    """Accept only the registered namespace convention, not arbitrary Lean syntax."""
    kind = "R" if path.startswith("reductions/") else "S"
    name = "OMA." + kind + "_" + re.sub(r"[^A-Za-z0-9_]", "_", node)
    names = list(re.finditer(r"^namespace[ \t]+([^\n]+)", code, re.M))
    ends = list(re.finditer(r"^end(?:[ \t]+([^\n]*))?[ \t]*$", code, re.M))
    signatures = [*MAIN.finditer(code), *HYP.finditer(code)]
    check(len(names) == len(ends) == 1 and names[0][1].strip() == name
          and (ends[0][1] or "").strip() == name and signatures
          and all(names[0].end() < m.start() < ends[0].start() for m in signatures),
          "Unsupported or ambiguous namespace in the pinned registry.")
    check(not re.search(r"^[ \t]+(?:namespace|end)[ \t]", code, re.M)
          and not re.search(r"^[ \t]*(?:mutual|section|macro|elab|syntax)\b", code, re.M)
          and not any("\n" in m[0] for m in re.finditer(r'"(?:\\.|[^"\\])*"|«[^»]*»', code, re.S)),
          "Unsupported declaration scope in the pinned registry.")
    return name


def _layout(value):
    # Keep the contents of Lean quoted tokens unchanged; ignore only formatting.
    parts = re.split(r'("(?:\\.|[^"\\])*"|«[^»]*»)', text(value), flags=re.S)
    return [part if i % 2 else re.sub(r"\s+", " ", part)
            for i, part in enumerate(parts)]


def checked_registry_blob(source, expected):
    raw = text(source).encode("utf8")
    blob = sha1(b"blob " + str(len(raw)).encode() + b"\x00" + raw).hexdigest()
    check(blob == expected, "Source bytes disagree with the pinned Git blob.")
    return source


def verify_desk_declaration(problem, node, path, code):
    """Cross-check registration, qualified declaration and source text."""
    reduction, hyp = node.rsplit(".", 1)
    parent = reduction.rsplit(".", 1)[0]
    module = "OMAReductions.R_" + re.sub(r"[^A-Za-z0-9_]", "_", reduction)
    check(re.fullmatch(r"H[1-4]", hyp) and path == f"reductions/{reduction}.lean"
          and problem.get("kind") == "step" and problem.get("id") == node
          and problem.get("parent") == parent and problem.get("reduction") == reduction
          and problem.get("module") == module and problem.get("proofFile") == f"proofs/{node}.lean"
          and all(type(problem.get(k)) is bool for k in ("solved", "refuted", "blocked")),
          "Live LTS step does not match the pinned reduction identity.")
    declaration = _registry_namespace(path, reduction, code) + "." + hyp
    statements = pinned_statements(code)
    check(hyp in statements, "Exact hypothesis missing from the pinned reduction.")
    statement = statements[hyp]
    source = uncomment(text(problem.get("skeleton")))
    bindings = re.findall(r"(?m)^theorem OMA\.solution[ \t]*:[ \t]*(\S+)[ \t]*:=", source)
    imports = re.findall(r"(?m)^import[ \t]+(\S+)[ \t]*$", source)
    check(bindings == [declaration] and imports == [module]
          and _layout(text(problem.get("statement")).strip()) == _layout(statement.strip()),
          "Live LTS hypothesis text or skeleton disagrees with the pinned declaration.")
    return declaration, statement


def desk_bound_extra(github, revision, blobs, known, root, node, problem):
    """Bind an exact public LTS step to one hypothesis and blob on pinned main."""
    check(root not in known.index and node != root, "An exact extra step is required.")
    reduction = node.rsplit(".", 1)[0]
    path = "reductions/" + reduction + ".lean"
    check(path in blobs, "Reduction missing from the pinned tree.")
    sources = {}

    def read(rev, p):
        if p not in sources:
            sources[p] = checked_registry_blob(github.source(rev, p), blobs[p])
        return sources[p]

    declaration, statement = verify_desk_declaration(problem, node, path, uncomment(read(revision, path)))
    # Use the same complete pinned tree and proof-file status checks as Wiki-backed collection.
    rows, contexts = tree_rows(github, revision, blobs, known, root, None, None, None, set(),
                               read=read)
    key = key_for(root, node, known)
    check(key in rows and rows[key]["declaration"] == declaration and rows[key]["statement"] == statement,
          "Exact hypothesis missing from the pinned reduction tree.")
    return rows, contexts, dict(source="lts-desk-and-pinned-git", revision=revision, path=path,
                               blob=blobs[path], declaration=declaration, node=node)


def tree_rows(github, revision, blobs, known, root, dossier, frontier, fc_commit, atlas_nodes, *, read=None):
    expected = {path for path in blobs if re.fullmatch(
        r"(?:proofs|reductions|statements)/" + re.escape(root) + STEP + r"(?:\.R[1-9][0-9]*)?\.lean", path)}
    registered = dossier is None
    read = read or github.source
    if registered:
        check(sum(p.startswith("reductions/") for p in expected) <= 24,
              "Exact desk fallback exceeds the bounded reduction tree.")
    files = {}
    decls = {}
    if not registered:
        files = {f["path"]: f for f in dossier["files"]
                 if f["dir"] in ("proofs", "reductions", "statements")}
        check(expected.issubset(files) and all(f["path"] in expected and f["skipped"] == 0 for f in files.values()),
              "Wiki and pinned upstream tree disagree or contain skipped files.")
        for decl in dossier["decls"]:
            decls.setdefault(decl["file"], []).append(decl)

    def declaration(path, suffix, node, code):
        if registered:
            return _registry_namespace(path, node, code) + "." + suffix
        hits = [d for d in decls.get(path, []) if d["name"].rsplit(".", 1)[-1] == suffix]
        check(len(hits) == 1, "Missing or ambiguous declaration in pinned file.")
        return hits[0]["name"]

    rows, contexts = {}, {}

    def add(node, decl, statement, source, pointer, status, extra=None):
        key = key_for(root, node, known)
        check(key not in rows, "Duplicate tree declaration.")
        rows[key] = dict(id=key, revision=revision, declaration=text(decl), statement=text(statement),
                         definitions=text(source), evidence=pointer, status=status,
                         origin="original", children=[], signals=["last"] if node in atlas_nodes else [])
        if extra is not None:
            rows[key]["source"] = extra
        contexts[key] = statement

    if root in known.index:
        row = known.detail(root)["original"]
        definitions = github.catalogue_source(fc_commit, row["file"])
        check(row["lean"].splitlines()[0].split()[1] in definitions, "Pinned catalogue declaration missing.")
        add(root, row["decl"], row["lean"], definitions, pinned_url(revision, "data/catalog.json"), "open",
            dict(entry=root, module=row["module"]))
    else:
        path = f"statements/{root}.lean"
        check(path in expected, "Original statement absent from pinned main.")
        source = read(revision, path)
        code = uncomment(source)
        decl = declaration(path, "main", root, code)
        statement = pinned_statements(code)["main"]
        add(root, decl, statement, source, pinned_url(revision, path), "open", dict(path=path))

    for path in sorted(p for p in expected if p.startswith("reductions/")):
        node = exact(path.removeprefix("reductions/").removesuffix(".lean"))
        check((registered or files[path]["node"] == node) and re.fullmatch(re.escape(root) + STEP + r"\.R[1-9][0-9]*", node),
              "Malformed reduction path.")
        source = read(revision, path)
        code = uncomment(source)
        hypotheses = HYP.findall(code)
        check(hypotheses == ["H"+str(i) for i in range(1, len(hypotheses)+1)] and 2 <= len(hypotheses) <= 4
              and re.search(r"^theorem\s+main\b", code, re.M), "Unexpected registered reduction shape.")
        conclusion = declaration(path, "main", node, code)
        statements = pinned_statements(code)
        add(node, conclusion, statements["main"], source, pinned_url(revision, path), "reduced")
        for hyp in hypotheses:
            decl = declaration(path, hyp, node, code)
            add(node+"."+hyp, decl, statements[hyp], source, pinned_url(revision, path), "open")

    for key, row in rows.items():
        node = ".".join(key.split("/")[1:])
        if key.count("/") > 1:
            parent = key.rsplit("/", 1)[0]
            check(parent in rows, "Missing pinned reduction parent.")
            rows[parent]["children"].append(key)
        if f"proofs/{node}.lean" in expected:
            row["status"] = "proved"
    root_row = rows[key_for(root, root, known)]
    if frontier is None:
        return rows, contexts
    if frontier["disproved"]:
        root_row["status"] = "refuted"
    elif frontier["settled"]:
        root_row["status"] = "proved"
    for leaf in frontier["leaves"]:
        node = exact(leaf["node"])
        key = key_for(root, node, known)
        check(key in rows and (node == root or node.startswith(root+".")), "Frontier leaf absent at pinned revision.")
        if leaf["ready"] is True:
            rows[key]["origin"] = "wiki-reuse"
    return rows, contexts
