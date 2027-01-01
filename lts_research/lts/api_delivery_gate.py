"""Live authenticated API topology verification for a new individual Lean file.

The gate verifies topology, exact reviewed bytes and a pinned mathematical
scope. It never creates a ref, PR, lease, review, Lean receipt or authorization.
"""
import re
from time import time
from urllib.parse import quote

from lts_research.config import check, fields, parse
from lts_research.ledger import canonical, digest
from lts_research.project import local
from lts_research.lts.verification import UPSTREAM
from lts_research.lts import remote_delivery_evidence as remote
from lts_research.lts import registry_tree_cache as registry
from lts_research.lts.network import guarded, cache_hit

OBJ = "application/vnd.github.object+json"
RAW = "application/vnd.github.raw+json"
MAX_CATALOGUE = 16*1024*1024
# The flat registry can exceed the recursive tree API limit. Read only the
# root and relevant nonrecursive subtrees, with an independent byte bound.
MAX_REGISTRY_TREE = registry.MAX_TREE_BYTES
MAX_SCOPE_FILES = 48
MAX_READS = 2*remote.MAX_COMMITS+4*MAX_SCOPE_FILES+100
REGISTRY_PATH = re.compile(r"(?:reductions|statements)/[A-Za-z0-9_][A-Za-z0-9_.-]*\.lean")


