"""Synthetic journal tests: no transport, credentials or live operations."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from tools.studies import prospective_preclaim as j, prospective_attempt as machine, prospective_journal as attempt_journal
from lts_research.config import ConfigError
from lts_research.ledger import canonical,digest
from tests.test_prospective_attempt import ID, preclaim, wiki_claim, desk_lease, fresh_args, idproof

CLAIM="12345678-1234-4abc-8abc-123456789abc"


class PreclaimJournal(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.root.joinpath("workspace").mkdir()
        self.cursor=j.initialize(self.root,ID,preclaim=preclaim(),id_evidence=idproof(ID,90),now=90)
        self.path=self.root/"workspace/prospective-preclaim-v1.sqlite"

    def step(self,cursor,operation,**args):
        return j.advance(self.root,ID,expected_revision=cursor.revision,expected_hash=cursor.event_hash,
                         operation=operation,arguments=args)

    def wiki(self):
        return self.step(self.cursor,"wiki_intent",claim_id=CLAIM,now=91,current=preclaim(observedAt=91))

    def wiki_receipt(self,intent,**kw):
        return wiki_claim(requestDigest=intent.state.wiki_intent["requestDigest"],**kw)

    def desk(self,wiki):
        return self.step(wiki,"desk_intent",now=94,current=preclaim(observedAt=94))

    def desk_receipt(self,intent,**kw):
        return desk_lease(requestDigest=intent.state.desk_intent["requestDigest"],**kw)

    def test_durable_one_use_order_and_machine_handoff(self):
        with self.assertRaises(ConfigError): self.desk(self.cursor)
        for current,now in ((preclaim(authorized=False,observedAt=91),91),
                            (preclaim(main="0"*40,observedAt=91),91),
                            (preclaim(observedAt=90),151)):
            with self.assertRaises(ConfigError):
                self.step(self.cursor,"wiki_intent",claim_id=CLAIM,now=now,current=current)
        wiki=self.wiki()
        self.assertEqual(wiki.payload["currentDigest"],digest(canonical(preclaim(observedAt=91))))
        self.assertEqual(wiki.cursor.state.wiki_intent["requestDigest"],digest(canonical(wiki.payload)))
        read=j.load(self.root,ID)
        self.assertEqual(read,wiki.cursor); self.assertFalse(hasattr(read,"payload"))
        with self.assertRaises(ConfigError): self.step(read,"wiki_intent",claim_id=CLAIM,now=92,current=preclaim(observedAt=92))
        with self.assertRaises(ConfigError): self.desk(read)
        with self.assertRaises(ConfigError): self.step(read,"wiki_receipt",observation=self.wiki_receipt(read,ready=True),now=93)
        w=self.step(read,"wiki_receipt",observation=self.wiki_receipt(read),now=93).cursor
        for current,now in ((preclaim(stop=True,observedAt=94),94),
                            (preclaim(candidateBlob="0"*40,observedAt=94),94),
                            (preclaim(observedAt=93),154)):
            with self.assertRaises(ConfigError): self.step(w,"desk_intent",now=now,current=current)
        desk=self.desk(w)
        self.assertEqual(desk.payload["currentDigest"],digest(canonical(preclaim(observedAt=94))))
        self.assertEqual(desk.payload["method"],"GET")
        self.assertEqual(desk.payload["query"]["exact"],1)
        self.assertEqual(desk.payload["query"]["event"],0)
        self.assertEqual(desk.cursor.state.desk_intent["requestDigest"],digest(canonical(desk.payload)))
        with self.assertRaises(ConfigError): self.step(desk.cursor,"desk_receipt",observation=self.desk_receipt(desk.cursor,degraded=True),now=99)
        both=self.step(desk.cursor,"desk_receipt",observation=self.desk_receipt(desk.cursor),now=99)
        self.assertIsNone(both.payload)
        inputs=j.accepted(self.root,ID,now=100)
        # Actual existing offline prospective evidence model validates the
        # journal's exact normalized accepted receipt shapes.
        self.assertEqual(machine.prepare(**(fresh_args()|inputs)).phase,"prepared")
        with self.assertRaises(ConfigError): j.accepted(self.root,ID,now=200)
        with self.assertRaises(ConfigError): self.desk(both.cursor)

    def test_unknown_denial_and_reconciliation_never_reemit_or_advance(self):
        pending=self.wiki().cursor
        obs=dict(kind="unknown",attemptId=ID,target=preclaim()["target"],operation="frontier.claim",
                 requestDigest=pending.state.wiki_intent["requestDigest"],observedAt=92,verified=True,
                 reason="response-lost",requestSent=True)
        with self.assertRaises(ConfigError):
            self.step(pending,"wiki_receipt",observation=obs|dict(kind="unavailable",reason="dns-unavailable"),now=92)
        unknown=self.step(pending,"wiki_receipt",observation=obs,now=92).cursor
        other="codex-1234567812344abc8abc123456789abd"
        with self.assertRaises(ConfigError):
            j.initialize(self.root,other,preclaim=preclaim(attemptId=other),id_evidence=idproof(other,90),now=90)
        with self.assertRaises(ConfigError): self.desk(unknown)
        with self.assertRaises(ConfigError): self.step(unknown,"wiki_receipt",observation=self.wiki_receipt(unknown),now=93)
        found=self.step(unknown,"wiki_receipt",observation=self.wiki_receipt(unknown),now=93,reconciled=True)
        self.assertEqual(found.cursor.state.phase,"wiki-reconciled-hold"); self.assertIsNone(found.payload)
        with self.assertRaises(ConfigError): self.desk(found.cursor)
        with self.assertRaises(ConfigError): j.accepted(self.root,ID,now=94)
        cleanup=dict(attemptId=ID,target=preclaim()["target"],holder=preclaim()["holder"],kind="wiki",
                     leaseDigest=found.cursor.state.wiki_claim["leaseDigest"],outcome="unknown",observedAt=94,
                     receiptDigest="a"*64,verified=True)
        held=self.step(found.cursor,"observe_cleanup",observation=cleanup,now=94)
        self.assertEqual(held.cursor.state.phase,"cleanup-hold")
        self.assertIsNone(held.payload)
        released=self.step(held.cursor,"observe_cleanup",observation=cleanup|dict(outcome="released",observedAt=95),now=95)
        self.assertEqual(released.cursor.state.wiki_cleanup["outcome"],"released")
        with self.assertRaises(ConfigError): self.desk(released.cursor)

    def test_bound_handoff_requires_exact_live_claim_journal_and_enabled_policy(self):
        pending=self.wiki().cursor
        w=self.step(pending,"wiki_receipt",observation=self.wiki_receipt(pending),now=93).cursor
        pending=self.desk(w).cursor
        both=self.step(pending,"desk_receipt",observation=self.desk_receipt(pending),now=99).cursor
        args=fresh_args()
        # The handoff gets the lease receipts exclusively from the journal.
        for key in ("now","preclaim","wiki_claim","desk_lease"):
            del args[key]
        args["current"] |= dict(wikiClaimReceiptDigest=both.state.wiki_claim["receiptDigest"],
                                deskLeaseReceiptDigest=both.state.desk_lease["receiptDigest"])
        def handoff(**kw):
            params=dict(expected_revision=both.revision,expected_hash=both.event_hash,now=100)|kw
            return attempt_journal.initialize_from_preclaim(self.root,ID,args,**params)
        policy=self.root/".lts"/"policy.json"
        policy.parent.mkdir()
        from lts_research import onboarding
        with self.assertRaises(ConfigError):handoff()
        policy.write_bytes(canonical(onboarding.DEFAULT|{"publicSubmission":False}))
        with self.assertRaises(ConfigError):handoff()
        policy.write_bytes(canonical(onboarding.DEFAULT|{"publicSubmission":True}))
        with self.assertRaises(ConfigError):handoff(expected_revision=1)
        args["wiki_claim"]=both.state.wiki_claim
        with self.assertRaises(ConfigError):handoff()
        del args["wiki_claim"]
        cursor=handoff()
        self.assertEqual(cursor.preclaim_binding,(both.revision,both.event_hash))
        self.assertEqual(attempt_journal.load(self.root,ID),cursor)
        def open():
            return attempt_journal.advance(self.root,ID,expected_revision=cursor.revision,
                expected_hash=cursor.event_hash,operation="open_request",
                arguments={"current":args["current"]|{"observedAt":101},"now":101})
        policy.write_bytes(canonical(onboarding.DEFAULT|{"publicSubmission":False}))
        with self.assertRaisesRegex(ConfigError,"Keep this attempt private|keep this attempt private"):open()
        policy.write_bytes(canonical(onboarding.DEFAULT|{"publicSubmission":True}))
        # A concurrent cleanup writer cannot commit between the bound read
        # and prospective CAS commit. Exercise the actual bound advance path.
        from unittest.mock import patch
        original=attempt_journal._public_policy
        def competing_writer(root):
            original(root)
            with closing(sqlite3.connect(self.path,timeout=0)) as other:
                other.execute("BEGIN IMMEDIATE")
                other.execute("UPDATE head SET revision=revision")
                with self.assertRaises(sqlite3.OperationalError):
                    other.commit()
                other.rollback()
        with patch.object(attempt_journal,"_public_policy",side_effect=competing_writer):
            opened=open()
        self.assertEqual(opened.cursor.state.phase,"open-pending")
        self.assertIsNotNone(opened.payload)
        cursor=opened.cursor
        cleanup=dict(attemptId=ID,target=preclaim()["target"],holder=preclaim()["holder"],
                     kind="wiki",leaseDigest=both.state.wiki_claim["leaseDigest"],outcome="released",
                     observedAt=101,receiptDigest="a"*64,verified=True)
        self.step(both,"observe_cleanup",observation=cleanup,now=101)
        with self.assertRaisesRegex(ConfigError,"Bound preclaim journal changed"):open()
        self.assertEqual(attempt_journal.load(self.root,ID),cursor)

    def test_concurrent_cas_and_tamper(self):
        def go(_):
            try: return self.wiki()
            except ConfigError: return None
        with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(go,range(2)))
        self.assertEqual(sum(result is not None for result in results),1)
        read=j.load(self.root,ID)
        self.assertEqual(read.revision,2)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("UPDATE events SET body=? WHERE revision=2",(b"{}",))
        with self.assertRaises(ConfigError): j.load(self.root,ID)
        with self.assertRaises(ConfigError): self.wiki()

    def test_denied_desk_and_secret_field_fail_closed(self):
        pending=self.wiki().cursor
        with self.assertRaises(ConfigError):
            self.step(pending,"wiki_receipt",observation=self.wiki_receipt(pending,lease="do-not-record"),now=93)
        w=self.step(pending,"wiki_receipt",observation=self.wiki_receipt(pending),now=93).cursor
        desk=self.desk(w).cursor
        denied=dict(kind="denied",attemptId=ID,target=preclaim()["target"],operation="desk.next",
                    requestDigest=desk.state.desk_intent["requestDigest"],observedAt=99,verified=True,
                    reason="protocol-denied",requestSent=True)
        hold=self.step(desk,"desk_receipt",observation=denied,now=99)
        self.assertEqual(hold.cursor.state.phase,"desk-denied")
        with self.assertRaises(ConfigError): self.desk(hold.cursor)
        with self.assertRaises(ConfigError):
            self.step(hold.cursor,"desk_receipt",observation=self.desk_receipt(desk),reconciled=True,now=99)
        with self.assertRaises(ConfigError): j.accepted(self.root,ID,now=100)
        self.assertNotIn(b"do-not-record",self.path.read_bytes())

    def test_unknown_desk_can_reconcile_after_wiki_cleanup_but_never_deliver(self):
        pending=self.wiki().cursor
        wiki=self.step(pending,"wiki_receipt",observation=self.wiki_receipt(pending),now=93).cursor
        desk=self.desk(wiki).cursor
        unknown=dict(kind="unknown",attemptId=ID,target=preclaim()["target"],operation="desk.next",
                     requestDigest=desk.state.desk_intent["requestDigest"],observedAt=99,verified=True,
                     reason="response-lost",requestSent=True)
        held=self.step(desk,"desk_receipt",observation=unknown,now=99).cursor
        wiki_cleanup=dict(attemptId=ID,target=preclaim()["target"],holder=preclaim()["holder"],kind="wiki",
                          leaseDigest=held.state.wiki_claim["leaseDigest"],outcome="released",observedAt=100,
                          receiptDigest="a"*64,verified=True)
        cleaned=self.step(held,"observe_cleanup",observation=wiki_cleanup,now=100).cursor
        found=self.step(cleaned,"desk_receipt",observation=self.desk_receipt(desk),now=101,reconciled=True)
        self.assertEqual(found.cursor.state.phase,"desk-reconciled-hold")
        self.assertEqual(found.cursor.state.wiki_cleanup,wiki_cleanup)
        self.assertIsNone(found.payload)
        with self.assertRaises(ConfigError): self.desk(found.cursor)
        with self.assertRaises(ConfigError): j.accepted(self.root,ID,now=101)
