"""Synthetic ordinary Git data; authenticate exact object bytes, not a signature."""
from copy import deepcopy
from datetime import datetime,timezone,timedelta
import subprocess,unittest
from lts_research.lts.source_reconstruction import (Refusal,authenticated_commit,reconstruct_next,
    git_hash,VerifiedTree,tree_root,UNSIGNED_MESSAGE_BYTES)

ROOT='1'*40
PARENTS=['2'*40,'3'*40]
AUTHOR='Vérified Fixture'
EMAIL='fixture@example.invalid'
EPOCH=1798167012


def fixture(*,aoff='+0000',coff='+0000',message='Merge two synthetic public commits',
            body=None,dates=None,root=ROOT,parents=PARENTS,extra=''):
    """Use Git itself as independent hash oracle; no repository writes."""
    actual=message if body is None else body
    raw=(f'tree {root}\n'+''.join(f'parent {p}\n' for p in parents)
        +f'author {AUTHOR} <{EMAIL}> {EPOCH} {aoff}\ncommitter {AUTHOR} <{EMAIL}> {EPOCH+1} {coff}\n'+extra+'\n'+actual).encode('utf-8')
    rev=subprocess.check_output(['git','hash-object','-t','commit','--stdin'],input=raw).decode().strip()
    if dates is None:
        dates=tuple(datetime.fromtimestamp(t,timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ') for t in (EPOCH,EPOCH+1))
    metadata={'sha':rev,'tree':{'sha':root},'parents':[{'sha':p} for p in parents],
              'author':{'name':AUTHOR,'email':EMAIL,'date':dates[0]},
              'committer':{'name':AUTHOR,'email':EMAIL,'date':dates[1]},'message':message,
              'verification':{'verified':False,'reason':'unsigned','signature':None,'payload':None}}
    return rev,metadata,raw

class Unsigned(unittest.TestCase):
    def verify(self,**kwargs):
        rev,meta,raw=fixture(**kwargs); self.assertEqual(authenticated_commit(meta,rev),(meta['tree']['sha'],raw)); return rev,meta,raw
    def test_ordinary_unsigned_merge_variants(self):
        cases = (
            ("UTC merge", {}),
            ("normalized offsets and terminal LF", dict(aoff="+0545", coff="-0330",
                 message="UTF-8 façade", body="UTF-8 façade\n")),
            ("negative zero and existing LF", dict(aoff="-0000", message="message already ends with LF\n")),
        )
        for name, options in cases:
            with self.subTest(case=name):
                self.verify(**options)

    def test_explicit_non_grid_offsets(self):
        dates=(datetime.fromtimestamp(EPOCH,timezone(timedelta(minutes=20))).isoformat(),datetime.fromtimestamp(EPOCH+1,timezone(timedelta(minutes=-13))).isoformat())
        self.verify(aoff='+0020',coff='-0013',dates=dates)
    def test_tampered_metadata_reject(self):
        rev,meta,_=fixture()
        for key,value in [('message','tampered'),('tree',{'sha':'4'*40}),('parents',[{'sha':PARENTS[1]},{'sha':PARENTS[0]}]),('author',{'name':'wrong','email':EMAIL,'date':meta['author']['date']})]:
            with self.subTest(key=key):
                m=deepcopy(meta); m[key]=value; self.assertRaises(Refusal,authenticated_commit,m,rev)
    def test_bad_verification_metadata_reject(self):
        rev,meta,_=fixture()
        for change in ({'reason':'unknown_key'},{'reason':'invalid'},{'signature':'invented'},{'payload':'invented'},{'verified':True}):
            m=deepcopy(meta); m['verification'].update(change); self.assertRaises(Refusal,authenticated_commit,m,rev)
        m=deepcopy(meta); del m['verification']['signature']; self.assertRaises(Refusal,authenticated_commit,m,rev)
    def test_unsupported_or_ambiguous_representation_reject(self):
        for options in ({'extra':'encoding ISO-8859-1\n'},{'aoff':'+0021'}, {'body':'Merge two synthetic public commits\n\n'}):
            rev,meta,_=fixture(**options); self.assertRaises(Refusal,authenticated_commit,meta,rev)
    def test_unsupported_date_and_message_bound(self):
        rev,meta,_=fixture()
        for date in ('2026-12-25T01:00:00.001Z','2026-12-25T01:00:00+14:30','2026-12-25T01:00:00'):
            m=deepcopy(meta); m['author']['date']=date; self.assertRaises(Refusal,authenticated_commit,m,rev)
        m=deepcopy(meta); m['message']='X'*UNSIGNED_MESSAGE_BYTES; self.assertRaises(Refusal,authenticated_commit,m,rev)
    def test_whole_tree_gate_stays_enforced_for_unsigned(self):
        oldtree={b'proof.lean':(b'100644','a'*40)}; newtree={b'proof.lean':(b'100644','b'*40)}
        oldroot=tree_root(oldtree); oldrev,_,oldobj=fixture(root=oldroot); prior=VerifiedTree(oldrev,oldrev,oldroot,oldtree,oldobj)
        root=tree_root(newtree); rev,meta,_=fixture(root=root,parents=[oldrev])
        comp={'url':f'https://api.github.com/repos/lefttosolve2/open-math-agents/compare/{oldrev}...{rev}','status':'ahead','behind_by':0,'ahead_by':1,'total_commits':1,'base_commit':{'sha':oldrev},'merge_base_commit':{'sha':oldrev},'files':[{'filename':'proof.lean','status':'modified','sha':'b'*40}]}
        out=reconstruct_next(prior,rev,comp,meta); self.assertEqual(out.root,root)
        comp['files'][0]['sha']='c'*40; self.assertRaises(Refusal,reconstruct_next,prior,rev,comp,meta)

if __name__=='__main__': unittest.main()
