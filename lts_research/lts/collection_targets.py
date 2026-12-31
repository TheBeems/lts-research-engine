"""Normalize rooted declarations and their exact pinned reduction files."""
import re
from hashlib import sha1

from lts_research.lts.catalogue import Catalogue
from lts_research.config import check, parse
from lts_research.lts.preflight import DECLARATION, uncomment
from lts_research.lts.screen import sha
from lts_research.lts.targets import path_parts, text
from lts_research.lts.verification import UPSTREAM

NAME = r"[A-Za-z0-9_][A-Za-z0-9_.-]*"
STEP = r"(?:\.R[1-9][0-9]*\.H[1-9][0-9]*)*"
HYP = re.compile(r"^def\s+(H[1-9][0-9]*)\s*:\s*Prop\s*:=", re.M)
MAIN = re.compile(r"^theorem\s+main(?=[ \t\n:(\[{])", re.M)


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
    raw = github.source(revision, "data/catalog.json")
    data = parse(raw)
    entries, meta = data["problems"], data["meta"]
    check(isinstance(entries, list) and type(meta["total"]) is int and len(entries) == meta["total"],
          "Incomplete pinned upstream catalogue.")
    rows = [dict(id=exact(item["id"]), decl=text(item["decl"]), text=text(item["lean"]),
                 source=text(item["file"]), status=text(item["kind"]), original=item)
            for item in entries]
    known = Catalogue(revision, rows)
    known.source_blob = registry_blob(raw)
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


# This is deliberately a small lexical subset, not a Lean parser.  Accept
# ordinary named blocks and plain helper declarations, never syntax extensions.
IDENT = r"[A-Za-z_][A-Za-z0-9_']*"
QUALIFIED = IDENT + r"(?:\." + IDENT + r")*"
SCOPE = re.compile(r"^[ \t]*(?:namespace|end)\b[^\n]*$", re.M)
SCOPE_LINE = re.compile(r"(namespace|end)[ \t]+(" + QUALIFIED + r")[ \t]*")
# Scope-changing commands are unsupported even after an attribute/modifier,
# on a continuation line, or after another command on the same line. Match
# whole unqualified tokens in string-masked code; qualified identifiers and
# vector literals (#[]) do not introduce these command forms.
UNSUPPORTED_SCOPE = re.compile(
    r"(?<![A-Za-z0-9_'.])(?:mutual|section|macro(?:_rules)?|elab(?:_rules)?|syntax|"
    r"declare_syntax_cat|notation|infix[lr]?|prefix|postfix|export|alias|run_cmd|run_tac|"
    r"variable|universe|universes|include|omit|attribute|initialize|builtin_initialize|"
    r"register_option|register_builtin_option|register_trace_class)(?![A-Za-z0-9_'])|"
    r"#[ \t]*[A-Za-z_]|@\[")

PRELUDE = re.compile(r"(?:import|open)(?:[ \t]+(?:scoped|" + QUALIFIED + r"))+")
HELPER_LINE = re.compile(
    r"(?:private[ \t]+)?(?:theorem|lemma)[ \t]+(" + IDENT + r")(?=[ \t:(\[{]|$)")
RESERVED = re.compile(r"main|H[0-9]+")
RESERVED_HEADER = re.compile(
    r"(?<![A-Za-z0-9_'.])(?:(?:private|protected|noncomputable|unsafe|partial|local|scoped|public)[ \t\n]+)*"
    r"(?:theorem|lemma|def|abbrev|instance|example|structure|class|axiom|opaque|inductive)"
    r"[ \t\n]+(«[^»]*»|[^ \t\n:([{]+)", re.M)


def _plain_helpers(body):
    """A helper block cannot define, alias or change the scope of a registered name."""
    lexical = re.sub(r'"(?:\\.|[^"\\])*"', lambda m: " " * len(m[0]), body)
    # In a helper block even references to exact registered names are outside
    # the supported subset, including qualified and quoted identifier forms.
    check(not re.search(r"(?<![A-Za-z0-9_'])(?:main|H[0-9]+)(?![A-Za-z0-9_'])", lexical),
          "Reserved declaration identifier in the pinned helper namespace.")
    # No second declaration hidden on the same line or indented in a proof.
    commands = re.finditer(
        r"(?<![A-Za-z0-9_'.])(?:theorem|lemma|def|abbrev|instance|example|structure|class|"
        r"axiom|opaque|inductive|attribute|set_option|open)(?![A-Za-z0-9_'])", lexical)
    starts = {m.start(1) for m in re.finditer(
        r"^(?:private[ \t]+)?(theorem|lemma|open)\b", lexical, re.M)}
    check(all(m.start() in starts for m in commands),
          "Unsupported declaration scope in the pinned helper namespace.")
    seen, continuation = set(), False
    for line in body.splitlines():
        if not line.strip():
            continue
        if line[0].isspace():
            check(continuation and not DECLARATION.match(line) and not RESERVED_HEADER.match(line),
                  "Unsupported declaration scope in the pinned helper namespace.")
            continue
        helper = HELPER_LINE.match(line)
        check((helper and not RESERVED.fullmatch(helper[1]) and helper[1] not in seen)
              or (line.startswith("open ") and PRELUDE.fullmatch(line.strip())),
              "Unsupported declaration scope in the pinned helper namespace.")
        continuation = helper is not None
        if helper:
            seen.add(helper[1])


