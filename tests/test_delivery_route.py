"""Real local route entrypoint, synthetic provider and SSH-agent boundaries."""
from base64 import b64encode
from contextlib import redirect_stdout, redirect_stderr
from io import BytesIO, StringIO, TextIOWrapper
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlencode
from zipfile import ZipFile

from lts_research.lts import delivery_route as route, network, site_transport as site
from lts_research import onboarding
from lts_research.evaluation import trial
from lts_research.cli import main
from lts_research.config import ConfigError, parse
from lts_research.lts.github_backoff import GitHubCliUnavailable, GitHubLoginRequired, GitHubTransient, RateLimited, GitHubLocalCaptureFailure, GitHubReadUnavailable, gh
from lts_research.ledger import canonical,digest

PATH="proofs/alpha.lean"
TARGET="catalogue/alpha"
MODEL="gpt-6.2-sol"
SKELETON="import Examples.Catalogue\ntheorem OMA.solution : type_of% @Examples.demo := by\n  sorry\n"
RAW=SKELETON.replace("sorry","exact fun n h => Nat.ne_of_gt h").encode()
KEY_BLOB=b"synthetic public key blob; not a key"
SIG_RAW=b"SSHSIG"+(1).to_bytes(4,"big")+len(KEY_BLOB).to_bytes(4,"big")+KEY_BLOB+b"synthetic signature"
SIGNATURE="-----BEGIN SSH SIGNATURE-----\n"+b64encode(SIG_RAW).decode()+"\n-----END SSH SIGNATURE-----\n"


