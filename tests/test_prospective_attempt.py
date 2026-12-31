"""Synthetic offline evidence only. No remote receipt or real model assertion."""
import unittest
from tools.studies import prospective_attempt as p
from lts_research.research import automatic
from lts_research.config import ConfigError
from lts_research.ledger import canonical,digest

K='extra/sample/R1/H2'; M='a'*40; PIN='b'*64; C='c'*64; B='d'*40; L='e'*64; H='f'*40; ID='codex-1234567812344abc8abc123456789abc'; DIS='dispatch-1234567812344abc8abc123456789abd'; OWNER='synthetic-owner'; AUTHOR='lead-1'; W='1'*64; WR='2'*64; DR='3'*64; PREFIX='abcd1234'

def idproof(id,now=100):return dict(id=id,generatedAt=now,fresh=True,random=True,verified=True)
def report(now=108,**kw):return dict(attemptId=ID,target=K,holder=OWNER,agent='codex',model='gpt-6.2-sol',observedAt=now,authorized=True,revoked=False,verified=True)|kw

def current(now=100,**kw):
    return dict(attemptId=ID,author=AUTHOR,target=K,main=M,pin=PIN,candidateSha256=C,candidateBlob=B,leaseDigest=L,leaseIssuedAt=99,leaseUntil=200,
                holder=OWNER,agent="codex",model="gpt-6.2-sol",identityVerified=True,metadataAuthorized=True,
                observedAt=now,sourceVerified=True,registrationVerified=True,duplicateClear=True,
                deskClear=True,protocolCurrent=True,stop=False,authorized=True,wikiClaimDigest=W,wikiClaimUntil=900,
                wikiClaimVerified=True,wikiClaimStop=False,wikiClaimHolder=OWNER,wikiClaimTarget=K,
                wikiClaimIssuedAt=92,wikiClaimObservedAt=now,wikiClaimReceiptDigest=WR,deskLeaseReceiptDigest=DR,sourceComparisonDigest='6'*64,
                wikiClaimObservationDigest=digest(f'wiki observation {now}'.encode()),
                deskLeaseObservationDigest=digest(f'desk observation {now}'.encode()))|kw

def forecast(**kw):
    return dict(attemptId=ID,author=AUTHOR,holder=OWNER,agent="codex",model="gpt-6.2-sol",target=K,main=M,pin=PIN,
                candidateSha256=C,candidateBlob=B,leaseDigest=L,wikiClaimDigest=W,forecastBp=2500,forecastMinutes=10,
                recordedAt=100,verified=True,prospective=True)|kw

def guide(**kw):
    return dict(protocolDigest=p.PROSPECTIVE_ORIGINAL_PROTOCOL,wikiDigest=p.DESK_ONLY_WIKI,protocolPrompt=p.PROMPT,
                wikiPrompt=p.WIKI_PROMPT,observedAt=90,verified=True,routeReviewed=True)|kw


def preclaim(**kw):
    return dict(attemptId=ID,target=K,main=M,pin=PIN,path="proofs/sample.R1.H2.lean",
                candidateSha256=C,candidateBlob=B,holder=OWNER,agent="codex",model="gpt-6.2-sol",
                observedAt=90,sourceComparisonDigest="6"*64,sourceVerified=True,registrationVerified=True,
                duplicateClear=True,deskClear=True,translationVerified=True,protocolCurrent=True,authorized=True,
                stop=False,verified=True)|kw


def wiki_claim(**kw):
    return dict(attemptId=ID,target=K,node="sample.R1.H2",holder=OWNER,
                claimId="12345678-1234-4abc-8abc-123456789abc",leaseDigest=W,operation="frontier.claim",
                requestDigest="4"*64,receiptDigest=WR,requestedAt=91,issuedAt=92,observedAt=93,until=900,
                accepted=True,verified=True,ready=False,preclaimDigest=digest(canonical(preclaim())))|kw