def _registry_scope(path, node, source):
    """Return the exact registered name and body, checking every preceding scope."""
    code = uncomment(source, preserve_separators=True)
    kind = "R" if path.startswith("reductions/") else "S"
    name = "OMA." + kind + "_" + re.sub(r"[^A-Za-z0-9_]", "_", node)
    lexical = re.sub(r'"(?:\\.|[^"\\])*"', lambda m: " " * len(m[0]), code)
    check(not UNSUPPORTED_SCOPE.search(lexical)
          and not any("\n" in m[0] for m in re.finditer(r'"(?:\\.|[^"\\])*"|«[^»]*»', code, re.S)),
          "Unsupported declaration scope in the pinned registry.")
    marks = tuple(SCOPE.finditer(code))
    # A command appearing on the same line as another command cannot be
    # established as a separate scope by this line-oriented subset.
    scope_tokens = re.finditer(r"(?<![A-Za-z0-9_'.])(?:namespace|end)(?![A-Za-z0-9_'])", lexical)
    check({m.start() for m in scope_tokens} == {
        m.start()+len(m[0])-len(m[0].lstrip()) for m in marks},
          "Unsupported or ambiguous namespace in the pinned registry.")
    check(marks and len(marks) % 2 == 0,
          "Unsupported or ambiguous namespace in the pinned registry.")
    seen, official, previous = set(), None, 0
    for start, end in zip(marks[::2], marks[1::2]):
        opening, closing = SCOPE_LINE.fullmatch(start[0]), SCOPE_LINE.fullmatch(end[0])
        check(opening and closing and opening[1] == "namespace" and closing[1] == "end"
              and opening[2] == closing[2] and opening[2] not in seen
              and official is None and not opening[2].startswith("_root_"),
              "Unsupported or ambiguous namespace in the pinned registry.")
        scope = opening[2]
        seen.add(scope)
        # Only imports/opens may precede the first block when a helper is
        # present. Between blocks (and after the official block) only
        # whitespace is supported; no root declarations or scope switches.
        gap = code[previous:start.start()]
        if len(marks) > 2:
            check(not gap.strip() if previous else all(
                not line.strip() or PRELUDE.fullmatch(line.strip()) for line in gap.splitlines()),
                  "Unsupported declaration scope outside the pinned namespaces.")
        body = code[start.end():end.start()]
        if scope == name:
            official = (start.end(), end.start(), body)
        else:
            check(not name.startswith(scope + ".") and not scope.startswith(name + "."),
                  "Unsupported helper namespace in the pinned registry.")
            _plain_helpers(body)
        previous = end.end()
    check(official and (len(marks) == 2 or not code[previous:].strip()),
          "Unsupported or ambiguous namespace in the pinned registry.")
    begin, finish, body = official
    signatures = [*MAIN.finditer(code), *HYP.finditer(code)]
    check(signatures and all(begin < m.start() < finish for m in signatures),
          "Unsupported or ambiguous namespace in the pinned registry.")
    # Catch a reserved declaration disguised by a modifier, qualification,
    # quotation, indentation or an unsupported declaration kind.
    recognized = {m.start() for m in signatures}
    for header in RESERVED_HEADER.finditer(lexical):
        suffix = header[1].rsplit(".", 1)[-1].strip("«»")
        if RESERVED.fullmatch(suffix):
            check(header.start() in recognized,
                  "Unsupported or ambiguous registered declaration in the pinned namespace.")
    return name, body


def _registry_namespace(path, node, source):
    return _registry_scope(path, node, source)[0]