class Capture:
    """Actual fixed-host gh GETs with shared rate-limit admission.

    Only status/media and body digests enter the evidence summary. No raw
    API bodies, Authorization headers, actor email or credentials are stored.
    """
    def __init__(self,root,permissions,owner,clock=time,*,read=None,registry_acquisition="optimized"):
        from lts_research.lts.github_backoff import Cooldown, gh
        self.permissions=permissions
        self.owner=owner
        self.fork=owner+"/open-math-agents"
        self.clock=clock
        self.started=clock()
        self.first=self.last=None
        self.offset=0
        self.facts=[]
        self.registry_cache={}
        self.repository_ids={}
        self.root=root
        self.registry_objects=registry.RegistryTreeCache(root)
        self.registry_proofs={}
        check(registry_acquisition in ("optimized","full"),"Unknown registry acquisition preference.")
        self.registry_acquisition=registry_acquisition
        self.full_registry_revisions=set()
        self.full_registry_reasons={}
        # Bind complete flat registry objects to authenticated revision/root
        # evidence. This also serves trusted pre-claim callers of tree().
        self.registry_roots={}
        self.registry_bindings={}
        self.tree_memory={}
        self.cooldown=Cooldown(local(root,"workspace/github-wait-v1.sqlite"),clock=clock)
        self.read=read or gh

    def _admit(self):
        from lts_research.lts.github_evidence import authorize_read
        authorize_read(self.permissions() if callable(self.permissions) else self.permissions)
        check(0<=self.clock()-self.started<=remote.MAX_AGE and self.offset<MAX_READS,
              "API evidence capture expired or reached its read bound.")

    def _request(self,endpoint,media,*,absent=False,max_size=remote.MAX_RESPONSE,first_page_repository=None):
        self._admit()
        options=dict(evidence=True,absent=absent)
        if max_size==MAX_REGISTRY_TREE:
            # One bounded cold request, never a retry or alternative route.
            options["timeout"]=90
        if first_page_repository is not None:
            options["first_page_repository"]=first_page_repository
        with guarded(self._admit):
            raw,headers=self.cooldown.call(self.read,("--method","GET","-H","Accept: "+media,endpoint),**options)
        fields(headers,("status","contentType"),("firstPageOnly",))
        check("firstPageOnly" not in headers or (headers["firstPageOnly"] is True and first_page_repository is not None),
              "Unexpected GitHub first-page pointer.")
        check(isinstance(raw,bytes) and 0<len(raw)<=max_size
              and headers.get("status") in ((200,404) if absent else (200,)),
              "Missing or oversized authenticated API response.")
        content_type=headers.get("contentType")
        check(isinstance(content_type,str) and content_type.split(";",1)[0].strip().lower() in
              ((remote.DIFF,"application/vnd.github.v3.diff","text/plain") if media==remote.DIFF
               else (RAW,"application/vnd.github.v3.raw","application/vnd.github.v3.raw+json","application/vnd.github.raw","text/plain","application/octet-stream") if media==RAW
               else ("application/json",remote.JSON,OBJ)),
              "Unexpected API response media type.")
        observed=int(self.clock())
        check(0<=self.clock()-self.started<=remote.MAX_AGE and (self.last is None or self.last<=observed),
              "API evidence expired or clock moved backwards.")
        self.first=observed if self.first is None else self.first
        self.last=observed
        self.offset+=1
        fact=dict(endpoint=endpoint,media=media,status=headers["status"],sha256=digest(raw),observedAt=observed)
        if headers.get("firstPageOnly"):
            fact["firstPageOnly"]=True
        self.facts.append(fact)
        if media in (remote.DIFF,RAW):
            return raw
        row=parse(raw)
        if headers["status"]==404:
            check(isinstance(row,dict) and row.get("message")=="Not Found",
                  "Unknown path absence.")
            return None
        check(isinstance(row,(dict,list)) and
              (not isinstance(row,dict) or (not row.get("errors") and row.get("truncated",False) is False)),
              "Incomplete authenticated API data.")
        return row

    def get(self,repo,route,accept=remote.JSON):
        check(repo in (UPSTREAM,self.fork),"Unexpected API evidence repository.")
        # Only immutable compares with strict cardinality verification may
        # admit GitHub's sole self-link to the already requested first page.
        first_page_repository=(self.repository_ids.get(repo) if accept==remote.JSON and
                               re.fullmatch(r"compare/[0-9a-f]{40}\.\.\.[0-9a-f]{40}\?per_page=100&page=1",route) else None)
        value=self._request("repos/"+repo+("/"+route if route else ""),accept,
                            first_page_repository=first_page_repository)
        check(accept==remote.DIFF or isinstance(value,dict),"Expected an exact API response object.")
        if not route:
            self.repository_ids[repo]=remote.repository(value,repo)
        elif repo==UPSTREAM and re.fullmatch(r"git/commits/[0-9a-f]{40}",route):
            revision=route.rsplit("/",1)[1]
            check(value.get("sha")==revision,"Pinned registry commit differs.")
            root_oid=remote.oid(value["tree"]["sha"])
            self.registry_roots[revision]=root_oid
            if root_oid in self.tree_memory:
                self._bind_registry_root(root_oid,self.tree_memory[root_oid])
        return value

    def actor(self):
        user=self._request("user",remote.JSON)
        check(isinstance(user,dict) and user.get("login")==self.owner
              and type(user.get("id")) is int and user["id"]>0,
              "Authenticated GitHub holder differs from exact fork.")
        return user["id"]

    def contents(self,revision,path,*,optional=False,bytes_required=False):
        route="repos/"+UPSTREAM+"/contents/"+quote(path,safe="/")+"?ref="+remote.oid(revision)
        value=self._request(route,OBJ,absent=optional)
        if value is None:
            return None
        check(isinstance(value,dict) and value.get("path")==path and value.get("type")=="file",
              "Expected exact pinned source file metadata.")
        sha=remote.oid(value["sha"])
        if bytes_required:
            return sha,remote.blob_body(value,sha)
        return sha

    def catalogue_scope(self,revision,expected,root,kind):
        route="repos/"+UPSTREAM+"/contents/data/catalog.json?ref="+remote.oid(revision)
        raw=self._request(route,RAW,max_size=MAX_CATALOGUE)
        check(remote.git_blob(raw)==expected,"Pinned catalogue bytes differ.")
        data=parse(raw)
        meta,rows=data["meta"],data["problems"]
        check(isinstance(rows,list) and type(meta["total"]) is int and len(rows)==meta["total"],
              "Incomplete pinned catalogue.")
        matching=[row for row in rows if row["id"]==root]
        check(len(matching)==(1 if kind=="catalogue" else 0),"Exact catalogue root changed.")
        return dict(fcRevision=remote.oid(meta["upstreamCommit"]),
                    root=None if not matching else {k:matching[0][k] for k in ("id","decl","lean","file","kind")})

    def _bind_registry_root(self,oid,entries):
        for revision,root_oid in self.registry_roots.items():
            if root_oid==oid:
                self.registry_bindings[revision]={
                    directory: entries[directory][2]
                    for directory in ("reductions","statements")
                    if directory in entries and entries[directory][:2]==("040000","tree")}

    def _record_registry(self,oid,entries,body,method,**binding):
        # Distinguish local verification from actual authenticated GETs.
        self._admit()
        self.registry_proofs[oid]=dict(tree=oid,method=method,entries=len(entries),
                                       sha256=digest(body),**binding)
        self.tree_memory[oid]=dict(entries)
        return dict(entries)

    def _persist_registry(self,oid,body):
        try:
            self.registry_objects.store(oid,body)
        except OSError:
            # A verified in-memory proof remains valid if optional cache
            # persistence is unavailable. Do not swallow malformed objects
            # or authority failures (ConfigError is not OSError).
            return False
        return True

    def _cached_registry(self,oid):
        if oid in self.tree_memory:
            cache_hit("github")
            return dict(self.tree_memory[oid])
        value=self.registry_objects.load(oid)
        if value is not None:
            cache_hit("github")
            entries,body=value
            return self._record_registry(oid,entries,body,"verified-object-cache")
        # Reuse a present object in the project's existing bare Git cache,
        # with HTTPS/lazy fetch disabled. Absence does not initiate a fetch.
        from lts_research.lts.source_cache import SourceCache, DIRECTORY
        body=SourceCache(local(self.root,DIRECTORY)).flat_tree_object(oid,MAX_REGISTRY_TREE)
        if body is not None:
            entries=registry.decode_tree(body,oid)
            cache_hit("github")
            saved=self._persist_registry(oid,body)
            return self._record_registry(oid,entries,body,"verified-local-git-object",
                                         cachePersisted=saved)
        return None

    def _derive_registry(self,oid):
        # Select a full acquisition BEFORE attempting a delta if an already
        # authenticated topology reports broad drift, or the trusted caller
        # selected that acquisition in advance. Exact cache hits still win.
        if self.registry_acquisition=="full":
            self.full_registry_reasons[oid]="explicit-upfront-full"
            return None
        if any(oid in self.registry_bindings.get(revision,{}).values()
               for revision in self.full_registry_revisions):
            self.full_registry_reasons[oid]="authenticated-broad-advance"
            return None
        # A previous authenticated root already bound the same directory to
        # a complete object. Select a deterministic earlier bound revision;
        # never fetch old missing trees solely to attempt a delta.
        bindings=list(self.registry_bindings.items())
        for index in range(len(bindings)-1,-1,-1):
            revision,directories=bindings[index]
            for directory,target in directories.items():
                if target!=oid:
                    continue
                for prior,old_dirs in reversed(bindings[:index]):
                    old_oid=old_dirs.get(directory)
                    if old_oid is None or old_oid==oid:
                        continue
                    old=self._cached_registry(old_oid)
                    if old is None:
                        continue
                    # Bounded authenticated comparison; this provides just a
                    # proposal. Reconstruction must hash to the exact current
                    # root-bound tree. Any error/denial/mismatch stops, never
                    # triggers an automatic full-tree retry.
                    comparison=self.get(UPSTREAM,f"compare/{prior}...{revision}?per_page=100&page=1")
                    # A successful, well-formed compare may expressly reach
                    # GitHub's documented 300-file cap. This is not an error
                    # or evidence of absence; choose the one required full
                    # object acquisition before attempting reconstruction.
                    if registry.capped_flat_compare(comparison,prior,revision):
                        self.full_registry_reasons[oid]="authenticated-file-cap"
                        return None
                    entries,body=registry.apply_flat_compare(old,comparison,prior,revision,directory,oid)
                    saved=self._persist_registry(oid,body)
                    return self._record_registry(oid,entries,body,"verified-flat-compare",
                                                 previousTree=old_oid,base=prior,current=revision,
                                                 cachePersisted=saved)
        return None

    def tree(self,oid,*,large=False):
        """Complete exact flat tree: reuse, reconstruct, or one cold GET."""
        oid=remote.oid(oid)
        self._admit()
        if large:
            entries=self._cached_registry(oid)
            if entries is not None:
                return entries
            entries=self._derive_registry(oid)
            if entries is not None:
                return entries
        elif oid in self.tree_memory:
            entries=dict(self.tree_memory[oid])
            self._bind_registry_root(oid,entries)
            return entries
        row=self._request("repos/"+UPSTREAM+"/git/trees/"+oid,remote.JSON,
                          max_size=MAX_REGISTRY_TREE if large else remote.MAX_RESPONSE)
        entries,body=registry.api_entries(row,oid)
        if large:
            saved=self._persist_registry(oid,body)
            return self._record_registry(oid,entries,body,"authenticated-complete-tree",
                                         acquisition=self.full_registry_reasons.get(oid,"cold-no-complete-object"),
                                         cachePersisted=saved)
        self.tree_memory[oid]=dict(entries)
        self._bind_registry_root(oid,entries)
        return dict(entries)

    def registry_scope(self,revision,directory,modules):
        """Complete alias projection of a single flat source directory."""
        from lts_research.lts.collection_targets import registered_module
        self._admit()
        revision=remote.oid(revision)
        check(directory in ("reductions","statements"),"Unexpected registered source directory.")
        root=self.registry_cache.get(("root",revision))
        if root is None:
            root_oid=self.registry_roots.get(revision)
            if root_oid is None:
                commit=self.get(UPSTREAM,"git/commits/"+revision)
                check(commit.get("sha")==revision,"Pinned registry commit differs.")
                root_oid=remote.oid(commit["tree"]["sha"])
            key=("root-tree",root_oid)
            if key not in self.registry_cache:
                self.registry_cache[key]=self.tree(root_oid)
            root=self.registry_cache[key]
            self.registry_cache[("root",revision)]=root
        entry=root.get(directory)
        if entry is None:
            return {},None
        check(entry[:2]==("040000","tree"),"Registered source directory is not a Git tree.")
        oid=entry[2]
        key=(directory,oid,tuple(sorted(modules)))
        if key not in self.registry_cache:
            tree=self.tree(oid,large=True)
            # Use the existing registry module normalization for every valid
            # name, never just the known selected paths. Include all modes in
            # collision detection; reject even a nonregular alias.
            aliases={m:[] for m in modules}
            for name,entry in tree.items():
                path=directory+"/"+name
                m=registered_module(path)
                if m in aliases:
                    aliases[m].append((path,entry))
            self.registry_cache[key]={m:sorted(rows) for m,rows in aliases.items()}
        return self.registry_cache[key],oid

    def no_branch_pr(self,branch):
        route="repos/"+UPSTREAM+"/pulls?state=all&head="+quote(self.owner+":"+branch,safe="")+"&per_page=2"
        check(self._request(route,remote.JSON)==[],"A branch PR already exists; reconcile.")

    def finish(self):
        # The shared verifier consumed an actual ordered capture, not an
        # externally supplied response list.
        pass