def desk_lease(**kw):
    return dict(attemptId=ID,target=K,node="sample.R1.H2",path="proofs/sample.R1.H2.lean",holder=OWNER,
                agent="codex",model="gpt-6.2-sol",operation="desk.next",wikiClaimDigest=W,leaseDigest=L,
                leasePrefix=PREFIX,requestDigest="5"*64,receiptDigest=DR,requestedAt=94,issuedAt=99,
                observedAt=99,until=200,accepted=True,verified=True,exact=True,degraded=False)|kw


def body_digest():
    return digest(("Lease: "+PREFIX+"\nAgent: codex\nModel: gpt-6.2-sol").encode())


def fresh_args(**kw):
    args=dict(attempt_id=ID,key=K,main=M,pin=PIN,candidate_sha256=C,
              candidate_blob=B,lease_digest=L,identity=dict(agent='codex',model='gpt-6.2-sol',holder=OWNER,author=AUTHOR,verified=True,
              metadataAuthorized=True,observedAt=90),expected_agent='codex',expected_model='gpt-6.2-sol',expected_holder=OWNER,id_evidence=idproof(ID,90),
              forecast_bp=2500,forecast_minutes=10,forecast_at=100,forecast_evidence=forecast(),now=100,current=current(),guides=guide(),preclaim=preclaim(),wiki_claim=wiki_claim(),desk_lease=desk_lease())
    return args|kw

def fresh(**kw):
    return p.prepare(**fresh_args(**kw))

def receipt(s,kind='accepted',now=102,**kw):
    a=dict(kind=kind,id=s.id,target=s.node,requestDigest=s.request,observedAt=now,verified=True)
    if kind=='accepted':
        op='close' if s.phase.startswith('close') else 'open'
        a.update(responseDigest='1'*64,agent=s.agent,model=s.model,operation=op)
        if op=='close':a.update(outcome='submitted',finalSha=s.candidate,prUrl=s.pr_url)
    return a|kw

def opened():
    s,payload=p.open_request(fresh(),current=current(101),now=101)
    return p.observe_open(s,receipt(s)),payload

def review(**kw):
    return dict(attemptId=ID,target=K,main=M,pin=PIN,candidateSha256=C,candidateBlob=B,reviewDigest="2"*64,performedAt=104,observedAt=104,reviewer="independent-2",author=AUTHOR,independent=True,approved=True,verified=True)|kw

def reviewed():
    s,_=opened();s=p.begin_work(s,current=current(103),now=103)
    return p.record_review(s,current=current(104),now=104,review=review())

def stage_record(**kw):
    return dict(attemptId=ID,main=M,head=H,path="proofs/sample.R1.H2.lean",blob=B,candidateSha256=C,changedFiles=1,reviewDigest="2"*64,verified=True,observedAt=105,creator=OWNER,headRepository=OWNER+"/open-math-agents",headRef="lts-proof-"+C[:24])|kw

def staged():
    return p.bind_staged_head(reviewed(),current=current(105),now=105,staged=stage_record())

def dispatch_record(**kw):
    return dict(id=DIS,attemptId=ID,creator=OWNER,repository=p.UPSTREAM,base="main",baseSha=M,headRepository=OWNER+"/open-math-agents",headRef="lts-proof-"+C[:24],headSha=H,path="proofs/sample.R1.H2.lean",blob=B,fileSha256=C,reviewDigest="2"*64,observedAt=106,verified=True,prepushClear=True,prTitle="sample.R1.H2",prBodyDigest=body_digest(),
                checkerReceiptDigest="6"*64,checkerVerified=True,prepushReceiptDigest="7"*64,
                archiveReceiptDigest="8"*64,archiveVerified=True,sourceComparisonDigest="6"*64)|kw

def dispatched():
    return p.bind_pr_dispatch(staged(),current=current(106),now=106,dispatch=dispatch_record(),id_evidence=idproof(DIS,106))