def _layout(value):
    # Keep the contents of Lean quoted tokens unchanged; ignore only formatting.
    parts = re.split(r'("(?:\\.|[^"\\])*"|«[^»]*»)', text(value), flags=re.S)
    return [part if i % 2 else re.sub(r"\s+", " ", part)
            for i, part in enumerate(parts)]


def registry_blob(source):
    raw = text(source).encode("utf8")
    return sha1(b"blob " + str(len(raw)).encode() + b"\x00" + raw).hexdigest()


def checked_registry_blob(source, expected):
    check(registry_blob(source) == expected, "Source bytes disagree with the pinned Git blob.")
    return source


def verify_desk_declaration(problem, node, path, source):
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
    namespace, body = _registry_scope(path, reduction, source)
    declaration = namespace + "." + hyp
    statements = pinned_statements(body)
    check(hyp in statements, "Exact hypothesis missing from the pinned reduction.")
    statement = statements[hyp]
    source = uncomment(text(problem.get("skeleton")), preserve_separators=True)
    bindings = re.findall(r"(?m)^theorem OMA\.solution[ \t]*:[ \t]*(?:type_of%[ \t]+@)?(\S+)[ \t]*:=", source)
    imports = re.findall(r"(?m)^import[ \t]+(\S+)[ \t]*$", source)
    check(bindings == [declaration] and imports == [module]
          and _layout(text(problem.get("statement")).strip()) == _layout(statement.strip()),
          "Live LTS hypothesis text or skeleton disagrees with the pinned declaration.")
    return declaration, statement


def exact_open_ancestor(detail, root, ancestor):
    """Desk state of an original or registered ancestor, without Wiki inference."""
    flags = ("solved", "refuted", "blocked")
    if ancestor == root:
        status = (detail.get("kind") in ("open", "extra")
                  and all(k not in detail or detail[k] is False for k in flags)
                  and type(detail.get("stepsTotal")) is int
                  and isinstance(detail.get("steps"), list)
                  and len(detail["steps"]) == detail["stepsTotal"])
    else:
        status = detail.get("kind") == "step" and all(detail.get(k) is False for k in flags)
    check(detail.get("id") == ancestor and detail.get("proofFile") == f"proofs/{ancestor}.lean"
          and "solution" in detail and detail["solution"] is None and status
          and all(k not in detail or detail[k] is False
                  for k in ("pending", "flagged", "misstated", "editorialHold", "claimed"))
          and type(detail.get("liveAgents")) is int and detail["liveAgents"] == 0,
          "Live ancestor is closed, claimed or its identity is unconfirmed.")


def registered_module(name):
    if re.fullmatch(r"(?:reductions|statements)/" + NAME + r"\.lean", name):
        directory, stem = name[:-5].split("/")
        return ("OMAReductions.R_" if directory == "reductions" else "OMAStatements.S_") + re.sub(r"[^A-Za-z0-9_]", "_", stem)
    return None


def registered_modules(blobs):
    modules = {}
    for name in blobs:
        module = registered_module(name)
        if module is not None:
            modules.setdefault(module, []).append(name)
    return modules


def registered_dependencies(revision, blobs, selected, read, *, scope_metadata=None):
    # Resolve every registered import reachable from the selected files. Reject
    # ambiguous module aliases and cap the transitive source reads.
    modules = registered_modules(blobs)
    if scope_metadata is not None:
        scope_metadata['scopeComplete']=True
    dependencies = set(selected)
    todo = sorted(selected)
    while todo:
        file = todo.pop()
        code = uncomment(read(revision, file), preserve_separators=True)
        imported = set()
        for command in re.findall(r"(?m)^[ \t]*(?:(?:public|private|meta)[ \t]+)*import\b([^\n]*)", code):
            names = command.split()
            check(names and all(re.fullmatch(r"[A-Za-z0-9_'][A-Za-z0-9_'.]*", name) for name in names),
                  "Unsupported registered dependency import syntax.")
            imported.update(names)
        # Conservatively include registered module references on continuation
        # lines as well, rather than missing a dependency of a multiline import.
        imported.update(re.findall(r"\b(?:OMAReductions|OMAStatements)\.[A-Za-z0-9_'.]+", code))
        for module in sorted(imported):
            if not module.startswith(("OMAReductions.", "OMAStatements.")):
                # Bare aggregate or unsupported registered-prefixed module
                # can hide a dependency outside the explicit closure. Keep
                # strict same-pin research available, but not scoped drift.
                if scope_metadata is not None and module.startswith(("OMAReductions","OMAStatements")):
                    scope_metadata['scopeComplete']=False
                continue
            hits = modules.get(module, [])
            check(len(hits) == 1, "Missing or ambiguous registered import: " + module)
            dep = hits[0]
            if dep not in dependencies:
                dependencies.add(dep)
                check(len(dependencies) <= 48, "Exact catalogue dependencies exceed bounded source reads.")
                todo.append(dep)
    return {p: blobs[p] for p in sorted(dependencies)}