def normalize_target(target):
    """Preserve exact case while normalizing a dotted qualified R/H leaf."""
    from lts_research.lts.targets import path_parts
    from lts_research.memory.shared import identity
    parts=path_parts(target)
    root,*dotted=re.split(r"\.(?=[RH][1-9]\d*(?:\.|$))",parts[1],maxsplit=1)
    tail=(dotted[0].split(".") if dotted else [])+[p for item in parts[2:] for p in item.split(".")]
    check(len(tail)%2==0 and all(re.fullmatch(r"[RH][1-9]\d*",p) and p[0]==("R" if i%2==0 else "H")
                                 for i,p in enumerate(tail))
          and (parts[0]!="statements" or not tail) and ".." not in root,
          "Expected a root and exact ordered R/H target lineage.")
    canonical_target="/".join([parts[0],root,*tail])
    check(identity(canonical_target)==identity(target),"Ambiguous qualified target.")
    return canonical_target


def target_paths(target,path):
    """Exact qualified target, ancestor reductions, and proof closure paths."""
    from lts_research.lts.screen import contribution_path
    target=normalize_target(target)
    parts=target.split("/")
    stem=".".join(parts[1:])
    check(path==contribution_path(target) or
          (parts[0]!="statements" and re.fullmatch(r"reductions/"+re.escape(stem)+r"\.R[1-9]\d*\.lean",path)),
          "Contribution path does not match the exact screened target.")
    reductions=["reductions/"+".".join(parts[1:j+1])+".lean" for j in range(2,len(parts),2)]
    ancestors=["proofs/"+".".join(parts[1:j+1])+".lean" for j in range(1,len(parts),2)]
    statement="statements/"+parts[1]+".lean"
    return parts[0],reductions,ancestors,statement


