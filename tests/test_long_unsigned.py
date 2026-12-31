"""Long unsigned metadata fixtures only, no network, no real source commit."""
import unittest
from unittest.mock import patch
from lts_research.lts.source_reconstruction import authenticated_commit,git_hash,Refusal,UNSIGNED_MESSAGE_BYTES,UNSIGNED_LONG_MESSAGE_BYTES

def fixture(message,*,author_offset="+0000",committer_offset="+0000",date_a="1970-01-01T00:00:02Z",date_c="1970-01-01T00:00:02Z",terminal=True):
    root="a"*40
    author={"name":"Fixture","email":"fixture@local","date":date_a}
    committer={"name":"Fixture","email":"fixture@local","date":date_c}
    body=message.encode()+(b"\n" if terminal else b"")
    obj=(f"tree {root}\nparent {'b'*40}\nauthor Fixture <fixture@local> 2 {author_offset}\ncommitter Fixture <fixture@local> 2 {committer_offset}\n\n").encode()+body
    rev=git_hash(b"commit",obj)
    return {"sha":rev,"tree":{"sha":root},"parents":[{"sha":"b"*40}],"message":message,"author":author,"committer":committer,"verification":{"verified":False,"reason":"unsigned","signature":None,"payload":None}},obj

class TestLongUnsigned(unittest.TestCase):
    def test_long_exact_utc_and_terminal_variants(self):
        for terminal in (True,False):
            c,obj=fixture("x"*UNSIGNED_MESSAGE_BYTES,terminal=terminal)
            self.assertEqual(authenticated_commit(c,c["sha"])[1],obj)
    def test_long_explicit_offsets(self):
        c,obj=fixture("x"*50000,author_offset="+0530",committer_offset="-0430",date_a="1970-01-01T05:30:02+05:30",date_c="1969-12-31T19:30:02-04:30")
        self.assertEqual(authenticated_commit(c,c["sha"])[1],obj)
    def test_normalized_non_utc_long_fail_closed_short_unchanged(self):
        c,obj=fixture("x"*50000,author_offset="+0530")
        with self.assertRaisesRegex(Refusal,"hash mismatch"):authenticated_commit(c,c["sha"])
        c,obj=fixture("short",author_offset="+0530")
        self.assertEqual(authenticated_commit(c,c["sha"])[1],obj)
    def test_size_limit_and_mutated_message(self):
        c,obj=fixture("x"*(UNSIGNED_LONG_MESSAGE_BYTES-1))
        self.assertEqual(authenticated_commit(c,c["sha"])[1],obj)
        c["message"]+="x"
        with self.assertRaisesRegex(Refusal,"byte budget"):authenticated_commit(c,c["sha"])
        c,obj=fixture("x"*50000);c["message"]="y"+c["message"][1:]
        with self.assertRaisesRegex(Refusal,"hash mismatch"):authenticated_commit(c,c["sha"])

    def test_distinct_exact_hash_candidates_refused(self):
        # Simulate ambiguous digest evidence without attempting a real SHA
        # collision. Even two exact candidate matches must refuse.
        commit,_=fixture("x"*UNSIGNED_MESSAGE_BYTES)
        with patch("lts_research.lts.source_reconstruction.git_hash",return_value=commit["sha"]) as mocked:
            with self.assertRaisesRegex(Refusal,"ambiguity"):
                authenticated_commit(commit,commit["sha"])
            self.assertGreater(mocked.call_count,1)
            self.assertLessEqual(mocked.call_count,18)