def desk_bound_extra(github, revision, blobs, known, root, node, problem, *, public=None):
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

    declaration, statement = verify_desk_declaration(problem, node, path, read(revision, path))
    # Use the same complete pinned tree and proof-file status checks as Wiki-backed collection.
    rows, contexts = tree_rows(github, revision, blobs, known, root, None, None, None, set(),
                               read=read)
    key = key_for(root, node, known)
    check(key in rows and rows[key]["declaration"] == declaration and rows[key]["statement"] == statement,
          "Exact hypothesis missing from the pinned reduction tree.")
    result = dict(source="lts-desk-and-pinned-git", revision=revision, path=path,
                  blob=blobs[path], declaration=declaration, node=node)
    if public is not None:
        # Intentional Wiki omission requires exact open ancestor desk state,
        # not only Git proof-file absence. Keep all root files/dependencies.
        from lts_research.lts.desk_only_mode import ancestor_nodes
        for ancestor in ancestor_nodes(root, node):
            key_ancestor = key_for(root, ancestor, known)
            check(key_ancestor in rows and rows[key_ancestor]["status"] not in ("proved", "refuted"),
                  "A pinned ancestor is already closed.")
            exact_open_ancestor(public.problem(ancestor), root, ancestor)
        prefix = re.escape(root)
        inventory = {}
        for name, blob in blobs.items():
            if name.startswith("reductions/" + root + "."):
                check(re.fullmatch(r"reductions/" + prefix + STEP + r"\.R[1-9][0-9]*\.lean", name),
                      "Malformed root reduction path.")
                inventory[name] = blob
            elif name == f"proofs/{root}.lean" or name.startswith("proofs/" + root + "."):
                check(re.fullmatch(r"proofs/" + prefix + STEP + r"\.lean", name),
                      "Malformed root proof path.")
                inventory[name] = blob
        metadata={}
        dependencies=registered_dependencies(revision,blobs,set(sources),read,scope_metadata=metadata)
        result.update(scope="complete-extra-lineage",rootInventory=inventory,dependencies=dependencies,**metadata)
    return rows, contexts, result