def imports(raw):
    from lts_research.lts.preflight import uncomment
    code=uncomment(raw.decode("utf-8-sig"),preserve_separators=True)
    names=set()
    for command in re.findall(r"(?m)^[ \t]*(?:(?:public|private|meta)[ \t]+)*import\b([^\n]*)",code):
        parts=command.split()
        check(parts and all(re.fullmatch(r"[A-Za-z0-9_'][A-Za-z0-9_'.]*",n) for n in parts),
              "Unsupported import syntax for targeted scope.")
        names.update(parts)
    # Include continuation-line registered modules conservatively, just as
    # registered_dependencies does for an authenticated pinned source.
    names.update(re.findall(r"\b(?:OMAReductions|OMAStatements)\.[A-Za-z0-9_'.]+",code))
    # Unrecognized aggregate or other project modules cannot be assumed stable.
    for n in names:
        check(n.startswith(("OMAStatements.","OMAReductions.")) or n.split(".",1)[0] in
              ("Mathlib","Lean","FormalConjectures","FormalConjecturesForMathlib","FormalConjecturesUtil"),
              "Unresolved import in targeted source scope; refresh the exact review.")
    return {n for n in names if n.startswith(("OMAStatements.","OMAReductions."))}


def compatible(capture,spec,target,reviewed,topology,dependencies=()):
    """Verify a forward-moving main without fetching its global changed-file list.

    The small compare of *current main to pinned topic head* proves the original
    base remains the merge base, and the same single added file is the entire
    outgoing topic diff. Then read just exact current/reviewed source paths.
    """
    base,current,head=topology["base"],topology["observedMain"],topology["head"]
    kind,required,ancestors,statement=target_paths(target,spec["path"])
    if current==base:
        return dict(kind="same-reviewed-base-topology-only",checkedMain=current,
                    sourcePaths=[],absentPaths=[],requiresFreshTargetScreen=True)
    comparison=capture.get(UPSTREAM,f"compare/{current}...{head}?per_page=100&page=1")
    commits=comparison["commits"]
    check(comparison["status"]=="diverged" and remote.oid(comparison["base_commit"]["sha"])==current
          and remote.oid(comparison["merge_base_commit"]["sha"])==base
          and type(comparison["behind_by"]) is int and comparison["behind_by"]>0
          and type(comparison["ahead_by"]) is int and comparison["ahead_by"]==len(topology["commits"])
          and type(comparison["total_commits"]) is int and comparison["total_commits"]==len(topology["commits"])
          and isinstance(commits,list) and [remote.oid(c["sha"]) for c in commits]==topology["commits"],
          "Current main is not a verified forward advance of the exact screened base.")
    _,blob,_,_=remote.changed_file(comparison,spec["path"],"added")
    check(blob==topology["blob"],"The current-main topic comparison changed.")
    # Already authenticated counts: a forward registry comparison would
    # require multiple commit pages. Select full acquisition up front.
    if comparison["behind_by"]>100:
        capture.full_registry_revisions.add(current)
    absent=sorted(set(ancestors+[spec["path"]]))
    for path in absent:
        check(capture.contents(current,path,optional=True) is None,
              "A target or ancestor proof now exists on current main.")
    # Check the compiler/source catalogue and known checker entrypoints by
    # exact blob identity. Contents object metadata avoids giant Git fetches.
    stable={}
    old_catalogue=capture.contents(base,"data/catalog.json")
    new_catalogue=capture.contents(current,"data/catalog.json")
    if old_catalogue==new_catalogue:
        stable["data/catalog.json"]=old_catalogue
        catalogue=dict(kind="same-blob",blob=old_catalogue)
    else:
        root=normalize_target(target).split("/")[1]
        old_scope=capture.catalogue_scope(base,old_catalogue,root,kind)
        new_scope=capture.catalogue_scope(current,new_catalogue,root,kind)
        check(old_scope==new_scope,"Exact catalogue entry or Formal Conjectures source pin changed.")
        catalogue=dict(kind="same-scoped-root-and-fc-pin",reviewedBlob=old_catalogue,currentBlob=new_catalogue,
                       scopeDigest=digest(canonical(old_scope)),fcRevision=old_scope["fcRevision"])
    for path in ("tools/check.sh","tools/lint.py","tools/oma_stage.lean","tools/oma_guard.lean"):
        old=capture.contents(base,path,optional=True)
        new=capture.contents(current,path,optional=True)
        check(old==new,"Pinned checker or guard source changed.")
        if old is not None:
            stable[path]=old
    from lts_research.lts.collection_targets import registered_module
    paths=set(required)
    if kind!="statements":
        paths.add(statement)
    check(isinstance(dependencies,(list,tuple)) and len(dependencies)<=MAX_SCOPE_FILES
          and all(isinstance(p,str) and REGISTRY_PATH.fullmatch(p) and ".." not in p for p in dependencies),
          "Expected exact registered dependency paths from the screened source.")
    paths.update(dependencies)
    check(len(paths)<=MAX_SCOPE_FILES,"Targeted dependency closure exceeds its bound.")
    modules={}
    for path in paths:
        modules.setdefault(registered_module(path),[]).append(path)
    # The selected dependency paths alone do not prove module uniqueness:
    # e.g. sample_R1.lean and sample.R1.lean normalize to the same module.
    # Verify complete flat tree evidence (cached or SHA-reconstructed) for
    # both immutable revisions, not merely selected filenames.
    candidate_module=registered_module(spec["path"])
    if candidate_module is not None:
        check(candidate_module not in modules,"Candidate collides with a registered prerequisite module.")
    registry_paths={m:ps[0] for m,ps in modules.items() if m is not None and len(ps)==1}
    check(len(registry_paths)==len(modules),"Ambiguous selected registered module.")
    registry_trees={}
    for directory,prefix in (("reductions","OMAReductions."),("statements","OMAStatements.")):
        wanted={m for m in registry_paths if m.startswith(prefix)}
        if candidate_module and candidate_module.startswith(prefix):
            wanted.add(candidate_module)
        if not wanted:
            continue
        old_aliases,old_tree=capture.registry_scope(base,directory,wanted)
        new_aliases,new_tree=capture.registry_scope(current,directory,wanted)
        # An optional absent catalogue statement can be absent on both
        # revisions; all actual selected/imported sources must be unique.
        for m in sorted(wanted):
            before=old_aliases.get(m,[])
            after=new_aliases.get(m,[])
            if m==candidate_module:
                check(not before and not after,"Candidate aliases a registered module.")
                continue
            path=registry_paths[m]
            optional=kind=="catalogue" and path==statement and path not in dependencies
            check(before==after and ((optional and not before) or
                  (len(before)==1 and before[0][0]==path and before[0][1][0] in ("100644","100755") and before[0][1][1]=="blob")),
                  "Missing, changed or ambiguous registered import: "+m)
        registry_trees[directory]=dict(reviewed=old_tree,current=new_tree)
    # Every required ancestor and explicit imported module must match at
    # both immutable revisions. An optional catalogue statement can be absent.
    todo=set(required)|set(dependencies)
    if kind=="extra":
        todo.add(statement)
    elif kind=="catalogue":
        old=capture.contents(base,statement,optional=True)
        new=capture.contents(current,statement,optional=True)
        check(old==new,"Catalogue statement source changed.")
        if old is not None:
            todo.add(statement)
    known=set()
    pending_imports=imports(reviewed)
    while todo or pending_imports:
        for module in sorted(pending_imports):
            choices=modules.get(module,[])
            check(len(choices)==1,"Unresolved registered import; supply its exact screened source path.")
            if choices[0] not in known:
                todo.add(choices[0])
        pending_imports=set()
        if not todo:
            break
        path=min(todo)
        todo.remove(path)
        if path in known:
            continue
        old,body=capture.contents(base,path,bytes_required=True)
        new=capture.contents(current,path)
        check(old==new,"An exact target prerequisite/import changed.")
        stable[path]=old
        known.add(path)
        pending_imports=imports(body)
    return dict(kind="targeted-main-advance",checkedMain=current,
                catalogue=catalogue,registryTrees=registry_trees,requiresFreshTargetScreen=True,sourcePaths=[dict(path=p,blob=sha) for p,sha in sorted(stable.items())],
                absentPaths=absent)