def pr(**kw):
    return dict(dispatchId=DIS,dispatchDigest=digest(canonical(dispatch_record())),attemptId=ID,creator=OWNER,headRepository=OWNER+"/open-math-agents",headRef="lts-proof-"+C[:24],createdByDispatch=True,number=7,url=f'https://github.com/{p.UPSTREAM}/pull/7',repository=p.UPSTREAM,base='main',baseSha=M,
                headSha=H,path='proofs/sample.R1.H2.lean',blob=B,fileSha256=C,changedFiles=1,createdAt=106,
                observedAt=107,responseDigest='3'*64,verified=True,prTitle='sample.R1.H2',prBodyDigest=body_digest())|kw

class Prospective(unittest.TestCase):
    def test_truthful_submitted_lifecycle(self):
        s,opening=opened()
        self.assertEqual(set(opening),{'id','target','agent','model','prompt','plan_before','forecast_success','forecast_minutes'})
        self.assertEqual(opening['forecast_success'],.25)
        self.assertEqual(s.request,digest(canonical(opening)))
        self.assertEqual(s.phase,'opened')
        s=p.observe_pr(dispatched(),pr())
        s,closing=p.close_request(s,now=108,reporting=report())
        self.assertEqual(set(closing),{'id','target','agent','outcome','plan_after','final_sha','pr_url'})
        self.assertEqual((closing['final_sha'],closing['pr_url'],closing['outcome']),(C,pr()['url'],'submitted'))
        s=p.observe_close(s,receipt(s,now=109));self.assertEqual(s.phase,'closed')
        with self.assertRaises(ConfigError):p.close_request(s,now=110,reporting=report(110))
    def test_invalid_identity_forecast_or_source(self):
        for kw in (dict(expected_model='guessed'),dict(expected_agent='other'),dict(forecast_bp=True),dict(forecast_bp=10001),
                   dict(forecast_minutes=0),dict(forecast_at=101),dict(guides=guide(protocolDigest='0'*64)),
                   dict(guides=guide(protocolDigest=automatic.DESK_ONLY_PROTOCOL_CATALOGUE_NOTE)),
                   dict(guides=guide(protocolDigest=p.DESK_ONLY_PROTOCOL_NEXT)),dict(key='extra/sample'),
                   dict(current=current(stop=True)),dict(current=current(leaseUntil=100)),dict(current=current(main='0'*40)),
                   dict(identity=dict(agent='codex',model='gpt-6.2-sol',holder=OWNER,author=AUTHOR,verified=True,metadataAuthorized=False,observedAt=100))):
            with self.subTest(kw=kw),self.assertRaises(ConfigError):fresh(**kw)
    def test_unknown_denial_unavailability_no_resend_or_work(self):
        for kind,reason,sent in [('unknown','response-lost',True),('denied','rate-limited',True),('unavailable','dns-unavailable',False)]:
            s,_=p.open_request(fresh(),current=current(101),now=101)
            s=p.observe_open(s,receipt(s,kind,reason=reason,requestSent=sent))
            with self.assertRaises(ConfigError):p.open_request(s,current=current(103),now=103)
            with self.assertRaises(ConfigError):p.begin_work(s,current=current(103),now=103)
            if kind=='unknown':
                s=p.observe_open(s,receipt(s,now=104));self.assertEqual(s.phase,'opened')
            else:
                with self.assertRaises(ConfigError):p.observe_open(s,receipt(s,now=104))
        s,_=p.open_request(fresh(),current=current(101),now=101)
        with self.assertRaises(ConfigError):p.observe_open(s,receipt(s,'unavailable',reason='dns-unavailable',requestSent=True))
    def test_receipt_mismatch_and_order(self):
        s,_=p.open_request(fresh(),current=current(101),now=101)
        for kw in (dict(id='other'),dict(target='other'),dict(requestDigest='0'*64),dict(verified=False),dict(observedAt=100),dict(agent='other'),dict(model='other'),dict(rawPrivateError='secret')):
            with self.subTest(kw=kw),self.assertRaises(ConfigError):p.observe_open(s,receipt(s,**kw))
        s=p.observe_open(s,receipt(s,now=110))
        with self.assertRaises(ConfigError):p.begin_work(s,current=current(109),now=109)
    def test_review_and_pr_exactness_and_no_private_payload(self):
        for kw in (dict(headSha='0'*40),dict(fileSha256='0'*64),dict(path='proofs/other.lean'),dict(number=True),
                   dict(baseSha='0'*40),dict(blob='0'*40),dict(url='https://example.com/pull/7'),dict(changedFiles=2),
                   dict(createdAt=201),dict(verified=False),dict(privateProof='secret')):
            with self.subTest(kw=kw),self.assertRaises(ConfigError):p.observe_pr(dispatched(),pr(**kw))
        with self.assertRaises(ConfigError):p.close_request(staged(),now=108,reporting=report())
        s,_=opened();s=p.begin_work(s,current=current(103),now=103)
        with self.assertRaises(ConfigError):p.record_review(s,current=current(104),now=104,review=review(performedAt=102,observedAt=102))
    def test_close_unknown_can_only_reconcile_same_id(self):
        s,_=p.close_request(p.observe_pr(dispatched(),pr()),now=108,reporting=report())
        s=p.observe_close(s,receipt(s,'unknown',now=109,reason='response-lost',requestSent=True))
        with self.assertRaises(ConfigError):p.close_request(s,now=110,reporting=report(110))
        with self.assertRaises(ConfigError):p.observe_close(s,receipt(s,now=110,id='different'))
        self.assertEqual(p.observe_close(s,receipt(s,now=110)).phase,'closed')

    def test_monotonic_identity_lease_and_snapshots(self):
        s=fresh()
        for t,f in ((99,current(99)),(401,current(401,leaseUntil=500)),(101,current(99)),(101,current(101,holder="other")),(101,current(101,candidateBlob="0"*40)),(101,current(101,leaseUntil=199)),(101,current(101,leaseIssuedAt=98)),(101,current(101,identityVerified=False)),(101,current(101,metadataAuthorized=False))):
            with self.subTest(t=t,f=f),self.assertRaises(ConfigError):p.open_request(s,current=f,now=t)
        with self.assertRaises(ConfigError):fresh(forecast_minutes=1441)
        with self.assertRaises(ConfigError):fresh(id_evidence=idproof(ID)|{"fresh":False})
        with self.assertRaises(ConfigError):fresh(forecast_evidence=forecast(prospective=False))

    def test_review_performed_not_reread_and_staged_time(self):
        s,_=opened();s=p.begin_work(s,current=current(103),now=103)
        for r in (review(performedAt=102),review(reviewer=AUTHOR),review(attemptId="wrong"),review(candidateBlob="0"*40)):
            with self.assertRaises(ConfigError):p.record_review(s,current=current(104),now=104,review=r)
        for r in (stage_record(observedAt=103),stage_record(creator="other"),stage_record(headRef="other")):
            with self.assertRaises(ConfigError):p.bind_staged_head(reviewed(),current=current(105),now=105,staged=r)

    def test_actual_dispatch_binding_and_unknown_pr(self):
        with self.assertRaises(ConfigError):p.observe_pr(staged(),pr())
        for r in (dispatch_record(creator="other"),dispatch_record(prepushClear=False),dispatch_record(observedAt=104)):
            with self.assertRaises(ConfigError):p.bind_pr_dispatch(staged(),current=current(106),now=106,dispatch=r,id_evidence=idproof(DIS,106))
        s=dispatched()
        for r in (pr(dispatchId="other"),pr(creator="other"),pr(headRepository="other/open-math-agents"),pr(createdByDispatch=False),pr(createdAt=105)):
            with self.assertRaises(ConfigError):p.observe_pr(s,r)
        s=p.observe_pr_unknown(s,dict(dispatchId=DIS,dispatchDigest=s.dispatch_digest,attemptId=ID,observedAt=108,verified=True,reason="response-lost"))
        with self.assertRaises(ConfigError):p.bind_pr_dispatch(s,current=current(109),now=109,dispatch=dispatch_record(),id_evidence=idproof(DIS,109))
        with self.assertRaises(ConfigError):p.observe_pr(s,pr())
        self.assertEqual(p.observe_pr(s,pr(observedAt=109)).phase,"submitted")

    def test_reporting_revocation_and_close_receipt_outcome(self):
        s=p.observe_pr(dispatched(),pr())
        for r in (report(revoked=True),report(authorized=False),report(106),report(holder="other")):
            with self.assertRaises(ConfigError):p.close_request(s,now=108,reporting=r)
        s,_=p.close_request(s,now=300,reporting=report(300)) # release/expiry does not negate actual submission
        for r in (receipt(s,now=301,operation="open"),receipt(s,now=301,outcome="proved"),receipt(s,now=301,finalSha="0"*64)):
            with self.assertRaises(ConfigError):p.observe_close(s,r)
        self.assertEqual(p.observe_close(s,receipt(s,now=301)).phase,"closed")

    def test_exact_forecast_attestation_and_snapshot_context(self):
        for kw in (dict(forecast_bp=9000),dict(forecast_minutes=1440),
                   dict(forecast_minutes=1441,forecast_evidence=forecast(forecastMinutes=1441)),
                   dict(forecast_bp=10001,forecast_evidence=forecast(forecastBp=10001)),
                   dict(forecast_evidence=forecast(forecastBp=9000)),
                   dict(forecast_evidence=forecast(forecastMinutes=1440)),
                   dict(forecast_evidence=forecast(forecastBp=True)),
                   dict(forecast_evidence=forecast(forecastMinutes=True)),
                   *(dict(forecast_evidence=forecast(**{k:"wrong"})) for k in
                     ("attemptId","author","holder","agent","model","target","main","pin",
                      "candidateSha256","candidateBlob","leaseDigest","wikiClaimDigest"))):
            with self.subTest(kw=kw),self.assertRaises(ConfigError):fresh(**kw)
        # A different valid forecast is allowed iff the trusted attestation
        # contains exactly that forecast and immutable context.
        s,payload=p.open_request(fresh(forecast_bp=9000,forecast_minutes=1440,
                                       forecast_evidence=forecast(forecastBp=9000,forecastMinutes=1440)),
                                 current=current(101),now=101)
        self.assertEqual((payload["forecast_success"],payload["forecast_minutes"]),(.9,1440))
        with self.assertRaises(ConfigError):fresh(current=current(99))
        for f in (current(101,attemptId="another-attempt"),current(101,author="another-author")):
            with self.assertRaises(ConfigError):p.open_request(fresh(),current=f,now=101)

    def test_no_expired_lease_revival_or_same_snapshot_extension(self):
        with self.assertRaisesRegex(ConfigError,"expired lease"):
            p.open_request(fresh(),current=current(200,leaseUntil=500),now=200)
        with self.assertRaisesRegex(ConfigError,"old snapshot"):
            p.open_request(fresh(),current=current(100,leaseUntil=500),now=101)
        # A timely newer authenticated snapshot may extend the interval.
        s,_=p.open_request(fresh(),current=current(101,leaseUntil=500),now=101)
        s=p.observe_open(s,receipt(s,now=250))
        s=p.begin_work(s,current=current(251,leaseUntil=500),now=251)
        self.assertEqual(s.lease_until,500)
        # A late readback cannot revive an unextended prior lease.
        s,_=p.open_request(fresh(),current=current(101),now=101)
        s=p.observe_open(s,receipt(s,now=250))
        with self.assertRaisesRegex(ConfigError,"expired lease"):
            p.begin_work(s,current=current(251,leaseUntil=500),now=251)

    def test_id_prefix_and_dispatch_observation_chronology(self):
        other=ID.replace("codex-","private-prefix-")
        with self.assertRaisesRegex(ConfigError,"random identifier"):
            fresh(attempt_id=other,id_evidence=idproof(other),
                  forecast_evidence=forecast(attemptId=other),current=current(attemptId=other),preclaim=preclaim(attemptId=other),wiki_claim=wiki_claim(attemptId=other,preclaimDigest=digest(canonical(preclaim(attemptId=other)))),desk_lease=desk_lease(attemptId=other))
        other=DIS.replace("dispatch-","private-prefix-")
        with self.assertRaisesRegex(ConfigError,"random identifier"):
            p.bind_pr_dispatch(staged(),current=current(106),now=106,
                               dispatch=dispatch_record(id=other),id_evidence=idproof(other,106))
        with self.assertRaisesRegex(ConfigError,"pre-push"):
            p.bind_pr_dispatch(staged(),current=current(106),now=106,
                               dispatch=dispatch_record(observedAt=105),id_evidence=idproof(DIS,106))

    def test_review_ttl_measured_from_performance_at_stage_and_dispatch(self):
        # An old but previously valid review may not be extended by reading it
        # late, even when staging itself is within TTL of the recorded receipt.
        s,_=p.open_request(fresh(),current=current(101,leaseUntil=1000),now=101)
        s=p.observe_open(s,receipt(s))
        s=p.begin_work(s,current=current(103,leaseUntil=1000),now=103)
        s=p.record_review(s,current=current(300,leaseUntil=1000),now=300,
                          review=review(performedAt=104,observedAt=300))
        with self.assertRaisesRegex(ConfigError,"fresh performed"):
            p.bind_staged_head(s,current=current(405,leaseUntil=1000),now=405,
                               staged=stage_record(observedAt=405))
        s=p.bind_staged_head(reviewed(),current=current(105,leaseUntil=1000),now=105,staged=stage_record())
        with self.assertRaisesRegex(ConfigError,"fresh performed.*dispatch"):
            p.bind_pr_dispatch(s,current=current(405,leaseUntil=1000),now=405,
                               dispatch=dispatch_record(observedAt=405),id_evidence=idproof(DIS,405))
        # The inclusive exact TTL boundary is supported.
        s=p.bind_pr_dispatch(s,current=current(404,leaseUntil=1000),now=404,
                             dispatch=dispatch_record(observedAt=404),id_evidence=idproof(DIS,404))
        self.assertEqual(s.dispatch_at,404)
        exact=pr(dispatchDigest=s.dispatch_digest,createdAt=404,observedAt=405)
        self.assertEqual(p.observe_pr(s,exact).phase,"submitted")
        with self.assertRaisesRegex(ConfigError,"Actual PR receipt"):
            p.observe_pr(s,exact|dict(createdAt=405,observedAt=406))

    def test_delayed_open_forecast_and_lease_issue_order(self):
        with self.assertRaises(ConfigError):fresh(current=current(101,leaseIssuedAt=101),now=101)
        s,_=p.open_request(fresh(),current=current(101,leaseUntil=1000),now=101)
        s=p.observe_open(s,receipt(s,now=401))
        with self.assertRaises(ConfigError):p.begin_work(s,current=current(402,leaseUntil=1000),now=402)


    def test_named_dual_claim_order_and_exact_receipt(self):
        for evidence in (preclaim(duplicateClear=False),preclaim(translationVerified=False),preclaim(observedAt=94),preclaim(main="0"*40)):
            with self.assertRaises(ConfigError):fresh(preclaim=evidence,wiki_claim=wiki_claim(preclaimDigest=digest(canonical(evidence))))
        for w in (wiki_claim(ready=True),wiki_claim(verified=False),wiki_claim(accepted=False),
                  wiki_claim(node="other"),wiki_claim(holder="other"),wiki_claim(operation="reuse.claim"),
                  wiki_claim(observedAt=95),wiki_claim(until=100),wiki_claim(rawLease="private secret")):
            with self.subTest(w=w),self.assertRaises(ConfigError):fresh(wiki_claim=w)
        for d in (desk_lease(requestedAt=92),desk_lease(exact=False),desk_lease(degraded=True),
                  desk_lease(path="proofs/other.lean"),desk_lease(wikiClaimDigest="0"*64),
                  desk_lease(accepted=False),desk_lease(leasePrefix="too-long-prefix"),
                  desk_lease(rawLease="private secret")):
            with self.subTest(d=d),self.assertRaises(ConfigError):fresh(desk_lease=d)
        for g in (guide(wikiDigest="0"*64),guide(wikiPrompt="other"),guide(routeReviewed=False)):
            with self.subTest(g=g),self.assertRaises(ConfigError):fresh(guides=g)

    def test_wiki_claim_expiry_stop_and_receipt_mismatch_block_work(self):
        for f in (current(101,wikiClaimStop=True),current(101,wikiClaimVerified=False),
                  current(101,wikiClaimDigest="0"*64),current(101,wikiClaimHolder="other"),
                  current(101,wikiClaimReceiptDigest="0"*64),current(101,deskLeaseReceiptDigest="0"*64),
                  current(101,wikiClaimObservedAt=100,wikiClaimUntil=901),
                  current(101,wikiClaimUntil=901,wikiClaimObservationDigest=current()["wikiClaimObservationDigest"]),
                  current(101,leaseUntil=201,deskLeaseObservationDigest=current()["deskLeaseObservationDigest"])):
            with self.subTest(f=f),self.assertRaises(ConfigError):p.open_request(fresh(),current=f,now=101)
        s,_=p.open_request(fresh(),current=current(101,leaseUntil=1000),now=101)
        s=p.observe_open(s,receipt(s,now=900))
        with self.assertRaises(ConfigError):p.begin_work(s,current=current(901,leaseUntil=1000,wikiClaimUntil=1000),now=901)

    def test_manual_title_body_exactness_and_cleanup_unknown(self):
        for d in (dispatch_record(prTitle="other"),dispatch_record(prBodyDigest="0"*64),dispatch_record(checkerVerified=False),dispatch_record(archiveVerified=False),dispatch_record(prepushReceiptDigest="bad")):
            with self.assertRaises(ConfigError):p.bind_pr_dispatch(staged(),current=current(106),now=106,dispatch=d,id_evidence=idproof(DIS,106))
        for r in (pr(prTitle="other"),pr(prBodyDigest="0"*64)):
            with self.assertRaises(ConfigError):p.observe_pr(dispatched(),r)
        s0=p.bind_pr_dispatch(staged(),current=current(106,leaseUntil=1000),now=106,dispatch=dispatch_record(),id_evidence=idproof(DIS,106))
        self.assertEqual(s0.dispatch_expiry,900)
        with self.assertRaises(ConfigError):p.observe_pr(s0,pr(createdAt=900,observedAt=901))
        s=p.observe_pr(dispatched(),pr())
        def clean(kind,lease,**kw):
            return dict(attemptId=ID,target=K,holder=OWNER,kind=kind,leaseDigest=lease,outcome="submitted",
                        prUrl=s.pr_url,observedAt=108,receiptDigest="7"*64,verified=True)|kw
        with self.assertRaises(ConfigError):p.observe_cleanup(s,wiki=clean("wiki",W,outcome="unknown"),desk=clean("desk",L),now=108)
        self.assertFalse(s.wiki_cleanup);self.assertFalse(s.desk_cleanup)
        s2=p.observe_cleanup(s,wiki=clean("wiki",W),desk=clean("desk",L),now=108)
        self.assertEqual((s2.wiki_cleanup,s2.desk_cleanup),("7"*64,"7"*64))
        with self.assertRaises(ConfigError):p.observe_cleanup(s2,wiki=clean("wiki",W),desk=clean("desk",L),now=109)