class Route(TestCase):
    def setUp(self):
        tmp=self.enterContext(TemporaryDirectory())
        self.base=Path(tmp).resolve()
        self.root=self.base/"project"
        onboarding.install(self.root,dict(publicSubmission=True))
        self.now=time()
        self.screen=trial.packet()
        self.screen["desk"][TARGET]["notes"]=[]
        self.screen["observedAt"]=self.now
        self.join=(b"SITE RECEIPTS\nOnly the public key is sent.\n"
                   b"A shadow receipt alone is not live delivery.")
        self.problem=dict(id="alpha",kind="known",statement="exact problem",lean="Examples.demo",
                         module="Examples.Catalogue",solved=False,refuted=False,blocked=False,solution=None)
        self.claim=dict(lease="synthetic-nonlogged-lease",problem=self.problem,file=PATH,
                        lastNote=0,skeleton=SKELETON)
        (self.root/PATH).write_bytes(RAW)
        claimbytes=canonical(self.claim)
        (self.root/"reports/claim.json").write_bytes(claimbytes)
        (self.root/"reports/join.txt").write_bytes(self.join)
        guard=RAW+b"\n-- trusted guard tail\n"
        (self.root/"proofs/guarded.lean").write_bytes(guard)
        messages="\n".join(canonical(dict(severity="information",data=x)).decode()
                           for x in ("OMA guard: ok","'main' does not depend on any axioms"))
        checked=canonical(dict(status="completed",exitCode=0,sourceSha256=digest(guard),
                               sourceReadbackSha256=digest(guard),messages=messages))
        (self.root/"reports/lean.json").write_bytes(checked)
        lint=canonical(dict(ok=True,errors=[],file=PATH))
        (self.root/"reports/lint.json").write_bytes(lint)
        z=self.root/"reports/archive.zip"
        with ZipFile(z,"w") as archive:
            archive.writestr(PATH,RAW)
        self.public_key=self.base/"test.pub"
        self.public_key.write_bytes(b"ssh-ed25519 "+b64encode(KEY_BLOB)+b" test")
        self.packet=dict(version=1,owner="example",agent="dot",model=MODEL,target=TARGET,
                         path=PATH,file=PATH,sha256=digest(RAW),screen=self.screen,joinFile="reports/join.txt",joinSha256=digest(self.join),
                         claimFile="reports/claim.json",claimSha256=digest(claimbytes),claimObservedAt=self.now,
                         claimRequest="https://lefttosolve.com/api/desk/next?"+urlencode(
                             dict(handle="example",agent="dot",model=MODEL,kind="open",problem="alpha")),
                         review=dict(path=PATH,sha256=digest(RAW),revision=self.screen["main"],author="lead",reviewer="peer",
                                     review="approved",scope="exact",verification="official-guard-reviewed"),
                         lean=dict(receiptFile="reports/lean.json",receiptSha256=digest(checked),
                                   guardedFile="proofs/guarded.lean",guardedSha256=digest(guard),bindingReviewed=True,
                                   lintFile="reports/lint.json",lintSha256=digest(lint)),
                         archive=dict(file="reports/archive.zip",sha256=digest(z.read_bytes()),member=PATH),
                         siteKeySha256=digest(KEY_BLOB))
        self.calls=[]
        self.queue={}
        self.pending={}
        self.active=True
        self.receipt=None
        self.post_timeout=False
    def clock(self):
        return self.now
    def authorize(self):
        return route.configure(self.root,"github-then-site")
    def probe(self,*_):
        self.calls.append("github-read")
        raise GitHubCliUnavailable()
    def signer(self,key,text):
        self.calls.append("sign")
        self.assertEqual(key,self.public_key)
        self.assertIn("consent "+site.CONSENT+"\n",text)
        return SIGNATURE
    def get(self,path):
        self.calls.append(path.split("?")[0])
        if path=="/join.txt":return self.join
        if path.startswith("/api/problems/"):return canonical(self.problem)
        if path.startswith("/p/"):return b"alpha exact open assignment"
        if path.startswith("/api/desk/taken"):
            self.assertIn("by=example",path)
            return canonical(dict(taken=self.pending))
        if path.startswith("/api/queue"):return canonical(dict(enabled=True,live=True,earliest=self.queue))
        if path.startswith("/api/submissions/"):
            self.assertEqual(path,"/api/submissions/"+self.receipt["id"])
            return canonical(self.receipt)
        self.fail("Unexpected external read")
    def request(self,host,endpoint,*,query):
        self.assertEqual(host,"lefttosolve.com")
        self.assertEqual(query["lease"],self.claim["lease"])
        self.calls.append(endpoint)
        if endpoint=="release":
            self.assertEqual(query["reason"],"submitted")
            return {}
        self.assertEqual(endpoint,"beat")
        return dict(status="active",notes=[],last_note=0,team=[],stop=not self.active)
    def post(self,payload):
        self.calls.append("post")
        state,=route.status(self.root)
        self.assertEqual(state["stage"],"site-unknown")  # Durable intent before transport.
        data=json.loads(payload)
        self.assertEqual(data["files"],{PATH:RAW.decode()})
        self.assertEqual(data["accepts"],["already_on_main","main_index_unavailable"])
        self.assertEqual(data["signature"],SIGNATURE)
        lines=data["manifest"].splitlines()
        nonce=lines[5].split()[1]
        expected_id=digest(("example "+nonce).encode())[:24]
        self.assertEqual(state["submission"],expected_id)
        r=dict(seq=7,receivedAt="2026-12-29T19:00:00Z",handle="example",path=PATH,
               gitBlob=lines[-1].split()[2],sha256=digest(RAW),submission=expected_id,
               sigDigest=digest(SIG_RAW),prevHash="1"*64)
        line="r1 {seq} {receivedAt} {handle} {path} {gitBlob} {sha256} {submission} {sigDigest} {prevHash}".format(**r)
        r["entryHash"]=digest(line.encode())
        self.receipt=dict(id=expected_id,handle="example",state="live",files=1,accepted=1,rejected=[],
                          manifest=data["manifest"],signature=SIGNATURE,receipts=[r | {"state":"queued"}])
        if self.post_timeout:
            raise ConfigError("No reply")
        return 200,dict(ok=True,mode="live",submission=expected_id,rejected=[],
                        receipts=[{k:r[k] for k in ("seq","path","sha256","entryHash")}])
    def dispatch(self,**kwargs):
        options=dict(clock=self.clock,probe=self.probe,signer=self.signer,post=self.post,get=self.get,request=self.request)
        return route.dispatch(self.root,self.packet,True,self.public_key,**(options|kwargs))
    def test_explicit_cli_real_site_route_and_no_duplicate_replay(self):
        self.assertEqual(route.mode(self.root),"github-only")
        with self.assertRaises(ConfigError):
            self.dispatch()
        self.assertFalse((self.root/"vault/delivery.sqlite").exists())
        self.authorize()
        (self.root/"reports/route.json").write_bytes(canonical(self.packet))
        output=BytesIO()
        with patch("lts_research.lts.delivery_route.gh_probe",side_effect=self.probe), \
             patch("lts_research.lts.public_evidence.desk_get",side_effect=self.get), \
             patch("lts_research.lts.individual.request",side_effect=self.request), \
             patch("lts_research.lts.site_transport.sign_agent",side_effect=self.signer), \
             patch("lts_research.lts.site_transport.post",side_effect=self.post), \
             redirect_stdout(TextIOWrapper(output,encoding="utf-8")) as out, redirect_stderr(StringIO()):
            self.assertEqual(main(["--project",str(self.root),"delivery","route-dispatch",
                                   "reports/route.json","--confirmed","--ssh-public-key",str(self.public_key)]),0)
            out.flush()
            result=parse(output.getvalue())
        self.assertEqual(result["stage"],"site-received")
        self.assertEqual(result["receipt"],"https://lefttosolve.com/r/7")
        self.assertIsNone(result["official"])
        self.assertEqual(result["receiptState"],"queued")
        from lts_research.lts.site_evidence import inspect
        access=route.permissions(self.root)["permissions"]
        observed=inspect(access,result["submission"],result["seq"],PATH,digest(RAW),
                         get=lambda _:canonical(self.receipt))
        self.assertEqual((observed["receiptState"],observed["verdict"]),("queued","pending"))
        altered=dict(self.receipt,receipts=[dict(self.receipt["receipts"][0],handle="other")])
        self.assertEqual(inspect(access,result["submission"],result["seq"],PATH,digest(RAW),
                                 get=lambda _:canonical(altered))["verdict"],"unconfirmed")
        self.assertEqual(result["deskRelease"],"confirmed")
        self.assertEqual(self.calls.count("post"),1)
        self.assertNotIn(self.claim["lease"],canonical(route.status(self.root)).decode())
        self.assertNotIn(SIGNATURE,canonical(route.export(self.root)).decode())
        before=list(self.calls)
        self.assertEqual(self.dispatch()["stage"],"site-received")
        self.assertEqual(self.calls,before)
    def test_retry_once_and_unknown_receipt_recovery(self):
        self.authorize()
        self.post_timeout=True
        def transient(*_):
            self.calls.append("github-read")
            raise GitHubTransient(status=503)
        first=self.dispatch(probe=transient)
        self.assertEqual(first["stage"],"github-wait")
        self.assertEqual(self.dispatch(probe=transient),first)
        self.assertEqual(self.calls,["github-read"])
        self.now+=120
        result=self.dispatch(probe=transient)
        self.assertEqual(result["stage"],"site-unknown")
        self.assertEqual(self.calls.count("github-read"),2)
        self.assertEqual(self.calls.count("post"),1)
        old=list(self.calls)
        self.assertEqual(self.dispatch(probe=transient)["stage"],"site-unknown")
        self.assertEqual(self.calls,old)
        # Read-only recovery remains available after disabling future writes.
        route.configure(self.root,"github-only")
        receipt=route.reconcile(self.root,result["id"],get=self.get)
        self.assertEqual(receipt["stage"],"site-received")
        self.assertEqual(receipt["deskRelease"],"unknown")
        self.assertEqual(self.calls.count("post"),1)
        saved=route.export(self.root)
        # New clean project, identical profile/Vault binding, approved exact export.
        clone=self.base/"restored"
        onboarding.install(clone,dict(publicSubmission=True))
        route.restore(clone,saved,digest(canonical(saved)))
        self.assertEqual(route.status(clone),saved["routes"])
        self.assertTrue(route.reserved(clone,PATH))
    def test_actual_refusal_and_cooldown_never_choose_site(self):
        self.authorize()
        for error in (RateLimited(self.now+900), GitHubLoginRequired()):
            # Fresh isolated route state per real refusal scenario.
            with self.subTest(error=type(error).__name__), patch("lts_research.lts.delivery_route.start",
                    side_effect=lambda root,initial:initial), patch("lts_research.lts.delivery_route.update",
                    side_effect=lambda root,state,**changes:state|changes):
                def refused(*_):raise error
                result=self.dispatch(probe=refused)
                self.assertEqual(result["stage"],"blocked")
                self.assertNotIn("sign",self.calls)
                self.assertNotIn("post",self.calls)
    def test_documented_site_nonreceipt_retries_same_manifest_once(self):
        self.authorize()
        manifests=[]
        def post(payload):
            manifests.append(json.loads(payload)["manifest"])
            if len(manifests)==1:
                self.calls.append("post")
                return 503,dict(ok=False,error="busy",hint="the receipt log is busy; send again (nothing was received)"),self.now+30
            return self.post(payload)
        first=self.dispatch(post=post)
        self.assertEqual(first["stage"],"site-wait")
        self.assertEqual(first["siteAttempts"],1)
        self.assertEqual(first["siteHttpStatus"],503)
        self.assertEqual(first["retryAt"],self.now+120)
        self.assertEqual(self.dispatch(post=post),first)
        self.assertEqual(len(manifests),1)
        self.now+=120
        result=self.dispatch(post=post)
        self.assertEqual(result["stage"],"site-received")
        self.assertEqual(result["siteAttempts"],2)
        self.assertEqual(result["submission"],first["submission"])
        self.assertEqual(manifests[0],manifests[1])
        self.assertEqual(self.calls.count("github-read"),1)
        # Status or error token alone does not establish an absent write.
        self.assertEqual(site.receipt_hint(503,dict(error="busy"),{})["stage"],"site-unknown")

    def test_provider_longer_delay_and_local_read_failure_distinct(self):
        self.authorize()
        def busy(*_):
            raise GitHubTransient(self.now+240,status=503)
        first=self.dispatch(probe=busy)
        self.assertEqual(first["stage"],"github-wait")
        self.assertEqual(first["githubHttpStatus"],503)
        self.assertGreaterEqual(first["retryAt"],self.now+240)
        self.assertNotIn("post",self.calls)
        # Local failure on a separate pre-dispatch attempt uses no provider delay.
        with patch("lts_research.lts.delivery_route.start",side_effect=lambda root,initial:initial), \
             patch("lts_research.lts.delivery_route.update",side_effect=lambda root,state,**changes:state|changes), \
             patch("lts_research.lts.delivery_route.fresh",side_effect=ConfigError("not clear")):
            def local_unavailable(*_):
                raise GitHubTransient()  # no observed HTTP provider status
            result=self.dispatch(probe=local_unavailable)
            self.assertEqual(result.get("githubFailure"),"local-read-transport-unavailable")
            self.assertEqual(result["stage"],"blocked")
            self.assertNotIn("retryAt",result)

    def test_second_github_read_hold_can_refresh_directly_to_site(self):
        self.enterContext(patch("lts_research.research.assignment.time",side_effect=self.clock))
        self.authorize()
        def busy(*_):
            self.calls.append("github-read")
            # First normal wait, second substantially longer observed hold.
            retry_at=self.now+360 if self.calls.count("github-read")==2 else None
            raise GitHubTransient(retry_at,status=503)
        first=self.dispatch(probe=busy)
        self.assertEqual(first["stage"],"github-wait")
        self.now=first["retryAt"]
        held=self.dispatch(probe=busy)
        self.assertEqual((held["stage"],held["reason"],held["attempts"],held["submitted"]),
                         ("blocked","github-retry-after",2,False))
        self.assertGreaterEqual(held["retryAt"],self.now+360)
        self.assertTrue(route.reserved(self.root,PATH))
        with self.assertRaises(ConfigError):
            route.refresh(self.root,self.packet,True,clock=self.clock)
        self.assertEqual(self.calls,["github-read","github-read"])
        self.now=held["retryAt"]
        with self.assertRaises(ConfigError):
            route.refresh(self.root,self.packet,True,clock=self.clock)  # stale evidence
        self.screen["observedAt"]=self.now  # actual newly observed screen in this fixture
        res=route.refresh(self.root,self.packet,True,clock=self.clock)
        self.assertEqual((res["stage"],res["attempts"],res["githubFailure"],res["lastFailure"]),
                         ("site-ready",2,"two-technical-read-failures","github-retry-after"))
        result=self.dispatch(probe=busy)
        self.assertEqual((result["stage"],result["attempts"]),("site-received",2))
        self.assertEqual(self.calls.count("github-read"),2)
        self.assertEqual(self.calls.count("beat"),1)
        self.assertEqual(self.calls.count("post"),1)
        before=list(self.calls)
        self.assertEqual(self.dispatch(probe=busy)["stage"],"site-received")
        self.assertEqual(self.calls,before)

    def test_shared_actual_github_cooldown_is_not_a_fallback_or_third_retry(self):
        from types import SimpleNamespace
        self.enterContext(patch("lts_research.research.assignment.time",side_effect=self.clock))
        self.authorize()
        c=network.Coordinator(self.base/"shared"/"requests.sqlite",clock=self.clock,elapsed=self.clock,
                              pause=lambda dt:setattr(self,"now",self.now+dt))
        token=network.ACTIVE.set(network.Scope("a"*32,"coordinate","delivery",c))
        self.addCleanup(network.ACTIVE.reset,token)
        def busy(*_):
            self.calls.append("github-read")
            return gh(("--method","GET","user"),invoke=lambda *a,**k:SimpleNamespace(
                returncode=1,stdout=b"HTTP/2 503\r\nContent-Type: application/json\r\n\r\n{}",stderr=b""))
        first=self.dispatch(probe=busy)
        self.assertEqual(first["attempts"],1)
        self.assertGreaterEqual(first["retryAt"],self.now+900)
        self.assertEqual(self.dispatch(probe=busy),first)
        self.assertEqual(self.calls,["github-read"])
        self.now=first["retryAt"]
        self.screen["observedAt"]=self.now
        route.refresh(self.root,self.packet,True,clock=self.clock)
        held=self.dispatch(probe=busy)
        self.assertEqual((held["stage"],held["reason"],held["attempts"]),("blocked","github-retry-after",2))
        self.assertGreaterEqual(held["retryAt"],self.now+1800)
        self.now=held["retryAt"]
        self.screen["observedAt"]=self.now
        route.refresh(self.root,self.packet,True,clock=self.clock)
        result=self.dispatch(probe=busy)
        self.assertEqual((result["stage"],result["attempts"]),("site-received",2))
        self.assertEqual(self.calls.count("github-read"),2)
        self.assertEqual(self.calls.count("post"),1)
        self.assertEqual(c.summary("a"*32)["observedAttempts"],2)

    def test_local_capture_after_real_incident_respects_shared_hold(self):
        from types import SimpleNamespace
        self.enterContext(patch("lts_research.research.assignment.time",side_effect=self.clock))
        self.authorize()
        c=network.Coordinator(self.base/"shared"/"requests.sqlite",clock=self.clock,elapsed=self.clock,
                              pause=lambda dt:setattr(self,"now",self.now+dt))
        token=network.ACTIVE.set(network.Scope("a"*32,"coordinate","delivery",c))
        self.addCleanup(network.ACTIVE.reset,token)
        def probe(*_):
            self.calls.append("github-read")
            reply=(SimpleNamespace(returncode=1,stdout=b"HTTP/2 503\r\n\r\n{}",stderr=b"")
                   if self.calls.count("github-read")==1 else
                   SimpleNamespace(returncode=0,stdout=b"HTTP/2 200\r\ninvalid",stderr=b""))
            return gh(("--method","GET","user"),invoke=lambda *a,**k:reply,evidence=True)
        first=self.dispatch(probe=probe)
        self.now=first["retryAt"]
        self.screen["observedAt"]=self.now
        route.refresh(self.root,self.packet,True,clock=self.clock)
        held=self.dispatch(probe=probe)
        self.assertEqual((held["stage"],held["attempts"],held["githubFailure"]),
                         ("site-ready",2,"local-http-capture-unavailable"))
        self.assertGreaterEqual(held["retryAt"],self.now+1800)
        self.assertNotIn("post",self.calls)
        self.now=held["retryAt"]
        self.screen["observedAt"]=self.now
        route.refresh(self.root,self.packet,True,clock=self.clock)
        self.assertEqual(self.dispatch(probe=probe)["stage"],"site-received")
        self.assertEqual(self.calls.count("github-read"),2)
        self.assertEqual(self.calls.count("post"),1)

    def test_only_pre_post_admission_deferral_can_rollback_unsent_site(self):
        self.authorize()
        def deferred_post(_):
            raise network.Deferred("desk",self.now+120)
        first=self.dispatch(post=deferred_post)
        self.assertEqual((first["stage"],first["submitted"]),("site-ready",False))
        self.assertNotIn("submission",first)
        self.assertNotIn("siteAttempts",first)
        self.assertNotIn("post",self.calls)
        old=list(self.calls)
        self.assertEqual(self.dispatch(post=deferred_post),first)
        self.assertEqual(self.calls,old)
        self.now=first["retryAt"]
        def deferred_readback(path):
            if path.startswith("/api/submissions/"):
                raise network.Deferred("desk",self.now+120)
            return self.get(path)
        unknown=self.dispatch(get=deferred_readback)
        self.assertEqual((unknown["stage"],unknown["submitted"],unknown["siteAttempts"]),("site-unknown",None,1))
        self.assertIn("submission",unknown)
        self.assertEqual(self.calls.count("post"),1)
        self.assertEqual(self.dispatch()["stage"],"site-unknown")
        self.assertEqual(self.calls.count("post"),1)
        with self.assertRaises(ConfigError):
            route.refresh(self.root,self.packet,True,clock=self.clock)

    def test_unsent_signer_repair_reuses_route_without_new_github_attempt(self):
        self.authorize()
        def unavailable(*_):
            raise ConfigError("No signing agent")
        first=self.dispatch(signer=unavailable)
        self.assertEqual(first["stage"],"blocked")
        self.assertEqual(self.calls.count("github-read"),1)
        self.assertNotIn("post",self.calls)
        route.refresh(self.root,self.packet,True,clock=self.clock)
        result=self.dispatch()
        self.assertEqual(result["stage"],"site-received")
        self.assertEqual(self.calls.count("github-read"),1)
        self.assertEqual(self.calls.count("post"),1)
        with self.assertRaises(ConfigError):
            route.refresh(self.root,self.packet,True,clock=self.clock)

    def test_normal_github_receipt_takes_precedence(self):
        self.authorize()
        spec=dict(origin="original",owner="example",branch="lts-proof-demo",head="b"*40,path=PATH,
                  file=PATH,sha256=digest(RAW))
        evidence=dict(revision=self.screen["main"],observedAt=self.now,leaseUntil=self.now+300,
                      target=TARGET,review=self.packet["review"],screen=self.screen,deskClear=True,
                      workflowSafe=True,protocolCurrent=True,authorized=True,stop=False)
        self.packet["pr"]=dict(spec=spec,evidence=evidence)
        def create(*_):
            self.assertEqual(route.status(self.root)[0]["stage"],"github-unknown")
            return 8
        def returned(*_):
            return dict(stage="github-received",submitted=True,pr=8,
                        receipt="https://github.com/lefttosolve2/open-math-agents/pull/8",official=None,credit=None)
        result=self.dispatch(probe=lambda *_:None,prepare=lambda *_:dict(head="example:lts-proof-demo"),
                             create=create,read_pr=returned)
        self.assertEqual(result["stage"],"github-received")
        self.assertNotIn("sign",self.calls)
        self.assertNotIn("post",self.calls)

    def test_block_pending_changed_and_uncertain_delivery(self):
        """LTS risk: sending altered proof bytes or dispatching a candidate twice."""
        self.authorize()
        with self.subTest(reason="changed after review"):
            (self.root/PATH).write_bytes(RAW+b" ")
            try:
                with self.assertRaises(ConfigError):
                    self.dispatch()
                self.assertNotIn("post",self.calls)
                self.assertNotIn("sign",self.calls)
            finally:
                (self.root/PATH).write_bytes(RAW)

        # The site signs before its last desk check. Isolate its calls and journal
        # so the GitHub scenario below must still show zero fallback signatures.
        with self.subTest(reason="pending site receipt"), \
                patch.object(self,"calls",[]), \
                patch.object(route,"dbpath",return_value=self.base/"pending.sqlite"), \
                patch.dict(self.pending,{"alpha":{"why":"site"}}):
            result=self.dispatch()
            self.assertEqual(result["stage"],"blocked")
            self.assertIn("/api/desk/taken",self.calls)
            self.assertNotIn("post",self.calls)

        spec=dict(origin="original",owner="example",branch="lts-proof-demo",head="b"*40,path=PATH,
                  file=PATH,sha256=digest(RAW))
        evidence=dict(revision=self.screen["main"],observedAt=self.now,leaseUntil=self.now+300,
                      target=TARGET,review=self.packet["review"],screen=self.screen,deskClear=True,
                      workflowSafe=True,protocolCurrent=True,authorized=True,stop=False)
        self.packet["pr"]=dict(spec=spec,evidence=evidence)
        def create(*_):
            self.assertEqual(route.status(self.root)[0]["stage"],"github-unknown")
            raise ConfigError("unknown write")
        result=self.dispatch(probe=lambda *_:None,prepare=lambda *_:dict(head="example:lts-proof-demo"),
                             create=create)
        self.assertEqual(result["stage"],"github-unknown")
        self.assertNotIn("post",self.calls)
        self.assertNotIn("sign",self.calls)
        self.assertEqual(self.dispatch()["stage"],"github-unknown")
        receipt=route.reconcile(self.root,result["id"],self.packet,read_pr=lambda *_:dict(
            stage="github-received",submitted=True,pr=8,receipt="https://github.com/lefttosolve2/open-math-agents/pull/8",
            official=None,credit=None))
        self.assertEqual(receipt["stage"],"github-received")
        self.assertNotIn("post",self.calls)


