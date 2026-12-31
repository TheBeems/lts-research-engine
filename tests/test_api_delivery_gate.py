"""Authenticated-host API gate with synthetic exact REST responses only."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from hashlib import sha1
from io import BytesIO, StringIO, TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from time import time

from lts_research.lts import api_delivery_gate as api, remote_delivery_evidence as remote
from lts_research import onboarding, project
from lts_research.config import ConfigError, parse
from lts_research.ledger import canonical
from lts_research.cli import main
from tests.test_remote_delivery_evidence import fixture, UP, FORK, PATH, BASE, HEAD, BRANCH, NEW, git_hash, file, blob, sha

NOW=100
CURRENT="9"*40
TARGET="catalogue/sample/R1/H2"


class Transport:
    """Independent gh --include fixture. No actual network or credentials."""
    def __init__(self,now=NOW,drift=False):
        self.now=now
        _,responses=fixture(now)
        self.rows={}
        self.registry_rows={}
        self.reads=[]
        self.first_pages=[]
        for item in responses:
            endpoint=item["url"].removeprefix("https://api.github.com/")
            key=(endpoint,item["accept"])
            self.rows.setdefault(key,[]).append((item["body"].encode(),dict(status=200,contentType=item["contentType"])))
        fork_key=("repos/"+FORK,remote.JSON)
        data=parse(self.rows[fork_key][0][0])
        data["permissions"]={"push":True}
        self.rows[fork_key]=[(canonical(data),dict(status=200,contentType="application/json"))]
        self.put("user",dict(login="TheBeems",id=55),repeat=2)
        self.put("repos/"+UP+"/pulls?state=all&head=TheBeems%3Alts-proof%2Ftopic&per_page=2",[])
        # live gate performs a final exact ref read after the core proof.
        self.put("repos/"+FORK+"/git/ref/heads/"+BRANCH,dict(ref="refs/heads/"+BRANCH,object=dict(type="commit",sha=HEAD)),repeat=3)
        if drift:
            self.put("repos/"+UP+"/git/ref/heads/main",dict(ref="refs/heads/main",object=dict(type="commit",sha=CURRENT)),repeat=2)
            compare=parse(self.rows[("repos/"+UP+f"/compare/{BASE}...{HEAD}?per_page=100&page=1",remote.JSON)][0][0])
            compare.update(status="diverged",behind_by=1,base_commit={"sha":CURRENT})
            self.put("repos/"+UP+f"/compare/{CURRENT}...{HEAD}?per_page=100&page=1",compare)
            for path in ("proofs/sample.lean",PATH):
                self.contents(CURRENT,path,None)
            self.contents(BASE,"statements/sample.lean",None)
            self.contents(CURRENT,"statements/sample.lean",None)
            catalogue=dict(meta=dict(total=1,upstreamCommit="f"*40),problems=[dict(id="sample",decl="formal",lean="True",file="Sample.lean",kind="open")])
            newer=deepcopy(catalogue)
            newer["meta"]["total"]=2
            newer["problems"].append(dict(id="unrelated",decl="x",lean="False",file="X.lean",kind="open"))
            for rev,raw in ((BASE,canonical(catalogue)),(CURRENT,canonical(newer))):
                self.contents(rev,"data/catalog.json",raw)
                self.put("repos/"+UP+"/contents/data/catalog.json?ref="+rev,raw,media=api.RAW,ctype="text/plain")
            for path in ("tools/check.sh","tools/lint.py","tools/oma_stage.lean","tools/oma_guard.lean"):
                for rev in (BASE,CURRENT):
                    self.contents(rev,path,b"same protected checker source\n")
            self.reduction=b"import Mathlib\ndef H2 : Prop := True\n"
            for rev in (BASE,CURRENT):
                self.contents(rev,"reductions/sample.R1.lean",self.reduction)
            self.registry(BASE,{"sample.R1.lean":self.reduction})
            self.registry(CURRENT,{"sample.R1.lean":self.reduction,"unrelated.R1.lean":b"unrelated"})
    def tree(self,rows):
        # Independent representation of sorted regular flat Git fixtures.
        raw=b"".join(mode.lstrip("0").encode()+b" "+name.encode()+bytes([0])+bytes.fromhex(sha)
                     for name,(mode,kind,sha) in sorted(rows.items()))
        oid=sha1(b"tree "+str(len(raw)).encode()+bytes([0])+raw).hexdigest()
        self.put("repos/"+UP+"/git/trees/"+oid,
                 dict(sha=oid,truncated=False,tree=[dict(path=p,mode=m,type=t,sha=h)
                      for p,(m,t,h) in sorted(rows.items())]))
        return oid
    def registry(self,revision,rows):
        reductions=self.tree({p:("100644","blob",git_hash(raw)) for p,raw in rows.items()})
        root=self.tree({"reductions":("040000","tree",reductions)})
        self.put("repos/"+UP+"/git/commits/"+revision,dict(sha=revision,tree=dict(sha=root)))
        self.registry_rows[revision]=dict(rows)
        if BASE in self.registry_rows and CURRENT in self.registry_rows:
            old,new=self.registry_rows[BASE],self.registry_rows[CURRENT]
            changes=[]
            for name in sorted(old.keys()|new.keys()):
                if old.get(name)==new.get(name):
                    continue
                status="added" if name not in old else "removed" if name not in new else "modified"
                raw=old[name] if status=="removed" else new[name]
                changes.append(dict(filename="reductions/"+name,status=status,sha=git_hash(raw)))
            pair=f"repos/{UP}/compare/{BASE}...{CURRENT}"
            self.put(pair+"?per_page=100&page=1",
                     dict(url="https://api.github.com/"+pair,status="ahead",ahead_by=1,
                          behind_by=0,total_commits=1,base_commit={"sha":BASE},
                          merge_base_commit={"sha":BASE},commits=[{"sha":CURRENT}],files=changes))
        return reductions
    def put(self,endpoint,row,*,repeat=1,media=remote.JSON,ctype="application/json",status=200):
        raw=row if isinstance(row,bytes) else canonical(row)
        self.rows[(endpoint,media)]=[(raw,dict(status=status,contentType=ctype)) for _ in range(repeat)]
    def contents(self,rev,path,raw):
        self.put("repos/"+UP+"/contents/"+path+"?ref="+rev,
                 dict(message="Not Found") if raw is None else dict(path=path,type="file",**blob(raw)),
                 media=api.OBJ,status=404 if raw is None else 200)
    def read(self,args,*,evidence,absent=False,first_page_repository=None,timeout=30):
        assert evidence
        _,method,_,accept,endpoint=args
        assert method=="GET"
        self.reads.append(endpoint)
        if first_page_repository is not None:
            self.first_pages.append((endpoint,first_page_repository))
        raw,headers=self.rows[(endpoint,accept.removeprefix("Accept: "))].pop(0)
        assert headers["status"]==200 or absent
        return raw,headers


def spec():
    return dict(origin="original",owner="TheBeems",branch=BRANCH,head=HEAD,
                path=PATH,file=PATH,sha256=sha(NEW))


class LiveGate(TestCase):
    def setUp(self):
        self.tmp=self.enterContext(TemporaryDirectory())
        self.root=Path(self.tmp).resolve()/"project"
        onboarding.install(self.root,{})
        (self.root/PATH).write_bytes(NEW)
        self.permissions={"network":True,"providers":{"github-evidence":"eligible"},
                          "roles":{"lead":{"operations":{"verification.read":{"primary":"github-evidence"}}}}}

    def run_gate(self,transport,target=TARGET):
        capture=api.Capture(self.root,self.permissions,"TheBeems",clock=lambda:transport.now,read=transport.read)
        return api.live_gate(self.root,spec(),BASE,target,clock=lambda:transport.now,capture=capture)

    def test_exact_live_addition_and_unrelated_main_drift(self):
        for drift in (False,True):
            with self.subTest(drift=drift):
                transport=Transport(drift=drift)
                # Actual single-page compare may carry a sole rel=first
                # pointer to itself; only the verified repo ID is admitted.
                compare="repos/"+UP+f"/compare/{BASE}...{HEAD}?per_page=100&page=1"
                transport.rows[(compare,remote.JSON)][0][1]["firstPageOnly"]=True
                result=self.run_gate(transport,"catalogue/sample.R1.H2")
                self.assertIn((compare,17),transport.first_pages)
                self.assertTrue(result["topologyVerified"])
                self.assertFalse(result["publicAuthorized"] or result["submitted"] or result["localGitPrepushPerformed"])
                self.assertEqual(result["target"],TARGET)
                self.assertEqual(result["sha256"],sha(NEW))
                self.assertEqual(result["head"],HEAD)
                self.assertEqual(result["scope"]["checkedMain"],CURRENT if drift else BASE)
                self.assertNotIn("prepushClear",result)
                if drift:
                    paths={r["path"] for r in result["scope"]["sourcePaths"]}
                    self.assertIn("reductions/sample.R1.lean",paths)
                    self.assertIn("tools/oma_guard.lean",paths)
                    self.assertEqual(result["scope"]["catalogue"]["kind"],"same-scoped-root-and-fc-pin")
                    self.assertIn(PATH,result["scope"]["absentPaths"])
                    self.assertNotEqual(result["scope"]["registryTrees"]["reductions"]["reviewed"],
                                        result["scope"]["registryTrees"]["reductions"]["current"])
                    # A bounded compare reconstructs the complete current flat
                    # registry object. No second large tree GET.
                    self.assertIn(f"repos/{UP}/compare/{BASE}...{CURRENT}?per_page=100&page=1",transport.reads)
                    new_tree=result["scope"]["registryTrees"]["reductions"]["current"]
                    self.assertNotIn(f"repos/{UP}/git/trees/{new_tree}",transport.reads)
                    self.assertEqual(result["registryProofs"][new_tree]["method"],"verified-flat-compare")
        long="extra/arxiv-2509.13432.R2.H2.R1.H2.R1.H2"
        k,ancestors,proofs,statement=api.target_paths(long,"reductions/arxiv-2509.13432.R2.H2.R1.H2.R1.H2.R1.lean")
        self.assertEqual(len(ancestors),3)
        self.assertEqual(len(proofs),4)
        self.assertEqual(statement,"statements/arxiv-2509.13432.lean")

    def test_live_gate_refuses_multi_file_mode_rename_pagination_and_stale(self):
        template=Transport()
        comparison_key=("repos/"+UP+f"/compare/{BASE}...{HEAD}?per_page=100&page=1",remote.JSON)
        def mutate_compare(t,fn):
            row=parse(t.rows[comparison_key][0][0]);fn(row)
            t.rows[comparison_key][0]=(canonical(row),dict(status=200,contentType="application/json"))
        changes=[
            lambda t:mutate_compare(t,lambda x:x["files"].append(file(NEW,"added",2,0))),
            lambda t:mutate_compare(t,lambda x:x["files"][0].update(previous_filename=PATH)),
            lambda t:mutate_compare(t,lambda x:x["files"][0].update(status="modified")),
            lambda t:t.put("user",dict(login="Other",id=77),repeat=2),
            lambda t:t.rows[comparison_key][0][1].update(link="next"),
            lambda t:t.put("repos/"+UP+"/pulls?state=all&head=TheBeems%3Alts-proof%2Ftopic&per_page=2",[{"number":1}]),
        ]
        diff_key=next(key for key in template.rows if key[1]==remote.DIFF)
        for change in changes+[lambda t:t.rows[diff_key].__setitem__(0,(t.rows[diff_key][0][0].replace(b"100644",b"120000"),dict(status=200,contentType=remote.DIFF)))]:
            with self.subTest():
                t=Transport();change(t)
                with self.assertRaises(ConfigError):
                    self.run_gate(t)
        t=Transport(drift=True); t.contents(CURRENT,"reductions/sample.R1.lean",b"changed")
        with self.assertRaises(ConfigError):
            self.run_gate(t)
        t=Transport(drift=True); t.contents(CURRENT,PATH,NEW)
        with self.assertRaises(ConfigError):
            self.run_gate(t)
        t=Transport(); capture=api.Capture(self.root,self.permissions,"TheBeems",clock=lambda:t.now,read=t.read)
        t.now+=301
        with self.assertRaises(ConfigError):
            api.live_gate(self.root,spec(),BASE,TARGET,clock=lambda:t.now,capture=capture)
        # Actual gh --include parser strips all nonselected headers. The
        # token-like synthetic header must never leave this boundary.
        from subprocess import CompletedProcess
        from lts_research.lts.github_backoff import gh, RateLimited
        raw=b"HTTP/2 200 OK\r\nContent-Type: application/vnd.github.v3.diff\r\nX-Private: ghp_synthetic\r\n\r\ndiff"
        def observed(stdout,code=0):
            return lambda *a,**k:CompletedProcess(a,code,stdout,b"")
        self.assertEqual(gh(("synthetic",),invoke=observed(raw),evidence=True),
                         (b"diff",dict(status=200,contentType="application/vnd.github.v3.diff")))
        with self.assertRaises(ConfigError):
            gh(("synthetic",),invoke=observed(raw.replace(b"X-Private",b"Link")),evidence=True)
        with self.assertRaises(RateLimited):
            gh(("synthetic",),invoke=observed(raw.replace(b"200 OK",b"429 Too Many Requests"),1),evidence=True)
        missing=b'HTTP/2 404 Not Found\r\nContent-Type: application/json\r\n\r\n{"message":"Not Found"}'
        self.assertEqual(gh(("synthetic",),invoke=observed(missing,1),evidence=True,absent=True)[1]["status"],404)

    def test_exact_first_only_compare_link_is_not_pagination(self):
        from subprocess import CompletedProcess
        from lts_research.lts.github_backoff import gh
        endpoint="repos/"+UP+f"/compare/{BASE}...{HEAD}?per_page=100&page=1"
        numeric=f"https://api.github.com/repositories/17/compare/{BASE}...{HEAD}?per_page=100&page=1"
        named="https://api.github.com/"+endpoint
        def observed(header):
            raw=b"HTTP/2.0 200 OK\r\nContent-Type: application/json\r\n"+header.encode()+b"\r\n\r\n{}"
            return lambda *a,**k:CompletedProcess(a,0,raw,b"")
        def get(header,repo=17,route=endpoint):
            return gh(("--method","GET",route),invoke=observed(header),evidence=True,first_page_repository=repo)
        for url in (numeric,named):
            self.assertEqual(get(f'Link: <{url}>; rel="first"'),
                             (b"{}",dict(status=200,contentType="application/json",firstPageOnly=True)))
        # Same real body counts still matter; the pagination relation never
        # grants a topology receipt when compare completeness disagrees.
        transport=Transport()
        key=(endpoint,remote.JSON)
        response=parse(transport.rows[key][0][0]);response["total_commits"]+=1
        transport.rows[key][0]=(canonical(response),dict(status=200,contentType="application/json",firstPageOnly=True))
        with self.assertRaises(ConfigError):
            self.run_gate(transport)
        exact=f'Link: <{numeric}>; rel="first"'
        invalid=[
            (exact,None,endpoint),
            (exact,18,endpoint),
            (exact,17,"repos/"+UP+"/pulls?per_page=100&page=1"),
            (exact.replace("api.github.com","evil.example"),17,endpoint),
            (exact.replace("page=1","page=2"),17,endpoint),
            (exact.replace("per_page=100","per_page=99"),17,endpoint),
            (exact.replace(HEAD,"d"*40),17,endpoint),
            (exact.replace('rel="first"','rel="next"'),17,endpoint),
            (exact+', <'+numeric+'>; rel="last"',17,endpoint),
            (exact+'\r\nLink: <'+numeric+'>; rel="next"',17,endpoint),
            (exact+'\r\nLocation: '+numeric,17,endpoint),
            (exact.replace('>;','&page=1>;'),17,endpoint),
        ]
        for header,repo,route in invalid:
            with self.subTest(header=header,repo=repo,route=route),self.assertRaises(ConfigError):
                get(header,repo,route)

    def test_registry_alias_collision_on_pinned_main_advance(self):
        # Exact selected source bytes and all other topology evidence remain
        # unchanged. Only another registered filename normalizes identically.
        for revisions in ((CURRENT,),(BASE,CURRENT)):
            with self.subTest(revisions=revisions):
                t=Transport(drift=True)
                for revision in revisions:
                    t.registry(revision,{"sample.R1.lean":t.reduction,"sample_R1.lean":b"other module"})
                with self.assertRaisesRegex(ConfigError,"ambiguous registered import"):
                    self.run_gate(t)
        # A purported complete cold tree missing an alias cannot match its
        # immutable tree ID. A truncated listing must likewise be rejected.
        for truncated in (False,True):
            t=Transport(drift=True)
            tree=t.registry(CURRENT,{"sample.R1.lean":t.reduction,"sample_R1.lean":b"cold alias"+bytes([truncated])})
            key=("repos/"+UP+"/git/trees/"+tree,remote.JSON)
            row=parse(t.rows[key][0][0]);row["tree"].pop();row["truncated"]=truncated
            t.put(key[0],row)
            reader=api.Capture(self.root,self.permissions,"TheBeems",clock=lambda:t.now,read=t.read)
            with self.assertRaises(ConfigError):
                reader.tree(tree,large=True)

    def test_complete_registry_cache_and_preclaim_wrapper(self):
        # Pre-claim wrapper uses tree() directly, not registry_scope().
        # Both revision/root bindings must be authenticated before reuse.
        def read_pair(t):
            cap=api.Capture(self.root,self.permissions,"TheBeems",clock=lambda:t.now,read=t.read)
            cap.get(UP,"")
            trees=[]
            for rev in (BASE,CURRENT):
                commit=cap.get(UP,"git/commits/"+rev)
                root=cap.tree(commit["tree"]["sha"])
                trees.append(root["reductions"][2])
            entries=[cap.tree(tree,large=True) for tree in trees]
            return cap,trees,entries
        cold=Transport(drift=True)
        cap,trees,entries=read_pair(cold)
        self.assertIn("sample.R1.lean",entries[0])
        self.assertIn("unrelated.R1.lean",entries[1])
        self.assertEqual(cap.registry_proofs[trees[0]]["method"],"authenticated-complete-tree")
        self.assertEqual(cap.registry_proofs[trees[1]]["method"],"verified-flat-compare")
        self.assertNotIn(f"repos/{UP}/git/trees/{trees[1]}",cold.reads)
        # A new process/capture reads only small fresh source bindings; it
        # rehashes both persistent objects and can project new wanted modules.
        warm=Transport(drift=True)
        again,trees2,entries2=read_pair(warm)
        self.assertEqual((trees2,entries2),(trees,entries))
        self.assertEqual({again.registry_proofs[x]["method"] for x in trees},{"verified-object-cache"})
        self.assertFalse(any(f"repos/{UP}/git/trees/{tree}" in warm.reads for tree in trees))
        self.assertFalse(any("/compare/" in p for p in warm.reads))
        before=len(warm.reads)
        aliases,_=again.registry_scope(CURRENT,"reductions",{"OMAReductions.R_unrelated_R1"})
        self.assertEqual(aliases["OMAReductions.R_unrelated_R1"][0][0],"reductions/unrelated.R1.lean")
        # Root/commit handling may read a small binding; no registry body.
        self.assertFalse(any(f"/git/trees/{tree}" in p for tree in trees for p in warm.reads[before:]))

    def test_broad_registry_advance_selects_complete_acquisition(self):
        pair=f"repos/{UP}/compare/{BASE}...{CURRENT}?per_page=100&page=1"
        # A genuine single-commit 300-file cap can be identified only after
        # a successful well-formed compare. A long advance is known earlier.
        for broad,malformed in ((False,False),(True,False),(False,True)):
            with self.subTest(broad=broad,malformed=malformed):
                t=Transport(drift=True)
                contents={f"different{i+(1000 if broad else 2000 if malformed else 0)}.R1.lean":str(i).encode()
                          for i in range(300)}
                tree=t.registry(CURRENT,{"sample.R1.lean":t.reduction,**contents})
                if broad:
                    endpoint=f"repos/{UP}/compare/{CURRENT}...{HEAD}?per_page=100&page=1"
                    comparison=parse(t.rows[(endpoint,remote.JSON)][0][0])
                    comparison["behind_by"]=9000
                    t.put(endpoint,comparison)
                    # No registry delta requested: don't provide its response.
                    del t.rows[(pair,remote.JSON)]
                elif malformed:
                    comparison=parse(t.rows[(pair,remote.JSON)][0][0])
                    comparison["files"][0]["sha"]="malformed"
                    t.put(pair,comparison)
                    with self.assertRaises(ConfigError):
                        self.run_gate(t)
                    self.assertIn(pair,t.reads)
                    self.assertNotIn(f"repos/{UP}/git/trees/{tree}",t.reads)
                    continue
                result=self.run_gate(t)
                self.assertTrue(result["topologyVerified"])
                self.assertEqual(result["registryProofs"][tree]["method"],"authenticated-complete-tree")
                self.assertEqual(result["registryProofs"][tree]["acquisition"],
                                 "authenticated-broad-advance" if broad else "authenticated-file-cap")
                self.assertEqual(t.reads.count(f"repos/{UP}/git/trees/{tree}"),1)
                self.assertEqual(pair in t.reads,not broad)

    def test_explicit_full_preclaim_acquisition(self):
        t=Transport(drift=True)
        reader=api.Capture(self.root,self.permissions,"TheBeems",clock=lambda:t.now,
                           read=t.read,registry_acquisition="full")
        reader.get(UP,"")
        for rev in (BASE,CURRENT):
            root=reader.get(UP,"git/commits/"+rev)["tree"]["sha"]
            tree=reader.tree(root)["reductions"][2]
            reader.tree(tree,large=True)
            self.assertEqual(reader.registry_proofs[tree]["acquisition"],"explicit-upfront-full")
            self.assertEqual(t.reads.count(f"repos/{UP}/git/trees/{tree}"),1)
        self.assertFalse(any("/compare/" in p for p in t.reads))

    def test_registry_delta_omission_and_denial_are_not_clearance(self):
        pair=f"repos/{UP}/compare/{BASE}...{CURRENT}?per_page=100&page=1"
        for denied in (False,True):
            with self.subTest(denied=denied):
                t=Transport(drift=True)
                tree=t.registry(CURRENT,{"sample.R1.lean":t.reduction,"hidden_alias.R1.lean":b"x"})
                raw=parse(t.rows[(pair,remote.JSON)][0][0]);raw["files"].clear()
                if not denied:
                    # A plausible unrelated changed-file row omits the alias.
                    raw["files"]=[dict(filename="proofs/other.lean",status="added",sha=git_hash(b"x"))]
                    t.put(pair,raw)
                else:
                    original=t.read
                    def unavailable(args,**kw):
                        if args[-1]==pair:
                            t.reads.append(pair)
                            raise ConfigError("GitHub connection unavailable. Evidence remains unconfirmed.")
                        return original(args,**kw)
                    t.read=unavailable
                with self.assertRaises(ConfigError):
                    self.run_gate(t)
                self.assertIn(pair,t.reads)
                self.assertNotIn(f"repos/{UP}/git/trees/{tree}",t.reads)
                self.assertFalse((self.root/"workspace/registry-trees-v1"/(tree+".tree")).exists())

    def test_registry_cache_corruption_and_revoked_permission(self):
        from lts_research.lts.registry_tree_cache import RegistryTreeCache
        t=Transport(drift=True)
        result=self.run_gate(t)
        tree=result["scope"]["registryTrees"]["reductions"]["current"]
        cache=RegistryTreeCache(self.root)
        cached=cache.path(tree)
        self.assertTrue(cached.is_file())
        original=cached.read_bytes()
        # A stale valid-looking body under the wrong SHA and malformed bytes
        # both fail closed, rather than falling back to network after error.
        old=result["scope"]["registryTrees"]["reductions"]["reviewed"]
        for damaged in (cache.path(old).read_bytes(),original[:-1]):
            cached.write_bytes(damaged)
            reader=api.Capture(self.root,self.permissions,"TheBeems",clock=lambda:NOW,
                               read=lambda *a,**kw:self.fail("Unexpected network fallback"))
            with self.assertRaises(ConfigError):
                reader.tree(tree,large=True)
        cached.write_bytes(original)
        reader=api.Capture(self.root,dict(self.permissions,network=False),"TheBeems",clock=lambda:NOW,
                           read=lambda *a,**kw:self.fail("Unexpected network"))
        with self.assertRaises(ConfigError):
            reader.tree(tree,large=True)

    def test_existing_local_flat_git_object_never_fetches(self):
        import subprocess
        from lts_research.lts.source_cache import DIRECTORY
        from lts_research.lts.registry_tree_cache import canonical_tree
        source=self.root/DIRECTORY
        subprocess.run(["git","init","--bare",str(source)],check=True,capture_output=True)
        entries={"sample.R1.lean":("100644","blob",git_hash(b"public source"))}
        t=Transport();tree=t.tree(entries)
        raw=canonical_tree(entries,tree)
        write=subprocess.run(["git","--git-dir",str(source),"hash-object","-w","-t","tree","--stdin"],
                             input=raw,capture_output=True,check=True)
        self.assertEqual(write.stdout.decode().strip(),tree)
        reader=api.Capture(self.root,self.permissions,"TheBeems",clock=lambda:NOW,
                           read=lambda *a,**kw:self.fail("Local object must not fetch"))
        self.assertEqual(reader.tree(tree,large=True),entries)
        self.assertEqual(reader.registry_proofs[tree]["method"],"verified-local-git-object")

    def test_cli_live_capture_not_caller_receipt(self):
        file=self.root/"experiments/spec.json"
        file.write_bytes(canonical(spec()))
        now=int(time())
        transport=Transport(now=now)
        buffer=BytesIO()
        # Patch only real network boundary and the permission store; the
        # actual live gate, ref checks and CLI route execute normally.
        original=api.Capture
        def build(root,permissions,owner,clock=time):
            return original(root,self.permissions,owner,clock=clock,read=transport.read)
        with patch.object(api,"Capture",side_effect=build),redirect_stdout(TextIOWrapper(buffer,encoding="utf-8")) as out,redirect_stderr(StringIO()):
            self.assertEqual(main(["--project",str(self.root),"delivery","api-prepush","experiments/spec.json",
                                   "--base",BASE,"--target",TARGET]),0)
            out.flush()
            result=parse(buffer.getvalue())
        self.assertTrue(result["topologyVerified"])
        self.assertFalse(result["publicAuthorized"])
        self.assertFalse((self.root/"vault/delivery.sqlite").exists())
        # Existing full handoff uses a real live topology capture, not an
        # arbitrary advisory receipt. The normal screen is separately tested.
        from lts_research.lts.delivery_cli import handoff,journal
        transport=Transport(now=now)
        evidence=dict(revision=BASE,observedAt=now,leaseUntil=now+300,target=TARGET,
                      review=dict(path=PATH,sha256=sha(NEW),revision=BASE,author="lead",reviewer="peer",
                                  review="approved",scope="exact",verification="static"),
                      screen=dict(main=BASE,inventories={TARGET:dict(path=PATH,pulls=[])},desk={}),
                      deskClear=True,workflowSafe=True,protocolCurrent=True,authorized=True,stop=False)
        with patch.object(api,"Capture",side_effect=build),patch("lts_research.onboarding.policy",return_value={"publicSubmission":True}), \
             patch("lts_research.research.assignment.choose",return_value=({"target":TARGET},{})):
            result=handoff(self.root,spec(),evidence,lambda *_:self.fail("Unexpected legacy read"),
                           clock=lambda:now,api_topology=True)
        self.assertTrue(result["apiTopology"]["topologyVerified"])
        self.assertFalse(result["submitted"])
        self.assertEqual(journal(self.root,"status")[0]["apiTopology"],result["apiTopology"])
