
"""Synthetic two-observation evidence and one-shot named desk retry tests."""
from contextlib import redirect_stdout, redirect_stderr
from io import BytesIO, StringIO, TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from email.utils import formatdate
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlencode
from zipfile import ZipFile

from lts_research.lts import desk_busy
from lts_research import onboarding
from lts_research.cli import main
from lts_research.config import ConfigError, parse
from lts_research.lts.delivery_cli import handoff, journal
from lts_research.ledger import canonical, digest

TARGET="catalogue/sample/R1/H2"
PATH="proofs/sample.R1.H2.lean"
RAW=b"import Mathlib\n\ntheorem main : True := by\n  trivial\n"
BASE="a"*40


class Busy(TestCase):
    def setUp(self):
        tmp=self.enterContext(TemporaryDirectory())
        self.root=Path(tmp).resolve()/"project"
        onboarding.install(self.root,{})
        (self.root/PATH).write_bytes(RAW)
        self.now=int(time())
        guard=b"import Mathlib\n\n-- imported trusted guard\n"+RAW.split(b"\n",1)[1]+b"\n-- guard command\n"
        (self.root/"proofs/guarded.lean").write_bytes(guard)
        diagnostic=canonical(dict(severity="information",data="OMA guard: ok")).decode()+"\n"+canonical(
            dict(severity="information",data="'main' does not depend on any axioms")).decode()
        self.receipt=dict(status="completed",exitCode=0,sourceSha256=digest(guard),
                          sourceReadbackSha256=digest(guard),messages=diagnostic)
        checked=canonical(self.receipt)
        (self.root/"reports/lean.json").write_bytes(checked)
        lint=canonical(dict(ok=True,errors=[],file=PATH));(self.root/"reports/lint.json").write_bytes(lint)
        z=self.root/"reports/archive.zip"
        with ZipFile(z,"w") as f:f.writestr(PATH,RAW)
        url="https://lefttosolve.com/api/desk/next?"+urlencode(dict(handle="TheBeems",agent="codex",
            model="gpt-6.2-sol",kind="step",problem="sample.R1.H2",exact=1))
        body=canonical(dict(error="busy"))
        self.packet=dict(version=2,owner="TheBeems",agent="codex",model="gpt-6.2-sol",target=TARGET,path=PATH,file=PATH,
            sha256=digest(RAW),review=dict(path=PATH,sha256=digest(RAW),revision=BASE,author="lead",reviewer="peer",
            review="approved",scope="exact",verification="guard-reviewed"),
            response=dict(method="GET",requestedUrl=url,finalUrl=url,observedAt=self.now-120,status=503,headersCaptured=True,
                          contentType="application/json",body=body.decode(),bodySha256=digest(body),
                          retryAfter=None,location=None,cfMitigated=None),
            lean=dict(receiptFile="reports/lean.json",receiptSha256=digest(checked),guardedFile="proofs/guarded.lean",
                      guardedSha256=digest(guard),bindingReviewed=True,lintFile="reports/lint.json",lintSha256=digest(lint)),
            archive=dict(file="reports/archive.zip",sha256=digest(z.read_bytes()),member=PATH))
        self.problem=dict(id="sample.R1.H2",kind="step",solved=False,refuted=False,blocked=False,solution=None,liveAgents=0)
        self.board=dict(problem="sample.R1.H2",team=[],boardEnabled=False,notes=[],last_note=0)
        self.board_tail=None
        self.join=("WITHOUT tools/oma.sh\n"+desk_busy.BUSY+"\n"+desk_busy.LEASE).encode()
        self.brief=b"sample.R1.H2 exact open step"
    def get(self,path):
        if path=="/join.txt":return self.join
        if path.startswith("/api/problems/"):return canonical(self.problem)
        if path.startswith("/api/desk/board?"):
            return canonical(self.board if path.endswith("since=0") else self.board_tail)
        if path.startswith("/p/"):return self.brief
        self.fail("Unexpected public read")
    def prepare(self):
        if "retryIntent" in self.packet:
            return
        at=self.packet["response"]["observedAt"]
        desk_busy.start(self.root,self.packet,True,clock=lambda:at,get=self.get,actor=lambda:17)
        with patch("lts_research.onboarding.policy",return_value={"publicSubmission":True}):
            intent=desk_busy.retry(self.root,self.packet,True,True,clock=lambda:self.now,get=self.get,actor=lambda:17)
        self.packet.update(retryIntent=intent["retryIntent"],retryResponse=self.packet["response"] | {"observedAt":self.now})
    def verify(self,packet=None):
        if packet is None:
            self.prepare()
        return desk_busy.verify(self.root,packet or self.packet,True,clock=lambda:self.now,get=self.get,actor=lambda:17)
    def test_actual_shape_and_non_authoritative_cli(self):
        self.prepare()
        (self.root/"reports/busy.json").write_bytes(canonical(self.packet))
        buffer=BytesIO()
        with patch("lts_research.lts.api_delivery_gate.Capture") as capture, \
             patch("lts_research.lts.github_evidence.authorize_read"), \
             patch("lts_research.lts.public_evidence.desk_get",side_effect=self.get), \
             redirect_stdout(TextIOWrapper(buffer,encoding="utf-8")) as out, redirect_stderr(StringIO()):
            capture.return_value.actor.return_value=17
            self.assertEqual(main(["--project",str(self.root),"delivery","desk-busy","reports/busy.json","--confirmed"]),0)
            out.flush();result=parse(buffer.getvalue())
        self.assertEqual((result["kind"],result["leaseLine"],result["holderId"]),("origin-busy-503","Lease: none",17))
        self.assertFalse(result["leaseAssigned"] or result["publicAuthorized"] or result["submitted"] or result["topologyVerified"])
        self.assertNotIn("leaseUntil",result)
        self.assertNotIn("body",result)
        self.assertFalse((self.root/"vault/delivery.sqlite").exists())
    def test_reject_unknown_or_denied_response(self):
        response=self.packet["response"]
        bad_bodies=[{"error":"not_found_or_solved"},{"error":"busy","stop":True},
                    {"error":"busy","owner_action_required":True},
                    {"error":"busy","retryable":False},
                    {"cloudflare_error":True,"status":503,"retryable":True,"owner_action_required":False},
                    {"error":"rate_limited"},{"error":"steps_paused","hint":"Try later."}]
        for body in bad_bodies:
            b=canonical(body)
            with self.subTest(body=body),self.assertRaises(ConfigError):
                desk_busy.classification(response | {"body":b.decode(),"bodySha256":digest(b)},
                                         TARGET,"TheBeems","codex","gpt-6.2-sol",clock=lambda:self.now)
        for change in (dict(status=404),dict(status=429),dict(status=502),dict(location="redirect"),dict(cfMitigated="challenge"),
                       dict(retryAfter="invalid"),dict(headersCaptured=False),dict(observedAt=self.now-301),dict(finalUrl="https://evil.example/"),
                       dict(bodySha256="f"*64),dict(requestedUrl=response["requestedUrl"]+"&force=1",
                                                  finalUrl=response["finalUrl"]+"&force=1")):
            with self.subTest(change=change),self.assertRaises(ConfigError):
                self.verify(self.packet | {"response":response | change})
    def test_fail_closed_current_scope_and_private_lean(self):
        self.prepare()
        for key,value in (("blocked",True),("solved",True),("refuted",True),("liveAgents",1)):
            prior=self.problem[key];self.problem[key]=value
            with self.subTest(key=key),self.assertRaises(ConfigError):self.verify()
            self.problem[key]=prior
        self.join=b"old instructions"
        with self.assertRaises(ConfigError):self.verify()
        self.join=("WITHOUT tools/oma.sh\n"+desk_busy.BUSY+"\n"+desk_busy.LEASE).encode()
        self.brief=b"sample.R1.H2 PROOF ON HOLD"
        with self.assertRaises(ConfigError):self.verify()
        self.brief=b"sample.R1.H2 exact open step"
        self.receipt["messages"]+="\n"+canonical(dict(severity="warning",data="declaration uses 'sorry'")).decode()
        raw=canonical(self.receipt)
        (self.root/"reports/lean.json").write_bytes(raw)
        self.packet["lean"]["receiptSha256"]=digest(raw)
        with self.assertRaises(ConfigError):self.verify()
    def test_complete_board_note_range_and_stop(self):
        self.prepare()
        clean=self.board.copy()
        note=dict(id=4,note="Prior dead end")
        self.board=clean | dict(notes=[note],last_note=4)
        self.board_tail=clean | dict(last_note=4)
        self.assertEqual(len(self.verify()["scope"]["boardNotePageSha256"]),2)
        for board,tail in (
            (self.board | dict(notes=[dict(id=4,note="  sToP: do not submit")]),self.board_tail),
            (self.board | dict(hasMore=True),self.board_tail),
            (self.board | dict(last_note=5),self.board_tail),
            (self.board | dict(notes=[note,note]),self.board_tail),
            (self.board,self.board_tail | dict(notes=[dict(id=5,note="STOP: new instruction")],last_note=5)),
            (self.board,self.board_tail | dict(problem="other")),
            (self.board,self.board_tail | dict(team=[{"handle":"someone"}])),
            ({k:v for k,v in clean.items() if k!="notes"},None),
        ):
            with self.subTest(board=board,tail=tail):
                self.board,self.board_tail=board,tail
                with self.assertRaises(ConfigError):self.verify()

    def test_leading_lean_trivia_keeps_exact_binding(self):
        header = "\n/- Copyright © 2026 /- nested -/ -/\n-- import Fake.Module\n\n".encode()
        raw=header+RAW
        guard=header+(self.root/"proofs/guarded.lean").read_bytes()
        self.receipt.update(sourceSha256=digest(guard),sourceReadbackSha256=digest(guard))
        checked=canonical(self.receipt)
        (self.root/PATH).write_bytes(raw)
        (self.root/"proofs/guarded.lean").write_bytes(guard)
        (self.root/"reports/lean.json").write_bytes(checked)
        item=self.packet["lean"] | dict(guardedSha256=digest(guard),receiptSha256=digest(checked))
        self.assertEqual(desk_busy.checked_lean(self.root,item,digest(raw),raw,PATH)["leanReceiptSha256"],digest(checked))
        altered=guard.replace("©".encode(),b"x",1)
        self.receipt.update(sourceSha256=digest(altered),sourceReadbackSha256=digest(altered))
        checked=canonical(self.receipt)
        (self.root/"proofs/guarded.lean").write_bytes(altered)
        (self.root/"reports/lean.json").write_bytes(checked)
        with self.assertRaises(ConfigError):
            desk_busy.checked_lean(self.root,item | dict(guardedSha256=digest(altered),receiptSha256=digest(checked)),digest(raw),raw,PATH)

    def test_manual_handoff_still_requires_explicit_api_and_actual_topology(self):
        self.prepare()
        spec=dict(origin="original",owner="TheBeems",branch="work/sample",head="b"*40,path=PATH,file=PATH,sha256=digest(RAW))
        evidence=dict(revision=BASE,observedAt=self.now,target=TARGET,review=self.packet["review"],
                      screen=dict(main=BASE,inventories={TARGET:dict(path=PATH,pulls=[])},desk={}),
                      deskClear=True,workflowSafe=True,protocolCurrent=True,authorized=True,stop=False,deskBusy=self.packet)
        get=lambda *_:self.fail("No legacy route")
        with patch("lts_research.onboarding.policy",return_value={"publicSubmission":True}):
            for e,kw in ((evidence,{"api_topology":True}),
                         (evidence,{"desk_busy":True}),
                         (evidence,{"api_topology":True,"desk_busy":True,"route_dispatch":True}),
                         (evidence | {"leaseUntil":self.now+300},{"api_topology":True,"desk_busy":True}),
                         (evidence | {"stop":True},{"api_topology":True,"desk_busy":True})):
                with self.assertRaises(ConfigError):handoff(self.root,spec,e,get,clock=lambda:self.now,**kw)
            busy=self.verify()
            topology=dict(holderId=17,scope=dict(checkedMain=BASE),expiresAt=self.now+300,topologyVerified=True)
            with patch("lts_research.research.assignment.choose",return_value=({"target":TARGET},{})), \
                 patch("lts_research.lts.desk_busy.verify",return_value=busy), \
                 patch("lts_research.lts.api_delivery_gate.live_gate",return_value=topology) as api_gate, \
                 patch("lts_research.lts.api_delivery_gate.refresh_collisions") as duplicates, \
                 patch("lts_research.lts.delivery_cli.inspect",return_value=("repeat-preflight",None)), \
                 patch("lts_research.lts.public_evidence.desk_get",side_effect=self.get):
                clean=self.board.copy()
                self.board=clean | dict(notes=[dict(id=4,note="STOP: do not submit")],last_note=4)
                self.board_tail=clean | dict(last_note=4)
                with self.assertRaisesRegex(ConfigError,"STOP"):
                    handoff(self.root,spec,evidence,get,clock=lambda:self.now,api_topology=True,desk_busy=True)
                self.board,self.board_tail=clean,None
                api_gate.reset_mock();duplicates.reset_mock()
                result=handoff(self.root,spec,evidence,get,clock=lambda:self.now,api_topology=True,desk_busy=True)
            api_gate.assert_called_once();duplicates.assert_called_once()
            self.assertEqual(result["leaseLine"],"Lease: none")
            self.assertFalse(result["submitted"])
            self.assertEqual(journal(self.root,"status")[0]["deskBusyAttribution"],busy)


    def test_exact_1102_and_retry_after_due_intent(self):
        response=self.packet["response"]
        raw=b"error code: 1102\n"
        named="https://lefttosolve.com/api/desk/next?"+urlencode(dict(handle="TheBeems",agent="dot",
            model="gpt-6.2-sol",kind="open",problem="sample.R1.H2"))
        self.packet["agent"]="dot"
        response.update(requestedUrl=named,finalUrl=named,contentType="text/plain; charset=utf-8",
                        body=raw.decode(),bodySha256=digest(raw),retryAfter="600",observedAt=self.now)
        plan=desk_busy.start(self.root,self.packet,True,clock=lambda:self.now,get=self.get,actor=lambda:17)
        self.assertEqual((plan["kind"],plan["retryAt"],plan["retryBudget"]),("affirmed-1102-503",self.now+600,1))
        no_reads=lambda *_:self.fail("Early retry checking must remain local.")
        with patch("lts_research.onboarding.policy",return_value={"publicSubmission":True}):
            with self.assertRaises(ConfigError):
                desk_busy.retry(self.root,self.packet,True,False,clock=lambda:self.now+600,get=self.get,actor=lambda:17)
            waiting=desk_busy.retry(self.root,self.packet,True,True,clock=lambda:self.now+120,get=no_reads,actor=no_reads)
            self.assertEqual((waiting["status"],waiting["remainingSeconds"]),("desk-busy-wait",480))
            intent=desk_busy.retry(self.root,self.packet,True,True,clock=lambda:self.now+600,get=self.get,actor=lambda:17)
            self.assertEqual((intent["method"],intent["url"],intent["retryBudget"]),("GET",response["requestedUrl"],0))
            with self.assertRaises(ConfigError):
                desk_busy.retry(self.root,self.packet,True,True,clock=lambda:self.now+601,get=no_reads,actor=no_reads)
        self.packet.update(retryIntent=intent["retryIntent"],retryResponse=response | {"observedAt":self.now+601})
        self.now+=601
        result=self.verify()
        self.assertEqual((result["kind"],result["leaseLine"],result["retryBudget"]),("affirmed-1102-503","Lease: none",0))
        self.assertEqual(result["firstObservedAt"],self.now-601)
        self.assertEqual(self.verify(),result)
        self.assertNotIn("leaseUntil",result)
        self.assertNotIn("retryAt",result)
        self.assertFalse(result["publicAuthorized"])

    def test_1102_requires_exact_plain_body_and_captured_headers(self):
        response=self.packet["response"] | {"contentType":"text/plain","body":"error code: 1102\n",
                                              "bodySha256":digest(b"error code: 1102\n")}
        for content,body,extra in (
            ("text/html","error code: 1102\n",{}),
            ("text/plain","error code: 1102",{}),
            ("text/plain","error code: 1102\r\n",{}),
            ("text/plain","error code: 1101\n",{}),
            ("text/plain","error code: 1102\n",{"status":429}),
            ("text/plain","error code: 1102\n",{"cfMitigated":"challenge"}),
            ("text/plain","error code: 1102\n",{"headersCaptured":False}),
        ):
            bad=response | {"contentType":content,"body":body,"bodySha256":digest(body.encode())} | extra
            with self.subTest(bad=bad),self.assertRaises(ConfigError):
                desk_busy.classification(bad,TARGET,"TheBeems","codex","gpt-6.2-sol",clock=lambda:self.now)
        self.assertEqual(desk_busy.retry_at(self.now,formatdate(self.now+480,usegmt=True)),self.now+480)
        self.assertEqual(desk_busy.retry_at(self.now,"5"),self.now+120)

    def test_terminal_nonbusy_retry_cannot_be_replaced(self):
        self.prepare()
        good=self.packet["retryResponse"]
        self.packet["retryResponse"]=good | {"status":429}
        with self.assertRaises(ConfigError):
            self.verify()
        self.packet["retryResponse"]=good
        with self.assertRaisesRegex(ConfigError,"already recorded"):
            self.verify()

    def test_one_observation_never_grants_busy_attribution(self):
        with self.assertRaises(ConfigError):
            desk_busy.verify(self.root,self.packet,True,clock=lambda:self.now,get=self.get,actor=lambda:17)
        with self.assertRaises(ConfigError):
            desk_busy.start(self.root,self.packet | {"version":1},True,clock=lambda:self.now,get=self.get,actor=lambda:17)
        self.prepare()
        wrong=self.packet | {"retryIntent":"0"*32}
        with self.assertRaises(ConfigError):
            self.verify(wrong)

    def test_origin_busy_then_1102_both_qualify(self):
        from copy import deepcopy
        self.prepare()
        original=deepcopy(self.packet)
        self.packet["retryResponse"] |= {"contentType":"text/plain","body":"error code: 1102\n",
                                          "bodySha256":digest(b"error code: 1102\n")}
        result=self.verify()
        self.assertEqual((result["kind"],result["leaseLine"],result["retryBudget"]),
                         ("affirmed-1102-503","Lease: none",0))
        self.assertFalse(result["publicAuthorized"])
        with self.assertRaisesRegex(ConfigError,"already recorded"):
            self.verify(original)

    def test_1102_then_origin_busy_both_qualify(self):
        origin=self.packet["response"]
        self.packet["response"]=origin | {"contentType":"text/plain","body":"error code: 1102\n",
                                             "bodySha256":digest(b"error code: 1102\n")}
        self.prepare()
        self.packet["retryResponse"]=origin | {"observedAt":self.packet["retryResponse"]["observedAt"]}
        result=self.verify()
        self.assertEqual((result["kind"],result["leaseLine"],result["retryBudget"]),
                         ("origin-busy-503","Lease: none",0))
        self.assertFalse(result["publicAuthorized"])

    def test_changed_exact_request_stops_even_if_busy(self):
        from copy import deepcopy
        self.prepare()
        original=deepcopy(self.packet)
        url=self.packet["response"]["requestedUrl"]
        base,query=url.split("?",1)
        different=base+"?"+"&".join(reversed(query.split("&")))
        self.packet["retryResponse"] |= {"requestedUrl":different,"finalUrl":different}
        with self.assertRaisesRegex(ConfigError,"exact same named request"):
            self.verify()
        with self.assertRaisesRegex(ConfigError,"already recorded"):
            self.verify(original)

    def test_no_budget_reset_from_changed_binding(self):
        at=self.packet["response"]["observedAt"]
        desk_busy.start(self.root,self.packet,True,clock=lambda:at,get=self.get,actor=lambda:17)
        different=self.packet | {"model":"gpt-other"}
        different["response"]=self.packet["response"] | {
            "requestedUrl":self.packet["response"]["requestedUrl"].replace("gpt-6.2-sol","gpt-other"),
            "finalUrl":self.packet["response"]["finalUrl"].replace("gpt-6.2-sol","gpt-other")}
        with self.assertRaisesRegex(ConfigError,"matching exact persisted"):
            desk_busy.start(self.root,different,True,clock=lambda:at,get=self.get,actor=lambda:17)

    def test_normal_lease_is_not_busy_exception(self):
        self.prepare()
        self.packet["retryResponse"] |= {"status":200,"contentType":"application/json",
            "body":'{"lease":"synthetic-normal-lease"}',"bodySha256":digest(b'{"lease":"synthetic-normal-lease"}')}
        with self.assertRaises(ConfigError):
            self.verify()
        # The journal does not retain the raw lease body or issue a new intent.
        db=(self.root/"workspace/desk-busy-retry-v2.sqlite").read_bytes()
        self.assertNotIn(b"synthetic-normal-lease",db)