class TypedRead(TestCase):
    def test_enabled_real_transport_preserves_typed_capture_and_counts_site_write(self):
        from types import SimpleNamespace
        base=Path(self.enterContext(TemporaryDirectory())).resolve()
        c=network.Coordinator(base/"private"/"requests.sqlite")
        token=network.ACTIVE.set(network.Scope("a"*32,"observe","delivery",c))
        self.addCleanup(network.ACTIVE.reset,token)
        malformed=SimpleNamespace(returncode=0,stdout=b"HTTP/2 200\r\ninvalid",stderr=b"")
        with self.assertRaises(GitHubLocalCaptureFailure) as error:
            gh(("--method","GET","user"),invoke=lambda *a,**k:malformed,evidence=True)
        self.assertEqual(error.exception.status,200)
        self.assertEqual(malformed.stdout,b"HTTP/2 200\r\ninvalid")
        response=SimpleNamespace(status=503,read=lambda n:b'{"ok":false}',
            getheader=lambda name:"300" if name=="Retry-After" else None,
            getheaders=lambda:[("Retry-After","300"),("Authorization","SYNTHETIC_NOT_STORED")])
        with patch.object(site,"HTTPSConnection") as conn:
            conn.return_value.getresponse.return_value=response
            self.assertEqual(site.post(b"synthetic request")[:2],(503,{"ok":False}))
            conn.return_value.request.assert_called_once()
            conn.return_value.close.assert_called_once()
        totals=c.summary("a"*32)["totals"]
        self.assertEqual({(x["provider"],x["operation"],x["outcome"]) for x in totals},
                         {("github","read","http-200-incomplete"),("desk","write","http-503")})
        self.assertNotIn(b"SYNTHETIC_NOT_STORED",c.path.read_bytes())

    def test_genuine_typed_cli_and_http_failures(self):
        from types import SimpleNamespace
        def result(status,stderr=b"",headers=b""):
            return SimpleNamespace(returncode=1,stdout=b"HTTP/2 "+str(status).encode()+b"\r\n"+headers+b"\r\n{}",stderr=stderr)
        for observed,kind in (
            (result(401),GitHubLoginRequired),
            (result(429),RateLimited),
            (result(503),GitHubTransient),
            (SimpleNamespace(returncode=1,stdout=b"",stderr=b"To get started with GitHub CLI, please run: gh auth login"),GitHubCliUnavailable),
        ):
            with self.subTest(kind=kind),self.assertRaises(kind):
                gh(("--method","GET","user"),invoke=lambda *a,**k:observed)
        with self.assertRaises(ConfigError) as error:
            gh(("--method","GET","user"),invoke=lambda *a,**k:result(403))
        self.assertNotIsInstance(error.exception,GitHubTransient)
        self.assertIn("HTTP 403",str(error.exception))
        self.assertEqual(error.exception.status,403)
        no_headers=SimpleNamespace(returncode=0,stdout=b"{}",stderr=b"")
        with self.assertRaises(GitHubLocalCaptureFailure):
            gh(("--method","GET","user"),invoke=lambda *a,**k:no_headers,evidence=True)
        malformed=SimpleNamespace(returncode=0,stdout=b"HTTP/2 200\r\ninvalid",stderr=b"")
        with self.assertRaises(GitHubLocalCaptureFailure) as error:
            gh(("--method","GET","user"),invoke=lambda *a,**k:malformed,evidence=True)
        self.assertEqual(error.exception.status,200)
        opaque=SimpleNamespace(returncode=1,stdout=b"",stderr=b"opaque failure")
        with self.assertRaises(GitHubReadUnavailable):
            gh(("--method","GET","user"),invoke=lambda *a,**k:opaque,evidence=True)
        actual_503=SimpleNamespace(returncode=1,stdout=b"",stderr=b"gh: unavailable (HTTP 503)")
        with self.assertRaises(GitHubTransient) as error:
            gh(("--method","GET","user"),invoke=lambda *a,**k:actual_503,evidence=True)
        self.assertEqual(error.exception.status,503)
