"""Synthetic local SQLite transitions only; no transport or external authority."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from tools.studies import prospective_journal as j
from lts_research.config import ConfigError, parse
from lts_research.ledger import canonical, digest
from tests.test_prospective_attempt import ID, current, fresh_args, receipt, guide


class Journal(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);(self.root/'workspace').mkdir()
        self.path=self.root/'workspace'/f'prospective-{ID}.sqlite'
        self.cursor=j.initialize(self.root,ID,fresh_args())

    def step(self,cursor,operation,**args):
        return j.advance(self.root,ID,expected_revision=cursor.revision,expected_hash=cursor.event_hash,
                         operation=operation,arguments=args)

    def open(self):
        return self.step(self.cursor,'open_request',current=current(101),now=101)

    def test_restart_replay_returns_no_payload_and_prevents_resend(self):
        first=self.open()
        self.assertEqual(first.cursor.state.phase,'open-pending')
        self.assertEqual(first.payload['id'],ID)
        read=j.load(self.root,ID)
        self.assertEqual(read,first.cursor)
        self.assertFalse(hasattr(read,'payload'))
        with self.assertRaises(ConfigError):self.step(read,'open_request',current=current(102),now=102)
        with self.assertRaises(ConfigError):j.initialize(self.root,ID,fresh_args())
        accepted=self.step(read,'observe_open',observation=receipt(read.state)).cursor
        self.assertEqual(j.load(self.root,ID),accepted)
        self.assertEqual(accepted.revision,3)


    def test_legacy_journal_replays_read_only_and_cannot_initialize(self):
        from tools.studies import prospective_attempt as p
        legacy_args=fresh_args(guides=guide(protocolDigest=p.DESK_ONLY_PROTOCOL_NEXT))
        # Legacy state and event serialization matches the pre-update format.
        old=p._prepare_legacy_replay(**legacy_args)
        self.path.unlink()
        with self.assertRaises(ConfigError):
            j.initialize(self.root,ID,legacy_args)
        self.assertFalse(self.path.exists())
        self.path.touch(mode=0o600)
        raw,event_hash,state_hash=j._event(ID,1,j.ZERO,'prepare',legacy_args,old,None)
        with j._database(self.path,write=True,initialize=True) as db:
            db.execute("INSERT INTO events VALUES(?,?,?,?,?)",(1,ID,j.ZERO,event_hash,raw))
            db.execute("INSERT INTO head VALUES(1,?,?,?,?)",(ID,1,event_hash,state_hash))
        cursor=j.load(self.root,ID)
        self.assertTrue(cursor.legacy)
        self.assertEqual(cursor.state,old)
        with self.assertRaisesRegex(ConfigError,'Legacy prospective journal is read-only'):
            self.step(cursor,'open_request',current=current(101),now=101)

    def test_two_concurrent_cas_only_one_commits(self):
        def attempt(_):
            try:return self.open()
            except ConfigError:return None
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(attempt,range(2)))
        self.assertEqual(sum(x is not None for x in results),1)
        self.assertEqual(j.load(self.root,ID).revision,2)
        with self.assertRaises(ConfigError):self.open()

    def test_tampered_or_missing_record_fails_closed(self):
        self.open()
        with closing(sqlite3.connect(self.path)) as db, db:db.execute("UPDATE events SET body=? WHERE revision=1",(b'{}',))
        with self.assertRaises(ConfigError):j.load(self.root,ID)
        with self.assertRaises(ConfigError):self.open()
        with closing(sqlite3.connect(self.path)) as db, db:db.execute("DELETE FROM events WHERE revision=1")
        with self.assertRaises(ConfigError):j.load(self.root,ID)
        self.path.unlink()
        with self.assertRaises(ConfigError):j.load(self.root,ID)
        self.assertFalse(self.path.exists())

    def test_rehashed_event_that_does_not_derive_state_rejected(self):
        self.open()
        with closing(sqlite3.connect(self.path)) as db, db:
            event=parse(db.execute("SELECT body FROM events WHERE revision=2").fetchone()[0])
            event['stateHash']='a'*64
            raw=canonical(event);new=digest(raw)
            db.execute("UPDATE events SET body=?,event_hash=? WHERE revision=2",(raw,new))
            db.execute("UPDATE head SET event_hash=?,state_hash=?",(new,event['stateHash']))
        with self.assertRaisesRegex(ConfigError,'does not derive'):j.load(self.root,ID)

    def test_unknown_request_replay_no_resend_only_same_receipt_reconciliation(self):
        pending=self.open().cursor
        unknown=self.step(pending,'observe_open',observation=receipt(pending.state,'unknown',reason='response-lost',requestSent=True)).cursor
        read=j.load(self.root,ID);self.assertEqual(read,unknown)
        with self.assertRaises(ConfigError):self.step(read,'open_request',current=current(104),now=104)
        with self.assertRaises(ConfigError):self.step(read,'begin_work',current=current(104),now=104)
        with self.assertRaises(ConfigError):self.step(read,'observe_open',observation=receipt(read.state,id='wrong',now=104))
        accepted=self.step(read,'observe_open',observation=receipt(read.state,now=104))
        self.assertEqual(accepted.cursor.state.phase,'opened');self.assertIsNone(accepted.payload)
        self.assertEqual(j.load(self.root,ID).revision,4)

    def test_mixed_id_and_unknown_operation_cannot_append(self):
        with self.assertRaises(ConfigError):self.step(self.cursor,'prepare',**fresh_args())
        with self.assertRaises(ConfigError):j.advance(self.root,'different-id',expected_revision=self.cursor.revision,
            expected_hash=self.cursor.event_hash,operation='open_request',arguments=dict(current=current(101),now=101))
        self.assertEqual(j.load(self.root,ID),self.cursor)
        with self.assertRaises(ConfigError):j.initialize(self.root,'different-id',fresh_args())
        with closing(sqlite3.connect(self.path)) as db, db:db.execute("UPDATE head SET attempt_id='different'")
        with self.assertRaises(ConfigError):j.load(self.root,ID)

    def test_schema_tamper_rejected_before_transition(self):
        with closing(sqlite3.connect(self.path)) as db, db:db.execute('CREATE TABLE unexpected(a)')
        with self.assertRaises(ConfigError):j.load(self.root,ID)
        with self.assertRaises(ConfigError):self.open()

    def test_full_lifecycle_and_unknown_pr_close_replay(self):
        from tests.test_prospective_attempt import review,stage_record,dispatch_record,idproof,DIS,pr,report
        s=self.open().cursor
        s=self.step(s,'observe_open',observation=receipt(s.state)).cursor
        s=self.step(s,'begin_work',current=current(103),now=103).cursor
        s=self.step(s,'record_review',current=current(104),now=104,review=review()).cursor
        s=self.step(s,'bind_staged_head',current=current(105),now=105,staged=stage_record()).cursor
        s=self.step(s,'bind_pr_dispatch',current=current(106),now=106,dispatch=dispatch_record(),id_evidence=idproof(DIS,106)).cursor
        s=self.step(s,'observe_pr_unknown',observation=dict(dispatchId=DIS,dispatchDigest=s.state.dispatch_digest,
                    attemptId=ID,observedAt=108,verified=True,reason='response-lost')).cursor
        self.assertEqual(j.load(self.root,ID),s)
        with self.assertRaises(ConfigError):self.step(s,'bind_pr_dispatch',current=current(109),now=109,
                    dispatch=dispatch_record(),id_evidence=idproof(DIS,109))
        s=self.step(s,'observe_pr',receipt=pr(observedAt=109)).cursor
        close=self.step(s,'close_request',now=110,reporting=report(110))
        self.assertEqual(close.payload['outcome'],'submitted')
        s=self.step(close.cursor,'observe_close',observation=receipt(close.cursor.state,'unknown',now=111,reason='response-lost',requestSent=True)).cursor
        self.assertEqual(j.load(self.root,ID),s)
        with self.assertRaises(ConfigError):self.step(s,'close_request',now=112,reporting=report(112))
        s=self.step(s,'observe_close',observation=receipt(s.state,now=112)).cursor
        self.assertEqual(j.load(self.root,ID),s)
        self.assertEqual(s.state.phase,'closed')
