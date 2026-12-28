
"""Synthetic evidence for the explicit manual 503 origin-busy exception."""
from contextlib import redirect_stdout, redirect_stderr
from io import BytesIO, StringIO, TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlencode
from zipfile import ZipFile

from lts_research import desk_busy, onboarding
from lts_research.cli import main
from lts_research.config import ConfigError, parse
from lts_research.delivery_cli import handoff, journal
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
        self.packet=dict(version=1,owner="TheBeems",agent="codex",model="gpt-6.2-sol",target=TARGET,path=PATH,file=PATH,
            sha256=digest(RAW),review=dict(path=PATH,sha256=digest(RAW),revision=BASE,author="lead",reviewer="peer",
            review="approved",scope="exact",verification="guard-reviewed"),
            response=dict(method="GET",requestedUrl=url,finalUrl=url,observedAt=self.now,status=503,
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
    def verify(self,packet=None):
        return desk_busy.verify(self.root,packet or self.packet,True,clock=lambda:self.now,get=self.get,actor=lambda:17)
    def test_actual_shape_and_non_authoritative_cli(self):
        (self.root/"reports/busy.json").write_bytes(canonical(self.packet))
        buffer=BytesIO()
        with patch("lts_research.api_delivery_gate.Capture") as capture, \
             patch("lts_research.github_evidence.authorize_read"), \
             patch("lts_research.public_evidence.desk_get",side_effect=self.get), \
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
                    {"error":"rate_limited"}]
        for body in bad_bodies:
            b=canonical(body)
            with self.subTest(body=body),self.assertRaises(ConfigError):
                self.verify(self.packet | {"response":response | {"body":b.decode(),"bodySha256":digest(b)}})
        for change in (dict(status=404),dict(status=429),dict(status=502),dict(location="redirect"),dict(cfMitigated="challenge"),
                       dict(retryAfter="30"),dict(observedAt=self.now-301),dict(finalUrl="https://evil.example/"),
                       dict(bodySha256="f"*64),dict(requestedUrl=response["requestedUrl"]+"&force=1",
                                                  finalUrl=response["finalUrl"]+"&force=1")):
            with self.subTest(change=change),self.assertRaises(ConfigError):
                self.verify(self.packet | {"response":response | change})
    def test_fail_closed_current_scope_and_private_lean(self):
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
        spec=dict(origin="original",owner="TheBeems",branch="work/sample",head="b"*40,path=PATH,file=PATH,sha256=digest(RAW))
        evidence=dict(revision=BASE,observedAt=self.now,target=TARGET,review=self.packet["review"],
                      screen=dict(main=BASE,inventories={TARGET:dict(path=PATH,pulls=[])},desk={}),
                      deskClear=True,workflowSafe=True,protocolCurrent=True,authorized=True,stop=False,deskBusy=self.packet)
        get=lambda *_:self.fail("No legacy route")
        with patch("lts_research.onboarding.policy",return_value={"publicSubmission":True}):
            for e,kw in ((evidence,{"api_topology":True}),
                         (evidence,{"desk_busy":True}),
                         (evidence | {"leaseUntil":self.now+300},{"api_topology":True,"desk_busy":True}),
                         (evidence | {"stop":True},{"api_topology":True,"desk_busy":True})):
                with self.assertRaises(ConfigError):handoff(self.root,spec,e,get,clock=lambda:self.now,**kw)
            busy=self.verify()
            topology=dict(holderId=17,scope=dict(checkedMain=BASE),expiresAt=self.now+300,topologyVerified=True)
            with patch("lts_research.managed.choose",return_value=({"target":TARGET},{})), \
                 patch("lts_research.desk_busy.verify",return_value=busy), \
                 patch("lts_research.api_delivery_gate.live_gate",return_value=topology) as api_gate, \
                 patch("lts_research.api_delivery_gate.refresh_collisions") as duplicates, \
                 patch("lts_research.delivery_cli.inspect",return_value=("repeat-preflight",None)), \
                 patch("lts_research.public_evidence.desk_get",side_effect=self.get):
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