def desk_bound_catalogue(github, revision, blobs, known, root, node, problem, public, fc_commit):
    """Private-only exact catalogue lineage, using no stale Wiki declarations.

    The full Git inventory is inspected, but only the alternatives attached to
    ancestors of the requested leaf are materialized. No omitted branch can
    be treated as proved or used as evidence for publication.
    """
    check(root in known.index and node != root and re.fullmatch(re.escape(root) + STEP, node),
          "An exact catalogue step is required.")
    check(known.revision == revision and known.source_blob == blobs.get("data/catalog.json"),
          "Catalogue bytes disagree with the pinned Git blob.")
    ancestors = [root]
    tail = node[len(root)+1:].split(".")
    for i in range(0, len(tail), 2):
        ancestors.append(ancestors[-1] + "." + ".".join(tail[i:i+2]))
    prefix = re.escape(root)
    reductions, proofs = {}, {}
    for path, blob in blobs.items():
        if path.startswith("reductions/" + root + "."):
            check(re.fullmatch(r"reductions/" + prefix + STEP + r"\.R[1-9][0-9]*\.lean", path),
                  "Malformed root reduction path.")
            reductions[path[11:-5]] = path
        elif path == f"proofs/{root}.lean" or path.startswith("proofs/" + root + "."):
            check(re.fullmatch(r"proofs/" + prefix + STEP + r"\.lean", path),
                  "Malformed root proof path.")
            proofs[path[7:-5]] = path
    for name in reductions:
        parent = name.rsplit(".", 1)[0]
        check(parent == root or parent.rsplit(".", 1)[0] in reductions,
              "Missing pinned reduction ancestor.")
    check(not any(name.rsplit(".", 1)[0] == node for name in reductions),
          "Exact catalogue target is not a leaf.")
    selected = {path for name, path in reductions.items() if name.rsplit(".", 1)[0] in ancestors[:-1]}
    path = reductions.get(node.rsplit(".", 1)[0])
    check(path in selected and len(selected) <= 24, "Missing or oversized exact catalogue lineage.")
    for ancestor in ancestors[:-1]:
        check(ancestor not in proofs, "Ancestor already proved on pinned main.")
        detail = public.problem(ancestor)
        # Original catalogue details use kind=open and do not necessarily
        # expose the three Boolean step flags. The exact step schema does.
        flags = ("solved", "refuted", "blocked")
        if ancestor == root:
            open_status = (detail.get("kind") == "open"
                           and all(k not in detail or detail[k] is False for k in flags)
                           and type(detail.get("stepsTotal")) is int
                           and isinstance(detail.get("steps"), list)
                           and len(detail["steps"]) == detail["stepsTotal"])
        else:
            open_status = (detail.get("kind") == "step"
                           and all(detail.get(k) is False for k in flags))
        check(detail.get("id") == ancestor and detail.get("proofFile") == f"proofs/{ancestor}.lean"
              and "solution" in detail and detail["solution"] is None and open_status
              and all(k not in detail or detail[k] is False
                      for k in ("pending", "flagged", "misstated", "editorialHold")),
              "Live ancestor is closed or its identity is unconfirmed.")
    sources = {}
    def read(rev, name):
        if name not in sources:
            sources[name] = checked_registry_blob(github.source(rev, name), blobs[name])
        return sources[name]
    declaration, statement = verify_desk_declaration(problem, node, path, read(revision, path))
    scoped = {name: blobs[name] for name in selected | set(proofs.values())}
    rows, contexts = tree_rows(github, revision, scoped, known, root, None, None, fc_commit, set(), read=read)
    original = rows[key_for(root, root, known)]
    header = re.sub(r"\s+", " ", uncomment(original["statement"]).strip())
    definitions = re.sub(r"\s+", " ", uncomment(original["definitions"]).strip())
    check(definitions.count(header + " :=") == 1, "Pinned catalogue declaration header disagrees.")
    # Record omitted descendants as unresolved, not as leaf or solved evidence.
    omitted = set(reductions.values()) - selected
    for name, file in reductions.items():
        if file in omitted:
            parent = key_for(root, name.rsplit(".", 1)[0], known)
            if parent in rows and rows[parent]["status"] == "open":
                rows[parent]["status"] = "reduced"
    key = key_for(root, node, known)
    check(key in rows and rows[key]["declaration"] == declaration and rows[key]["statement"] == statement,
          "Exact hypothesis missing from the pinned catalogue lineage.")
    metadata={}
    dependencies=registered_dependencies(revision,blobs,selected,read,scope_metadata=metadata)
    return rows, contexts, dict(source="lts-desk-and-pinned-git", revision=revision, path=path,
                               blob=blobs[path], declaration=declaration, node=node,
                               scope="exact-catalogue-lineage", researchOnly=True,
                               catalogueBlob=blobs["data/catalog.json"], catalogueRevision=fc_commit,
                               included=sorted(selected), omitted=sorted(omitted),
                               dependencies=dependencies,
                               rootInventory={p: blobs[p] for p in sorted(set(reductions.values()) | set(proofs.values()))},
                               **metadata)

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

    def declaration(path, suffix, namespace):
        expected_name = namespace + "." + suffix
        if registered:
            return expected_name
        hits = [d for d in decls.get(path, []) if d["name"].rsplit(".", 1)[-1] == suffix]
        check(len(hits) == 1 and hits[0]["name"] == expected_name,
              "Missing or ambiguous declaration in pinned file.")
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
        namespace, body = _registry_scope(path, root, source)
        decl = declaration(path, "main", namespace)
        statement = pinned_statements(body)["main"]
        add(root, decl, statement, source, pinned_url(revision, path), "open", dict(path=path))

    for path in sorted(p for p in expected if p.startswith("reductions/")):
        node = exact(path.removeprefix("reductions/").removesuffix(".lean"))
        check((registered or files[path]["node"] == node) and re.fullmatch(re.escape(root) + STEP + r"\.R[1-9][0-9]*", node),
              "Malformed reduction path.")
        source = read(revision, path)
        namespace, body = _registry_scope(path, node, source)
        hypotheses = HYP.findall(body)
        check(hypotheses == ["H"+str(i) for i in range(1, len(hypotheses)+1)] and 2 <= len(hypotheses) <= 4
              and MAIN.search(body), "Unexpected registered reduction shape.")
        conclusion = declaration(path, "main", namespace)
        statements = pinned_statements(body)
        add(node, conclusion, statements["main"], source, pinned_url(revision, path), "reduced")
        for hyp in hypotheses:
            decl = declaration(path, hyp, namespace)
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
