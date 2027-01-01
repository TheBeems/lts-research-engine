"""Offline staged integration tests; synthetic fixtures only."""
import copy, pathlib, unittest, sys, json
from unittest.mock import patch, Mock
from lts_research.lts.connector_source import CompareSource
from lts_research.config import ConfigError
from lts_research.lts.github_backoff import RateLimited
from lts_research.lts.git_tree import git_hash
from lts_research.lts.public_github import PublicGitHub
from lts_research.lts.dot_github import client
import test_source_reconstruction as fixtures

class FakeCache:
    def __init__(self,repo,old): self.path=repo; self.old=old
    def ref(self): return self.old
    def comparison_ref(self): return None
    def pinned(self,rev): return rev==self.old
    def sync(self,*a,**k): raise AssertionError('No Git sync allowed')

class Fake:
    def __init__(self,cache,routes): self.source_cache=cache; self.routes=routes; self.calls=[]
    def read(self,path):
        self.calls.append(path)
        data=self.routes[path]
        if isinstance(data,Exception): raise data
        return copy.deepcopy(data)

def compared(old,new,files,pivot=None,ahead=1):
    return dict(url='https://api.github.com/repos/lefttosolve2/open-math-agents/compare/'+old+'...'+new,
                status='ahead',behind_by=0,ahead_by=ahead,total_commits=ahead,base_commit={'sha':old},merge_base_commit={'sha':old},files=files,commits=[{'sha':pivot or new}])

def route(old,new,page=1,size=1): return f'compare/{old}...{new}?per_page={size}&page={page}'


def plan_page(comparison,rows):
    return dict(comparison,commits=[{'sha':c,'parents':[{'sha':p} for p in ps]} for c,ps in rows])


def cap_files():
    return [{'filename':f'proofs/f{i}.lean','status':'added','sha':'a'*40} for i in range(300)]


def signed_with_parents(f,root,parents):
    _,commit=f.signed_fixture(root)
    ver=commit['verification']
    head,_,body=ver['payload'].partition('\n\n')
    lines=head.split('\n')
    lines[1:2]=['parent '+p for p in parents]
    head='\n'.join(lines)
    ver['payload']=head+'\n\n'+body
    # Use exactly the fixture format authenticated_commit reconstructs.
    raw=(head+'\ngpgsig '+ver['signature'].replace('\n','\n ')+'\n\n'+body).encode()
    revision=git_hash(b'commit',raw)
    commit['sha']=revision
    commit['parents']=[{'sha':p} for p in parents]
    return revision,commit