def live_gate(root,spec,base,target,dependencies=(),*,clock=time,capture=None):
    """Obtain the new-route topology proof through an actual authorized host."""
    from lts_research.lts.delivery_cli import validate, blob
    from lts_research.store import Store
    from lts_research.project import settings
    validate(spec)
    expected=blob(root,spec)
    target=normalize_target(target)
    target_paths(target,spec["path"])
    reviewed=remote.bounded(local(root,spec["file"]),remote.MAX_BLOB)
    remote.oid(base)
    def permissions():
        with Store(settings(root),readonly=True) as db:
            return db.bind({})["permissions"]
    reader=capture if capture is not None else Capture(root,permissions,spec["owner"],clock)
    actor=reader.actor()
    pinned=dict(repository=UPSTREAM,fork=spec["owner"]+"/open-math-agents",branch=spec["branch"],
                base=base,head=spec["head"],path=spec["path"],file=spec["file"],sha256=spec["sha256"])
    topology=remote.verify_observations(pinned,reader,reviewed,live=True)
    check(topology["blob"]==expected,"Committed bytes differ from exact reviewed candidate.")
    scoped=compatible(reader,spec,target,reviewed,topology,dependencies)
    # Final fork ref, branch PR and authenticated holder are checked once more
    # after the targeted source proof. No equality test on global main.
    remote.ref(reader.get(pinned["fork"],"git/ref/heads/"+quote(spec["branch"],safe="/")),spec["branch"],spec["head"])
    reader.no_branch_pr(spec["branch"])
    check(reader.actor()==actor and blob(root,spec)==expected,"Holder or reviewed candidate changed.")
    check(0<=clock()-reader.started<=remote.MAX_AGE,"API topology evidence expired.")
    return dict(**topology,status="api-topology-verified",topologyVerified=True,
                topologyMethod="authenticated-github-api-v1",target=target,scope=scoped,
                holderId=actor,checkedAt=int(clock()),expiresAt=reader.first+remote.MAX_AGE,
                captureDigest=digest(canonical(reader.facts)),totalReads=reader.offset,
                registryProofs=getattr(reader,"registry_proofs",{}),
                registryProofDigest=digest(canonical(getattr(reader,"registry_proofs",{}))),
                localGitPrepushPerformed=False,publicAuthorized=False,submitted=False,
                requiresIndependentReviewLeanLeaseDuplicateWorkflow=True,
                nextAction="Before PR creation refresh exact live target, prerequisite/collision and duplicate screen if main moved; keep actual Lean, review, lease, workflow and authorization checks.")


def refresh_collisions(root,permissions,target,path):
    """Repeat exact indexed PR searches, independently of global main movement.

    Each scoped search validates stable individual PR base/head + full files;
    it never turns a missing page into absence.
    """
    from lts_research.lts.public_github import PublicGitHub
    from lts_research.lts.problem_inventory import scoped_pairs, history_matches
    from lts_research.lts.screen import contribution_path
    client=PublicGitHub.for_project(permissions,root)
    for exact in sorted({path,contribution_path(normalize_target(target))}):
        rows=[]
        for row,files in scoped_pairs(client,exact):
            rows.append(dict(number=row["number"],head=row["headRefOid"],state=row["state"].lower(),files=files))
            check(not (row["state"]=="OPEN" and row["baseRefName"]=="main" and
                       any(exact in (f["filename"],f.get("previous_filename")) and f["status"]!="removed" for f in files)),
                  "A competing exact path appeared in an open PR.")
        check(not history_matches(dict(path=exact,pulls=rows)),"New exact historical contribution requires review.")
