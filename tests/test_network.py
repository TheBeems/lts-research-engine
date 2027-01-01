"""Actual local admission/transport fixtures; never call public providers."""
from tools import migrate
from contextlib import closing, redirect_stdout
from io import StringIO
import json
import multiprocessing
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import sleep, monotonic
import unittest
from unittest.mock import patch, Mock
from urllib.error import HTTPError

from lts_research import cli, project
from lts_research.lts import network, individual, public_evidence
from lts_research.lts.github_backoff import gh, RateLimited
from lts_research.config import ConfigError


class Clock:
    def __init__(self):self.now=1_000_000
    def __call__(self):return self.now
    def pause(self,seconds):self.now+=seconds


def ok(clock):
    sample=network.Sample(clock)
    sample.response(200)
    sample.complete=True
    return sample


def child_hold(path, ready, release, result):
    # Independent process and SQLite connection. No network or credentials.
    c=network.Coordinator(Path(path))
    token=c.acquire("desk",2,2)
    ready.set()
    if release.wait(5):
        c.finish("desk",token,ok(c.clock))
        result.put("released")


class Admission(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.path=self.root/"coordinator"/"requests.sqlite"
        self.clock=Clock()
        self.c=network.Coordinator(self.path,clock=self.clock,elapsed=self.clock,pause=self.clock.pause)

    def scope(self, mode="coordinate", project_id="a"*32, purpose="delivery"):
        token=network.ACTIVE.set(network.Scope(project_id,mode,purpose,self.c,"b"*24))
        self.addCleanup(network.ACTIVE.reset,token)
        return network.ACTIVE.get()

    def test_per_provider_cooldown_retry_after_and_one_recovery(self):
        s=self.scope()
        with network.attempt("desk","claim",15) as m:
            m.response(503,{"Retry-After":"600","Authorization":"NEVER_STORE"})
        first=self.clock.now
        with self.assertRaises(network.Deferred) as refused:
            with network.attempt("desk","claim",15):self.fail("not admitted")
        self.assertEqual(refused.exception.until,first+600)
        # GitHub is independent and remains admissible during desk outage.
        with network.attempt("github","read") as m:m.response(200)
        self.clock.pause(600)
        ticket=self.c.acquire("desk",1,15,operation="claim")
        with self.assertRaises(network.Deferred):
            self.c.acquire("desk",1,15,operation="claim")  # one half-open attempt only
        failed=network.Sample(self.clock);failed.response(503)
        self.c.finish("desk",ticket,failed)
        with self.assertRaises(network.Deferred) as again:self.c.acquire("desk",1,15,operation="claim")
        self.assertGreaterEqual(again.exception.until,self.clock.now+network.REPEAT)
        self.clock.now=again.exception.until
        # Authorized pre-claim reads and cleanup do not recover a claim outage.
        read=self.c.acquire("desk",2,15,operation="read");self.c.finish("desk",read,ok(self.clock))
        self.assertEqual(next(r for r in self.c.summary(s.project)["providers"] if r["name"]=="desk")["incidentOp"],"claim")
        cleanup=self.c.acquire("desk",0,15,operation="release");self.c.finish("desk",cleanup,ok(self.clock))
        self.assertEqual(next(r for r in self.c.summary(s.project)["providers"] if r["name"]=="desk")["incidentOp"],"claim")
        # Actual named transport responses, not mock HTTP status alone.
        connection=Mock()
        def result(lease,degraded=False,stop=False):
            connection.getresponse.return_value=Mock(status=200,getheaders=lambda:[],read=lambda _:json.dumps(
                dict(lease=lease,degraded=degraded,stop=stop,problem={"id":"fixture"})).encode())
        def desk_state():
            return next(r for r in self.c.summary(s.project)["providers"] if r["name"]=="desk")
        with patch.object(individual,"HTTPSConnection",return_value=connection):
            for lease,degraded,stop in (("offline-012345",False,False),("regular-012345",True,False),("regular-012345",False,True)):
                result(lease,degraded,stop)
                individual.request(public_evidence.DESK,"next",query={"problem":"fixture"})
                self.assertEqual(desk_state()["incidentOp"],"claim")
                self.assertGreater(desk_state()["cooldown"],self.clock.now)
                self.clock.now=desk_state()["cooldown"]
            result("regular-012345")
            individual.request(public_evidence.DESK,"next",query={"problem":"fixture"})
        self.assertIsNone(desk_state()["incidentOp"])
        following=self.c.acquire("desk",1,15);self.c.finish("desk",following,ok(self.clock))
        self.assertGreaterEqual(self.clock.now,again.exception.until+network.SPACING)
        report=self.c.summary(s.project)
        self.assertEqual({r['outcome'] for r in report['totals']},{'http-503','deferred','http-200'})
        self.assertNotIn(b'offline-012345',self.path.read_bytes())
        self.assertNotIn(b'NEVER_STORE',self.path.read_bytes())
        self.assertNotIn(b'b'*24,self.path.read_bytes())

    def test_github_existing_rate_limit_floor_across_projects(self):
        self.scope()
        with network.attempt("github","read") as m:
            m.response(429,{"Retry-After":"10"})
        with self.assertRaises(network.Deferred) as first:
            self.c.acquire("github",1,15)
        self.assertEqual(first.exception.until,self.clock.now+900)
        self.clock.now=first.exception.until
        token=self.c.acquire("github",1,15)
        failed=network.Sample(self.clock);failed.rate=True
        self.c.finish("github",token,failed)
        with self.assertRaises(network.Deferred) as second:self.c.acquire("github",1,15)
        self.assertEqual(second.exception.until,self.clock.now+1800)

    def test_stale_owner_unknown_is_fenced(self):
        token=self.c.acquire("desk",2,1)
        # Even after deadline, live ownership cannot be stolen.
        self.clock.pause(60)
        with self.assertRaises(network.Deferred):self.c.acquire("desk",2,1)
        # Simulate real dead process determination, not a second transport.
        dead=network.Coordinator(self.path,clock=self.clock,elapsed=self.clock,pause=self.clock.pause,running=lambda _:False)
        with self.assertRaises(network.Deferred) as hold:dead.acquire("desk",1,1)
        self.assertGreaterEqual(hold.exception.until,self.clock.now+network.FIRST)
        self.clock.now=hold.exception.until
        current=dead.acquire("desk",1,1)
        dead.finish("desk",token,ok(self.clock))  # stale release cannot clear new admission
        with self.assertRaises(network.Deferred):dead.acquire("desk",1,1)
        dead.finish("desk",current,ok(self.clock))

    def test_actual_atomic_cross_process_and_unrelated_provider(self):
        ctx=multiprocessing.get_context("spawn")
        ready,release=ctx.Event(),ctx.Event();result=ctx.Queue()
        process=ctx.Process(target=child_hold,args=(str(self.path),ready,release,result))
        process.start()
        try:
            self.assertTrue(ready.wait(8))
            real=network.Coordinator(self.path)
            gh_token=real.acquire("github",1,2);real.finish("github",gh_token,ok(real.clock))
            acquired=Event()
            def same():
                token=real.acquire("desk",0,2)
                acquired.set();real.finish("desk",token,ok(real.clock))
            thread=Thread(target=same);thread.start()
            self.assertFalse(acquired.wait(.15))
            release.set()
            self.assertEqual(result.get(timeout=5),"released")
            self.assertTrue(acquired.wait(7))
            thread.join(3)
        finally:
            release.set();process.join(8)
            if process.is_alive():process.terminate();process.join()
            result.close();result.join_thread()
        self.assertEqual(process.exitcode,0)

    def test_priority_desk_cleanup_then_delivery_then_background(self):
        real=network.Coordinator(self.path)
        order=[];workers=[]
        with patch.object(network,"SPACING",.01):
            owner=real.acquire("desk",2,1)
            def runner(priority):
                token=real.acquire("desk",priority,1)
                order.append(priority);real.finish("desk",token,ok(real.clock))
            for priority in (2,1,0):
                thread=Thread(target=runner,args=(priority,));thread.start();workers.append(thread)
            # Synchronize queue arrival, not a race-prone sleep.
            end=monotonic()+3
            while monotonic()<end:
                with closing(sqlite3.connect(self.path)) as db:
                    if db.execute("SELECT count(*) FROM waiting").fetchone()[0]==3:break
                sleep(.01)
            else:self.fail("waiters did not arrive")
            real.finish("desk",owner,ok(real.clock))
            for thread in workers:thread.join(4)
        self.assertEqual(order,[0,1,2])

    def test_actual_gh_headers_body_and_retry_no_private_args(self):
        s=self.scope("observe")
        raw=b'HTTP/2.0 200 OK\r\nContent-Type: application/json\r\nX-RateLimit-Remaining: 42\r\nAuthorization: secret-token\r\n\r\n{"private":"never persist"}'
        invoked=Mock(return_value=subprocess.CompletedProcess([],0,raw,b""))
        result=gh(("--method","GET","repos/private-owner/hidden"),invoke=invoked)
        self.assertEqual(result,b'{"private":"never persist"}')
        self.assertEqual(invoked.call_count,1)
        with network.retrying(True):
            command=["gh","api","some-private-path"]
            returned=network.github_cli(command,invoke=invoked,operation="write",capture_output=True,timeout=15)
        self.assertEqual(returned.stdout,result)
        self.assertIn("--include",invoked.call_args.args[0])
        network.cache_hit("github")
        rows=self.c.summary(s.project)["scopes"]
        self.assertEqual(sum(r['count'] for r in rows),3)
        self.assertEqual(sum(r['retries'] for r in rows),1)
        self.assertEqual({r['remaining'] for r in rows if r['operation']!='cache'},{42})
        self.assertEqual({r['operation'] for r in rows},{'read','write','cache'})
        for secret in (b'secret-token',b'private-owner',b'some-private-path',b'never persist'):
            self.assertNotIn(secret,self.path.read_bytes())

    def test_desk_errors_stop_and_cooldown_protect_lease(self):
        """LTS risk: a desk refusal causes a duplicate request or exposes the lease."""
        lease = "12345678-private-lease"
        query = {"lease": lease}
        for code in (302, 409, 410, 429, 503):
            with self.subTest(direct=code), patch.object(individual, "HTTPSConnection") as factory:
                conn = factory.return_value
                conn.getresponse.return_value.status = code
                with self.assertRaises(ConfigError) as error:
                    individual.request(public_evidence.DESK, "beat", query=query)
                self.assertNotIn(lease, str(error.exception))
                self.assertEqual(conn.request.call_count, 1)
                self.assertEqual(conn.request.call_args.args[0], "POST")
                conn.close.assert_called_once()

        self.scope()
        with self.subTest(coordinated=True), patch.object(individual, "HTTPSConnection") as factory:
            conn = factory.return_value
            conn.getresponse.return_value = Mock(status=410, getheaders=lambda: [])
            with self.assertRaises(individual.DeskStop):
                individual.request(public_evidence.DESK, "beat", query=query)
            conn.getresponse.return_value = Mock(status=503, getheaders=lambda: [("Retry-After","700")])
            with self.assertRaises(ConfigError):
                individual.request(public_evidence.DESK, "next", query={})
            with self.assertRaises(network.Deferred):
                individual.request(public_evidence.DESK, "release", query=query)
            self.assertEqual(conn.request.call_count, 2)
            self.assertNotIn(lease.encode(), self.path.read_bytes())

    def test_operation_purpose_changes_priority_without_new_scope_or_authority(self):
        original=self.scope(purpose="research")
        with patch.object(self.c,"acquire",wraps=self.c.acquire) as acquire:
            with network.as_purpose("delivery") as delivery:
                self.assertIs(delivery.authorize,original.authorize)
                self.assertIs(delivery.coordinator,original.coordinator)
                self.assertEqual((delivery.project,delivery.id,delivery.mode,delivery.kind),
                                 (original.project,original.id,original.mode,original.kind))
                with network.attempt("github","read") as sample:sample.response(200)
                self.assertEqual(acquire.call_args.args[1],1)
                with self.assertRaisesRegex(ConfigError,"STOP fixture"):
                    with network.as_purpose("background"):
                        with network.attempt("github","read") as sample:sample.response(200)
                        self.assertEqual(acquire.call_args.args[1],2)
                        raise ConfigError("STOP fixture")
                self.assertIs(network.ACTIVE.get(),delivery)
            self.assertIs(network.ACTIVE.get(),original)
        rows=self.c.summary(original.project)["scopes"]
        self.assertEqual({(r["scope"],r["purpose"]) for r in rows},
                         {(original.id,"delivery"),(original.id,"background")})
        token=network.ACTIVE.set(None)
        try:
            with network.as_purpose("delivery") as disabled:self.assertIsNone(disabled)
        finally:network.ACTIVE.reset(token)

    def test_guard_recheck_does_not_record_dispatched_attempt(self):
        self.scope()
        def expired():raise ConfigError("Original authority expired")
        with network.guarded(expired):
            with self.assertRaisesRegex(ConfigError,"Original authority expired"):
                with network.attempt("github","write"):self.fail("write sent")
        self.assertEqual(self.c.summary("a"*32)["totals"],[])
        token=self.c.acquire("github",1,1)
        fail=network.Sample(self.clock);fail.response(429);self.c.finish("github",token,fail)
        before=self.c.summary("a"*32)["providers"][0];self.clock.now=before["cooldown"]
        with network.guarded(expired):
            with self.assertRaisesRegex(ConfigError,"Original authority expired"):
                with network.attempt("github","read"):self.fail("read sent")
        after=self.c.summary("a"*32)["providers"][0]
        self.assertEqual((after["cooldown"],after["strikes"]),(before["cooldown"],before["strikes"]))
        self.assertFalse(after["busy"])
        token=self.c.acquire("github",1,1);self.c.finish("github",token,ok(self.clock))

    def test_native_staged_upgrade_preserves_opt_in_without_new_authority(self):
        from lts_research import onboarding
        source=self.root/"old";dest=self.root/"new"
        onboarding.install(source,{})
        with redirect_stdout(StringIO()):
            self.assertEqual(cli.main(["--project",str(source),"network","configure","coordinate"]),0)
        before=(source/".lts/config.toml").read_bytes()
        result=migrate.upgrade(source,dest,{},True)
        self.assertTrue(result["applied"])
        self.assertEqual((dest/".lts/config.toml").read_bytes(),before)
        self.assertEqual((source/".lts/config.toml").read_bytes(),before)
        self.assertEqual(result["preview"]["before"]["permissions"],result["preview"]["after"]["permissions"])
        self.assertFalse(self.path.exists())

    def test_cli_opt_in_real_public_transport_and_disabled_no_db(self):
        p=self.root/"research"
        project.initialize(p,pilot=True)
        def main(*args):
            buf=StringIO()
            with redirect_stdout(buf):code=cli.main(["--project",str(p),*args])
            self.assertEqual(code,0)
            return json.loads(buf.getvalue())
        # A valid project without opt-in has no coordination DB or added calls.
        with patch.object(network,"default_path",return_value=self.path):
            self.assertEqual(main("network","status")["mode"],"off")
            self.assertFalse(self.path.exists())
            main("network","configure","observe")
            self.assertFalse(self.path.exists())
            class Response:
                status=200;headers={"X-RateLimit-Remaining":"9"}
                def __enter__(self):return self
                def __exit__(self,*_):pass
                def read(self,_):return b'<a class="domain" href="/">Math</a>'
            with patch("lts_research.skills.subjects.build_opener") as opener:
                opener.return_value.open.return_value=Response()
                main("--network-round","c"*24,"subjects","registry","--refresh")
                self.assertEqual(opener.return_value.open.call_count,2)
            state=main("network","status","--round","c"*24)
            self.assertEqual(sum(r['count'] for r in state['scopes']),2)
            self.assertTrue(all(r['scopeKind']=='round' for r in state['scopes']))
            self.assertEqual(state['totals'][0]['provider'],'desk')
            main("network","configure","off")
            self.assertEqual(main("network","status")["mode"],"off")
            before=self.path.read_bytes()
            with patch("lts_research.skills.subjects.build_opener") as opener:
                opener.return_value.open.return_value=Response()
                main("subjects","registry","--refresh")
            self.assertEqual(self.path.read_bytes(),before)
            main("network","configure","coordinate")
            from lts_research.store import Store
            from contextlib import redirect_stderr
            with Store(project.settings(p)) as db:
                template=db.get("profile",db.bind({})["profileId"])["settings"]
                offline=db.save("profile",template|{"name":"Offline fixture","network":False})
                db.bind({"profileId":offline["id"]},action="select")
            with patch("lts_research.skills.subjects.build_opener") as opener, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                self.assertEqual(cli.main(["--project",str(p),"subjects","registry","--refresh"]),1)
                opener.assert_not_called()
            self.assertEqual(self.path.read_bytes(),before)


if __name__=="__main__":unittest.main()