class Integration(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.Test(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.root=pathlib.Path(self.f.tmp.name)/"project"; self.root.mkdir(); (self.root/"workspace").mkdir()
        self.old,self.new=self.f.old,self.f.new
        self.comp=dict(self.f.compare,commits=[{'sha':self.new}]); self.cache=FakeCache(self.f.repo,self.old)
        self.routes={route(self.old,self.new):self.comp,'git/commits/'+self.new:self.f.commit}
    def test_exact_current(self):
        gh=Fake(self.cache,self.routes); source=CompareSource(gh); source.allow_main(self.new)
        self.assertEqual(source.regular(self.new),{'nested/new.lean':self.f.c,'exec':self.f.b}); self.assertEqual(len(gh.calls),2)
        self.assertEqual(self.f.object_names(),self.f.oldobjects)
    def test_unknown_revision_no_read(self):
        gh=Fake(self.cache,self.routes); source=CompareSource(gh); self.assertRaises(ConfigError,source.regular,self.new); self.assertEqual(gh.calls,[])
    def test_rate_limit_stops_without_fallback(self):
        gh=Fake(self.cache,{route(self.old,self.new):RateLimited(999)}); source=CompareSource(gh); source.allow_main(self.new)
        self.assertRaises(RateLimited,source.regular,self.new); self.assertTrue(source.failed); self.assertRaises(ConfigError,source.regular,self.new); self.assertEqual(len(gh.calls),1)
    def test_transport_denial_stops_without_fallback(self):
        gh=Fake(self.cache,{route(self.old,self.new):ConfigError('Connector unavailable')}); source=CompareSource(gh); source.allow_main(self.new)
        self.assertRaises(ConfigError,source.regular,self.new); self.assertTrue(source.failed); self.assertEqual(len(gh.calls),1)
    def test_cap_single_commit_stops(self):
        c=compared(self.old,self.new,cap_files()); gh=Fake(self.cache,{route(self.old,self.new):c}); source=CompareSource(gh); source.allow_main(self.new)
        self.assertRaises(ConfigError,source.regular,self.new); self.assertEqual(len(gh.calls),1)
    def test_capped_chain_and_wiki(self):
        f=self.f; pivot=self.new; firstcomp=self.comp; nextroot=f.tree([('040000','tree',f.tree([('100644','blob',f.c,'new.lean')]),'nested'),('100755','blob',f.a,'exec'),('120000','blob',f.symlink,'link')]); old=f.old; f.old=pivot; new,newcommit=f.signed_fixture(nextroot); f.old=old
        capped=compared(old,new,cap_files(),pivot=pivot,ahead=2)
        routes={route(old,new):capped,route(old,new,size=100):plan_page(capped,[(pivot,[old]),(new,[pivot])]),
                route(old,pivot):firstcomp,'git/commits/'+pivot:f.commit,route(pivot,new):compared(pivot,new,[{'filename':'exec','status':'modified','sha':f.a}]),'git/commits/'+new:newcommit}
        gh=Fake(self.cache,routes); source=CompareSource(gh); source.allow_main(new)
        self.assertEqual(source.regular(new)['exec'],f.a); self.assertEqual(len(gh.calls),6)
        self.assertEqual(source.changed(pivot,new),[{'filename':'exec','status':'modified'}]); self.assertEqual(len(gh.calls),6)
    def test_branching_cap_uses_parent_path_and_reuses_subpath(self):
        f=self.f; old=self.old
        # 301 actually added paths across a branched commit DAG, with the
        # chosen O -> Y2 subsegment itself exactly at the ambiguous cap.
        # Trees are real synthetic Git objects; no new commits are stored.
        batch_a=[('100644','blob',f.c,f'{i:03}.lean') for i in range(150)]
        batch_b=[('100644','blob',f.b,f'{i:03}.lean') for i in range(150)]
        tree_a,tree_b=f.tree(batch_a),f.tree(batch_b)
        nested=f.tree([('100644','blob',f.a,'proof.lean')])
        base_rows=[('040000','tree',nested,'nested'),('100755','blob',f.a,'exec'),
                   ('120000','blob',f.symlink,'link')]
        a_row=('040000','tree',tree_a,'batch-a')
        b_row=('040000','tree',tree_b,'batch-b')
        x_row=('100644','blob',f.b,'branch-x.lean')
        y1root=f.tree(base_rows+[a_row])
        y2root=f.tree(base_rows+[a_row,b_row])
        xroot=f.tree(base_rows+[x_row])
        mergeroot=f.tree(base_rows+[a_row,b_row,x_row])
        y1,y1commit=signed_with_parents(f,y1root,[old])
        x,_=signed_with_parents(f,xroot,[old])
        y2,y2commit=signed_with_parents(f,y2root,[y1])
        merge,mergecommit=signed_with_parents(f,mergeroot,[x,y2])
        files_a=[{'filename':f'batch-a/{name}','status':'added','sha':oid}
                 for _,_,oid,name in batch_a]
        files_b=[{'filename':f'batch-b/{name}','status':'added','sha':oid}
                 for _,_,oid,name in batch_b]
        files_x=[{'filename':'branch-x.lean','status':'added','sha':f.b}]
        all_changes=files_a+files_b+files_x
        self.assertEqual(len(all_changes),301)
        capped=compared(old,merge,all_changes[:300],pivot=y1,ahead=4)
        # Compare returns chronological order Y1,X,Y2,M. X is not an
        # ancestor of Y2; choosing list midpoints recursively is unsafe.
        full=plan_page(capped,[(y1,[old]),(x,[old]),(y2,[y1]),(merge,[x,y2])])
        subcap=compared(old,y2,files_a+files_b,pivot=y1,ahead=2)
        routes={route(old,merge):capped,route(old,merge,size=100):full,
                route(old,y2):subcap,
                route(old,y1):compared(old,y1,files_a),'git/commits/'+y1:y1commit,
                route(y1,y2):compared(y1,y2,files_b),'git/commits/'+y2:y2commit,
                route(y2,merge):compared(y2,merge,files_x,ahead=2,pivot=x),
                'git/commits/'+merge:mergecommit}
        before=f.object_names()
        gh=Fake(self.cache,routes); source=CompareSource(gh); source.allow_main(merge)
        snapshot=source.snapshot(merge)
        self.assertEqual(snapshot.root,mergeroot)
        expected={'nested/proof.lean':f.a,'exec':f.a}
        expected.update({row['filename']:row['sha'] for row in all_changes})
        self.assertEqual(snapshot.regular_blobs(),expected)
        self.assertEqual(gh.calls,[route(old,merge),route(old,merge,size=100),route(old,y2),
            route(old,y1),'git/commits/'+y1,route(y1,y2),'git/commits/'+y2,
            route(y2,merge),'git/commits/'+merge])
        self.assertEqual(f.object_names(),before)
        self.assertFalse(source.failed)

    def test_cap_plan_multi_page_history_boundary_success(self):
        f=self.f; old=self.old; pivot=self.new
        side=[f'{i:040x}' for i in range(1,100)]
        boundary='e'*40
        new,commit=signed_with_parents(f,f.newroot,[pivot,side[-1]])
        cap=compared(old,new,cap_files(),pivot=side[0],ahead=101)
        rows=[(c,[side[i-1] if i else boundary]) for i,c in enumerate(side)]
        rows.append((pivot,[old]))
        # All side commits are ancestors of new but no explicit side parent
        # path reaches old. The selected path is old,pivot,new across pages.
        first=plan_page(cap,rows)
        first['files']=copy.deepcopy(cap['files'])
        first['files'][0]['patch']='ignored metadata-page patch body'
        first['files'].reverse()
        last=plan_page(cap,[(new,[pivot,side[-1]])])
        routes={route(old,new):cap,route(old,new,size=100):first,route(old,new,2,100):last,
                route(old,pivot):self.comp,'git/commits/'+pivot:f.commit,
                route(pivot,new):compared(pivot,new,[],pivot=side[0],ahead=100),
                'git/commits/'+new:commit}
        gh=Fake(self.cache,routes); source=CompareSource(gh); source.allow_main(new)
        self.assertEqual(source.snapshot(new).root,f.newroot)
        self.assertEqual(len(gh.calls),7)
        self.assertEqual(f.object_names(),f.oldobjects)

    def test_cap_plan_malformed_and_incomplete_fail_closed(self):
        old,new=self.old,self.new; mid='f'*40; outside='e'*40
        cap=compared(old,new,cap_files(),pivot=mid,ahead=2)
        valid=plan_page(cap,[(mid,[old]),(new,[mid])])
        cases=[]
        def case(name,edit):
            row=copy.deepcopy(valid); edit(row); cases.append((name,row))
        case('exact commit page length',lambda r:r['commits'].pop())
        case('ordered parent SHA array',lambda r:r['commits'][0].update(parents=[{'sha':'bad'}]))
        case('ordered parent SHA array',lambda r:r['commits'][0].pop('parents'))
        case('unique parent SHAs',lambda r:r['commits'][1].update(parents=[{'sha':mid},{'sha':mid}]))
        case('unique ahead commit SHAs',lambda r:r['commits'][1].update(sha=mid))
        case('acyclic parent graph',lambda r:r['commits'][0].update(parents=[{'sha':new}]))
        case('explicit old-to-new parent path',lambda r:r['commits'][0].update(parents=[{'sha':outside}]))
        case('all commits reachable backward from new',lambda r:r['commits'][1].update(parents=[{'sha':old}]))
        case('new present in ahead set',lambda r:r['commits'][1].update(sha=outside))
        case('old absent from ahead set',lambda r:r['commits'][1].update(sha=old))
        case('consistent first commit',lambda r:r['commits'].reverse())
        case('consistent ahead_by',lambda r:r.update(ahead_by=3,total_commits=3))
        case('base commit',lambda r:r['base_commit'].update(sha=outside))
        case('forward merge base',lambda r:r['merge_base_commit'].update(sha=outside))
        case('behind_by zero',lambda r:r.update(behind_by=1))
        case('total_commits equals',lambda r:r.update(total_commits=1))
        case('forward status',lambda r:r.update(status='diverged'))
        for name,row in cases:
            with self.subTest(reason=name):
                gh=Fake(self.cache,{route(old,new):cap,route(old,new,size=100):row})
                source=CompareSource(gh); source.allow_main(new)
                with self.assertRaisesRegex(ConfigError,name): source.regular(new)
                self.assertTrue(source.failed)
                self.assertRaises(ConfigError,source.regular,new)
                self.assertEqual(gh.calls,[route(old,new),route(old,new,size=100)])
                self.assertEqual(self.f.object_names(),self.f.oldobjects)

    def test_cap_plan_changed_or_omitted_path_metadata_refused(self):
        old,new=self.old,self.new; mid='f'*40
        files=cap_files()
        files[0].update(status='renamed',previous_filename='proofs/old.lean')
        cap=compared(old,new,files,pivot=mid,ahead=2)
        full=plan_page(cap,[(mid,[old]),(new,[mid])])
        cases=[]
        def case(name,edit):
            row=copy.deepcopy(full); edit(row); cases.append((name,row))
        case('comparison paths shape',lambda r:r.pop('files'))
        case('capped path count',lambda r:r['files'].pop())
        case('consistent capped path metadata',lambda r:r['files'][0].update(filename='different.lean'))
        case('consistent capped path metadata',lambda r:r['files'][0].update(status='modified'))
        case('consistent capped path metadata',lambda r:r['files'][0].update(sha='b'*40))
        case('consistent capped path metadata',lambda r:r['files'][0].update(previous_filename='else.lean'))
        case('consistent capped path metadata',lambda r:r['files'][0].pop('previous_filename'))
        case('capped path status/SHA',lambda r:r['files'][0].pop('status'))
        case('capped path status/SHA',lambda r:r['files'][0].pop('sha'))
        case('capped previous filename',lambda r:r['files'][0].update(previous_filename=None))
        for reason,row in cases:
            with self.subTest(reason=reason):
                gh=Fake(self.cache,{route(old,new):cap,route(old,new,size=100):row})
                source=CompareSource(gh); source.allow_main(new)
                with self.assertRaisesRegex(ConfigError,reason): source.regular(new)
                self.assertTrue(source.failed)
                self.assertEqual(gh.calls,[route(old,new),route(old,new,size=100)])
                self.assertEqual(self.f.object_names(),self.f.oldobjects)

    def test_cap_plan_original_missing_path_metadata_refused_before_paging(self):
        old,new=self.old,self.new
        files=cap_files()
        files[0].pop('sha')
        cap=compared(old,new,files,pivot='f'*40,ahead=2)
        gh=Fake(self.cache,{route(old,new):cap})
        source=CompareSource(gh); source.allow_main(new)
        with self.assertRaisesRegex(ConfigError,'capped path status/SHA'): source.regular(new)
        self.assertTrue(source.failed)
        self.assertEqual(gh.calls,[route(old,new)])
        self.assertEqual(self.f.object_names(),self.f.oldobjects)

    def test_cap_plan_path_order_and_patch_bodies_do_not_affect_plan(self):
        from lts_research.lts.connector_source import capped_path_metadata
        rows=cap_files()
        rows[0]['patch']='first body'
        other=copy.deepcopy(rows)
        other[0]['patch']='different body'
        other.reverse()
        self.assertEqual(capped_path_metadata(rows),capped_path_metadata(other))

    def test_cap_plan_cross_page_duplicate_and_truncated_last_page(self):
        old,new=self.old,self.new
        ids=[f'{i:040x}' for i in range(1,101)]
        cap=compared(old,new,cap_files(),pivot=ids[0],ahead=101)
        first=plan_page(cap,[(c,[old]) for c in ids])
        cases=[('unique ahead commit SHAs',plan_page(cap,[(ids[-1],[old])])),
               ('exact commit page length',plan_page(cap,[])),
               ('consistent ahead_by',dict(plan_page(cap,[(new,[ids[-1]])]),ahead_by=102,total_commits=102))]
        for reason,last in cases:
            with self.subTest(reason=reason):
                gh=Fake(self.cache,{route(old,new):cap,route(old,new,size=100):first,
                                    route(old,new,2,100):last})
                source=CompareSource(gh); source.allow_main(new)
                with self.assertRaisesRegex(ConfigError,reason): source.regular(new)
                self.assertTrue(source.failed)
                self.assertEqual(len(gh.calls),3)
                self.assertEqual(self.f.object_names(),self.f.oldobjects)

    def test_cap_plan_adjacent_edge_refused(self):
        old,new=self.old,self.new; side='f'*40; outside='e'*40
        cap=compared(old,new,cap_files(),pivot=side,ahead=2)
        # Side branch starts at a historical boundary other than old;
        # longest explicit path old -> new is one edge.
        full=plan_page(cap,[(side,[outside]),(new,[old,side])])
        gh=Fake(self.cache,{route(old,new):cap,route(old,new,size=100):full})
        source=CompareSource(gh); source.allow_main(new)
        with self.assertRaisesRegex(ConfigError,'Adjacent parent segment'): source.regular(new)
        self.assertTrue(source.failed); self.assertEqual(len(gh.calls),2)
        self.assertEqual(self.f.object_names(),self.f.oldobjects)

    def test_cap_plan_budget_precheck(self):
        old,new=self.old,self.new
        for ahead,limit in [(2,5),(1400,18)]:
            with self.subTest(ahead=ahead,limit=limit):
                cap=compared(old,new,cap_files(),pivot='f'*40,ahead=ahead)
                gh=Fake(self.cache,{route(old,new):cap})
                source=CompareSource(gh,limit=limit); source.allow_main(new)
                with self.assertRaisesRegex(ConfigError,'remaining read budget'): source.regular(new)
                self.assertTrue(source.failed); self.assertEqual(len(gh.calls),1)

    def test_cap_plan_endpoint_parent_order_mismatch_refused(self):
        f=self.f; old=self.old; pivot=self.new
        new,commit=signed_with_parents(f,f.newroot,[pivot,old])
        cap=compared(old,new,cap_files(),pivot=pivot,ahead=2)
        # Plan can describe the same path with parent order tampered;
        # exact endpoint commit comparison must not accept that metadata.
        plan=plan_page(cap,[(pivot,[old]),(new,[old,pivot])])
        gh=Fake(self.cache,{route(old,new):cap,route(old,new,size=100):plan,
            route(old,pivot):self.comp,'git/commits/'+pivot:f.commit,
            route(pivot,new):compared(pivot,new,[]),'git/commits/'+new:commit})
        source=CompareSource(gh); source.allow_main(new)
        with self.assertRaisesRegex(ConfigError,'planned endpoint parent order'): source.regular(new)
        self.assertTrue(source.failed)
        self.assertEqual(len(gh.calls),6)
        self.assertEqual(f.object_names(),f.oldobjects)

    def test_cap_plan_endpoint_hash_mismatch_refused(self):
        f=self.f; old=self.old; pivot=self.new
        new,commit=signed_with_parents(f,f.newroot,[pivot])
        cap=compared(old,new,cap_files(),pivot=pivot,ahead=2)
        plan=plan_page(cap,[(pivot,[old]),(new,[pivot])])
        commit['verification']['signature']=commit['verification']['signature'].replace('TEST','FAKE')
        gh=Fake(self.cache,{route(old,new):cap,route(old,new,size=100):plan,
            route(old,pivot):self.comp,'git/commits/'+pivot:f.commit,
            route(pivot,new):compared(pivot,new,[]),'git/commits/'+new:commit})
        source=CompareSource(gh); source.allow_main(new)
        with self.assertRaisesRegex(ConfigError,'commit object hash mismatch'): source.regular(new)
        self.assertTrue(source.failed)
        self.assertEqual(len(gh.calls),6)
        self.assertEqual(f.object_names(),f.oldobjects)

    def test_read_budget(self):
        gh=Fake(self.cache,self.routes); source=CompareSource(gh,limit=1); source.allow_main(self.new); self.assertRaises(ConfigError,source.regular,self.new); self.assertEqual(len(gh.calls),1)
    def test_source_gate_existing_scope_validation(self):
        # Existing public_github path filtering must still reject arbitrary root changes.
        gh=object.__new__(PublicGitHub); gh.authorize=lambda:None; gh.exact_comparison=lambda *a:[dict(filename='lib/changed.lean',status='modified')]
        self.assertRaises(ConfigError,gh.problem_changes,self.old,self.new)
        gh.exact_comparison=lambda *a:[dict(filename='proofs/example.lean',status='modified')]
        self.assertEqual(gh.problem_changes(self.old,self.new),{'proofs/example.lean'})

    def test_actual_connector_client_exact_tree_and_source(self):
        upstream='https://api.github.com/repos/lefttosolve2/open-math-agents/'
        raw='https://raw.githubusercontent.com/lefttosolve2/open-math-agents/'+self.new+'/nested/new.lean'
        routes={upstream+'git/refs/heads/main':json.dumps({'object':{'sha':self.new}}),upstream+route(self.old,self.new):json.dumps(self.comp),upstream+'git/commits/'+self.new:json.dumps(self.f.commit),raw:'added'}
        class Bridge:
            def __init__(self,*args): self.calls=[]
            def read(self,url):
                from lts_research.lts.dot_github import approved
                if not approved(url): raise ConfigError("Unsupported Dot GitHub connector route.")
                self.calls.append(url); return routes[url]
        bridge=Bridge()
        def fresh(*args):
            gh=PublicGitHub({},source_cache=self.cache); gh.authorize=lambda:None
            return gh
        with patch('lts_research.lts.dot_github.PublicGitHub.for_project',side_effect=fresh),patch('lts_research.lts.dot_github.Mailbox',return_value=bridge):
            actual=client(self.root,{},None,use_compare_cache=True)
            self.assertEqual(actual.revision(),self.new)
            self.assertEqual(actual.tree(self.new)['nested/new.lean'],self.f.c)
            self.assertEqual(actual.source(self.new,'nested/new.lean'),'added')
            self.assertEqual(bridge.calls,[upstream+'git/refs/heads/main',upstream+route(self.old,self.new),
                                          upstream+'git/commits/'+self.new,raw])
            # A fresh client still authenticates live main and its exact
            # tree. The immutable warm blob needs no raw connector request.
            bridge.calls.clear()
            warm=client(self.root,{},None,use_compare_cache=True)
            self.assertEqual(warm.revision(),self.new)
            self.assertEqual(warm.tree(self.new)['nested/new.lean'],self.f.c)
            self.assertEqual(warm.source(self.new,'nested/new.lean'),'added')
            self.assertEqual(bridge.calls,[upstream+'git/refs/heads/main'])
            # Historical PR-head route must not consume the persisted CAS,
            # even for the same SHA/path.
            self.assertEqual(warm.historical_source(self.new,'nested/new.lean'),'added')
            self.assertEqual(bridge.calls[-1],raw)
            # A moved main with a changed tree still requires a fresh
            # compare and commit verification, but the unchanged blob is
            # shared by object ID across immutable revisions.
            f=self.f
            nextroot=f.tree([('040000','tree',f.tree([('100644','blob',f.c,'new.lean')]),'nested'),
                             ('100755','blob',f.a,'exec'),('120000','blob',f.symlink,'link'),
                             ('100644','blob',f.c,'bad..lean')])
            new,commit=signed_with_parents(f,nextroot,[self.new])
            changes=[dict(filename='exec',status='modified',sha=f.a),
                     dict(filename='bad..lean',status='added',sha=f.c)]
            unknown='https://raw.githubusercontent.com/lefttosolve2/open-math-agents/'+new+'/exec'
            routes.update({upstream+'git/refs/heads/main':json.dumps({'object':{'sha':new}}),
                           upstream+route(self.new,new):json.dumps(compared(self.new,new,changes)),
                           upstream+'git/commits/'+new:json.dumps(commit),unknown:'wrong'})
            moved=client(self.root,{},None,use_compare_cache=True)
            bridge.calls.clear()
            self.assertEqual(moved.revision(),new)
            self.assertEqual(moved.source(new,'nested/new.lean'),'added')
            self.assertEqual(bridge.calls,[upstream+'git/refs/heads/main',upstream+route(self.new,new),
                                          upstream+'git/commits/'+new])
            # A mismatching raw source at an uncached tree object still
            # cannot pass simply because the URL is pinned.
            self.assertRaisesRegex(ConfigError,"Pinned source blob bytes differ",moved.source,new,'exec')
            self.assertEqual(bridge.calls[-1],unknown)
            count=len(bridge.calls); self.assertRaises(ConfigError,moved.revision); self.assertEqual(len(bridge.calls),count)
            # A disallowed path cannot reuse the same cached blob merely
            # because the exact public tree contains an alias to it.
            bad=client(self.root,{},None,use_compare_cache=True)
            bad.revision()
            self.assertRaisesRegex(ConfigError,"Unsupported Dot GitHub connector route",bad.source,new,'bad..lean')
            self.assertRaises(ConfigError,bad.require_untainted)

    def test_connector_blob_cache_corruption_and_guards(self):
        from lts_research.lts.github_backoff import Cooldown
        from lts_research.lts.scope import Refresh
        import sqlite3
        from contextlib import closing
        upstream='https://api.github.com/repos/lefttosolve2/open-math-agents/'
        raw='https://raw.githubusercontent.com/lefttosolve2/open-math-agents/'+self.new+'/nested/new.lean'
        routes={upstream+'git/refs/heads/main':json.dumps({'object':{'sha':self.new}}),upstream+route(self.old,self.new):json.dumps(self.comp),upstream+'git/commits/'+self.new:json.dumps(self.f.commit),raw:'added'}
        calls=[]
        class Bridge:
            def read(self,url): calls.append(url); return routes[url]
        permissions=dict(network=True,providers={"github-evidence":"eligible"},
                         roles={"lead":{"operations":{"verification.read":{"primary":"github-evidence"}}}})
        wait=self.root/"workspace/github-wait.sqlite"
        def fresh(*args):
            return PublicGitHub(permissions,source_cache=self.cache,cooldown=Cooldown(wait,clock=lambda:100))
        with patch('lts_research.lts.dot_github.PublicGitHub.for_project',side_effect=fresh),patch('lts_research.lts.dot_github.Mailbox',return_value=Bridge()):
            actual=client(self.root,permissions,None,use_compare_cache=True)
            actual.revision()
            self.assertEqual(actual.source(self.new,'nested/new.lean'),'added')
            def new_client():
                instance=client(self.root,permissions,None,use_compare_cache=True)
                instance.revision()
                return instance
            denied=new_client(); before=len(calls)
            permissions["network"]=False
            self.assertRaises(ConfigError,denied.source,self.new,'nested/new.lean')
            self.assertRaises(ConfigError,denied.require_untainted)
            self.assertEqual(len(calls),before)
            permissions["network"]=True
            expired=new_client(); before=len(calls); expired.deadline=0
            self.assertRaises(Refresh,expired.source,self.new,'nested/new.lean')
            self.assertEqual(len(calls),before)
            cooled=new_client(); before=len(calls)
            with closing(sqlite3.connect(wait)) as db,db:
                db.execute("INSERT OR REPLACE INTO wait VALUES(1,200,1)")
            self.assertRaisesRegex(ConfigError,"cooldown active",cooled.source,self.new,'nested/new.lean')
            self.assertRaises(ConfigError,cooled.require_untainted)
            self.assertEqual(len(calls),before)
            with closing(sqlite3.connect(wait)) as db,db:
                db.execute("DELETE FROM wait")
            corrupt=new_client(); before=len(calls)
            with closing(sqlite3.connect(self.root/"workspace/connector-blobs-v1.sqlite")) as db,db:
                db.execute("UPDATE blobs SET body=? WHERE oid=?",(b"wrong",self.f.c))
            self.assertRaisesRegex(ConfigError,"Cached public source blob bytes differ",corrupt.source,self.new,'nested/new.lean')
            self.assertRaises(ConfigError,corrupt.require_untainted)
            self.assertEqual(len(calls),before)

    def test_public_blob_store_bounded_and_concurrent(self):
        from concurrent.futures import ThreadPoolExecutor
        from contextlib import closing
        import sqlite3
        from lts_research.lts import public_blobs
        cache=public_blobs.PublicBlobs(self.root/"workspace/connector-blobs-v1.sqlite")
        def put(body):
            oid=git_hash(b"blob",body)
            cache.remember(oid,body)
            return oid
        with patch.object(public_blobs,"MAX_ENTRY",4),patch.object(public_blobs,"MAX_BYTES",6),patch.object(public_blobs,"MAX_ENTRIES",2):
            first=put(b"one")
            # Already initialized writers contend on the same SQLite lock.
            with ThreadPoolExecutor(max_workers=2) as pool:
                second,third=list(pool.map(put,[b"two",b"tri"]))
            self.assertIsNone(cache.read(first))
            self.assertEqual(cache.read(second),b"two")
            self.assertEqual(cache.read(third),b"tri")
            self.assertIsNone(cache.read(put(b"oversized")))
            fourth=put(b"x")
            self.assertEqual(cache.read(fourth),b"x")
            with closing(sqlite3.connect(cache.path)) as db:
                count,size=db.execute("SELECT count(*),sum(length(body)) FROM blobs").fetchone()
            self.assertEqual(count,2)
            self.assertLessEqual(size,6)
        # Byte and count bounds are independently effective.
        cache=public_blobs.PublicBlobs(self.root/"workspace/bytes.sqlite")
        with patch.object(public_blobs,"MAX_ENTRY",4),patch.object(public_blobs,"MAX_BYTES",6),patch.object(public_blobs,"MAX_ENTRIES",3):
            first=put(b"four")
            second=put(b"five")
            self.assertIsNone(cache.read(first))
            self.assertEqual(cache.read(second),b"five")

    def test_actual_connector_client_denial_stops_other_reads(self):
        upstream='https://api.github.com/repos/lefttosolve2/open-math-agents/'
        calls=[]
        class Bridge:
            def read(self,url):
                calls.append(url)
                if url.endswith('git/refs/heads/main'): return json.dumps({'object':{'sha':self_new}})
                raise RateLimited(999)
        self_new=self.new; gh=PublicGitHub({},source_cache=self.cache); gh.authorize=lambda:None
        with patch('lts_research.lts.dot_github.PublicGitHub.for_project',return_value=gh),patch('lts_research.lts.dot_github.Mailbox',return_value=Bridge()):
            actual=client(self.root,{},None,use_compare_cache=True); actual.revision(); self.assertRaises(RateLimited,actual.tree,self.new)
            self.assertRaises(ConfigError,actual.revision); self.assertEqual(len(calls),2)

    def test_malformed_compare_and_budget_are_sticky(self):
        c=copy.deepcopy(self.comp); c['base_commit']['sha']='f'*40
        gh=Fake(self.cache,{route(self.old,self.new):c}); src=CompareSource(gh); src.allow_main(self.new)
        self.assertRaises(ConfigError,src.regular,self.new); self.assertTrue(src.failed)
        self.assertRaises(ConfigError,src.regular,self.new); self.assertEqual(len(gh.calls),1)
        gh=Fake(self.cache,self.routes); src=CompareSource(gh,limit=1); src.allow_main(self.new)
        self.assertRaises(ConfigError,src.regular,self.new); self.assertTrue(src.failed)
    def test_source_scope_disqualification_not_terminal(self):
        upstream='https://api.github.com/repos/lefttosolve2/open-math-agents/'
        routes={upstream+'git/refs/heads/main':json.dumps({'object':{'sha':self.new}}),upstream+route(self.old,self.new):json.dumps(self.comp),upstream+'git/commits/'+self.new:json.dumps(self.f.commit)}
        class Bridge:
            def read(self,url): return routes[url]
        gh=PublicGitHub({},source_cache=self.cache); gh.authorize=lambda:None
        with patch('lts_research.lts.dot_github.PublicGitHub.for_project',return_value=gh),patch('lts_research.lts.dot_github.Mailbox',return_value=Bridge()):
            actual=client(self.root,{},None,use_compare_cache=True); actual.revision(); actual.tree(self.new)
            self.assertRaises(ConfigError,actual.problem_changes,self.old,self.new)
            # Exact changed paths outside registered problem files are a normal
            # disqualification, not corrupted transport evidence.
            actual.require_untainted(); self.assertEqual(actual.revision(),self.new)
    def test_noncompare_pr_transport_is_sticky(self):
        self_new=self.new; calls=[]
        class Bridge:
            def read(self,url):
                calls.append(url)
                if url.endswith('git/refs/heads/main'): return json.dumps({'object':{'sha':self_new}})
                raise ConfigError('Synthetic PR transport refused')
        gh=PublicGitHub({},source_cache=self.cache); gh.authorize=lambda:None
        with patch('lts_research.lts.dot_github.PublicGitHub.for_project',return_value=gh),patch('lts_research.lts.dot_github.Mailbox',return_value=Bridge()):
            actual=client(self.root,{},None,use_compare_cache=True); actual.revision(); self.assertRaises(ConfigError,actual.read,'pulls/1')
            self.assertRaises(ConfigError,actual.require_untainted); self.assertRaises(ConfigError,actual.revision); self.assertEqual(len(calls),2)
    def test_ref_integrity_is_sticky(self):
        calls=[]
        class Bridge:
            def read(self,url): calls.append(url); return json.dumps({'object':{'sha':'bad'}})
        gh=PublicGitHub({},source_cache=self.cache); gh.authorize=lambda:None
        with patch('lts_research.lts.dot_github.PublicGitHub.for_project',return_value=gh),patch('lts_research.lts.dot_github.Mailbox',return_value=Bridge()):
            actual=client(self.root,{},None,use_compare_cache=True); self.assertRaises(ConfigError,actual.revision); self.assertRaises(ConfigError,actual.revision); self.assertEqual(len(calls),1)
    def test_closed_pr_historical_read_preserves_existing_route(self):
        upstream='https://api.github.com/repos/lefttosolve2/open-math-agents/'
        head='a'*40; raw='https://raw.githubusercontent.com/lefttosolve2/open-math-agents/'+head+'/proofs/old.lean'
        calls=[]
        class Bridge:
            def read(self,url): calls.append(url); self_url=url; return 'old proposal' if self_url==raw else json.dumps({'object':{'sha':self_new}})
        self_new=self.new; gh=PublicGitHub({},source_cache=self.cache); gh.authorize=lambda:None
        with patch('lts_research.lts.dot_github.PublicGitHub.for_project',return_value=gh),patch('lts_research.lts.dot_github.Mailbox',return_value=Bridge()):
            actual=client(self.root,{},None,use_compare_cache=True)
            self.assertEqual(actual.historical_source(head,'proofs/old.lean'),'old proposal'); self.assertEqual(calls,[raw]); actual.require_untainted()
    def test_collector_optional_wiki_cannot_hide_terminal_taint(self):
        from lts_research.lts import evidence as collector
        gh=Fake(self.cache,{}); src=CompareSource(gh); github=Mock(); github.revision.return_value=self.new; github.tree.return_value={}
        def malformed(): raise ConfigError('Synthetic malformed comparison')
        github.problem_changes.side_effect=lambda *a:src.guard(malformed); github.require_untainted=src.require_untainted
        public=Mock(); public.guides.return_value={}; public.revision.return_value=(self.old,{})
        run={'permissions':{},'searchStrategy':'quick-wins'}
        with patch.object(collector.onboarding,'require_closed'),patch.object(collector,'require_snapshot'),patch.object(collector,'authorize_read'),patch.object(collector,'_proof') as proof,patch.object(collector.assignment,'save_input') as save,patch.object(collector.intake,'write') as stage:
            self.assertRaises(ConfigError,collector.prepare,self.root,run,target='example',public=public,github=github)
            proof.assert_not_called(); save.assert_not_called(); stage.assert_not_called(); self.assertTrue(src.failed)

if __name__=='__main__': unittest.main()
