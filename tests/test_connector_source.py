"""Offline staged integration tests; synthetic fixtures only."""
import copy, pathlib, unittest, sys, json
from unittest.mock import patch, Mock
from lts_research.connector_source import CompareSource
from lts_research.config import ConfigError
from lts_research.github_backoff import RateLimited
from lts_research.source_reconstruction import git_hash
from lts_research.public_github import PublicGitHub
from lts_research.dot_github import client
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

def route(old,new,page=1): return f'compare/{old}...{new}?per_page=1&page={page}'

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
        c=compared(self.old,self.new,[{'filename':f'proofs/file{i}.lean'} for i in range(300)]); gh=Fake(self.cache,{route(self.old,self.new):c}); source=CompareSource(gh); source.allow_main(self.new)
        self.assertRaises(ConfigError,source.regular,self.new); self.assertEqual(len(gh.calls),1)
    def test_capped_chain_and_wiki(self):
        f=self.f; pivot=self.new; firstcomp=self.comp; nextroot=f.tree([('040000','tree',f.tree([('100644','blob',f.c,'new.lean')]),'nested'),('100755','blob',f.a,'exec'),('120000','blob',f.symlink,'link')]); old=f.old; f.old=pivot; new,newcommit=f.signed_fixture(nextroot); f.old=old
        capped=compared(old,new,[{'filename':f'proofs/f{i}.lean'} for i in range(300)],pivot=pivot,ahead=2)
        routes={route(old,new):capped,route(old,pivot):firstcomp,'git/commits/'+pivot:f.commit,route(pivot,new):compared(pivot,new,[{'filename':'exec','status':'modified','sha':f.a}]),'git/commits/'+new:newcommit}
        gh=Fake(self.cache,routes); source=CompareSource(gh); source.allow_main(new)
        self.assertEqual(source.regular(new)['exec'],f.a); self.assertEqual(len(gh.calls),5)
        self.assertEqual(source.changed(pivot,new),[{'filename':'exec','status':'modified'}]); self.assertEqual(len(gh.calls),5)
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
            def read(self,url): self.calls.append(url); return routes[url]
        bridge=Bridge(); gh=PublicGitHub({},source_cache=self.cache); gh.authorize=lambda:None
        with patch('lts_research.dot_github.PublicGitHub.for_project',return_value=gh),patch('lts_research.dot_github.Mailbox',return_value=bridge):
            actual=client(self.root,{},None,use_compare_cache=True)
            self.assertEqual(actual.revision(),self.new)
            self.assertEqual(actual.tree(self.new)['nested/new.lean'],self.f.c)
            self.assertEqual(actual.source(self.new,'nested/new.lean'),'added')
            self.assertFalse(any('/git/trees/' in url for url in bridge.calls))
            # A mismatching raw source cannot pass simply because the URL is pinned.
            routes[raw]='wrong'; actual._source.cache_clear()
            self.assertRaises(ConfigError,actual.source,self.new,'nested/new.lean')
            count=len(bridge.calls); self.assertRaises(ConfigError,actual.revision); self.assertEqual(len(bridge.calls),count)
    def test_actual_connector_client_denial_stops_other_reads(self):
        upstream='https://api.github.com/repos/lefttosolve2/open-math-agents/'
        calls=[]
        class Bridge:
            def read(self,url):
                calls.append(url)
                if url.endswith('git/refs/heads/main'): return json.dumps({'object':{'sha':self_new}})
                raise RateLimited(999)
        self_new=self.new; gh=PublicGitHub({},source_cache=self.cache); gh.authorize=lambda:None
        with patch('lts_research.dot_github.PublicGitHub.for_project',return_value=gh),patch('lts_research.dot_github.Mailbox',return_value=Bridge()):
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
        with patch('lts_research.dot_github.PublicGitHub.for_project',return_value=gh),patch('lts_research.dot_github.Mailbox',return_value=Bridge()):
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
        with patch('lts_research.dot_github.PublicGitHub.for_project',return_value=gh),patch('lts_research.dot_github.Mailbox',return_value=Bridge()):
            actual=client(self.root,{},None,use_compare_cache=True); actual.revision(); self.assertRaises(ConfigError,actual.read,'pulls/1')
            self.assertRaises(ConfigError,actual.require_untainted); self.assertRaises(ConfigError,actual.revision); self.assertEqual(len(calls),2)
    def test_ref_integrity_is_sticky(self):
        calls=[]
        class Bridge:
            def read(self,url): calls.append(url); return json.dumps({'object':{'sha':'bad'}})
        gh=PublicGitHub({},source_cache=self.cache); gh.authorize=lambda:None
        with patch('lts_research.dot_github.PublicGitHub.for_project',return_value=gh),patch('lts_research.dot_github.Mailbox',return_value=Bridge()):
            actual=client(self.root,{},None,use_compare_cache=True); self.assertRaises(ConfigError,actual.revision); self.assertRaises(ConfigError,actual.revision); self.assertEqual(len(calls),1)
    def test_closed_pr_historical_read_preserves_existing_route(self):
        upstream='https://api.github.com/repos/lefttosolve2/open-math-agents/'
        head='a'*40; raw='https://raw.githubusercontent.com/lefttosolve2/open-math-agents/'+head+'/proofs/old.lean'
        calls=[]
        class Bridge:
            def read(self,url): calls.append(url); self_url=url; return 'old proposal' if self_url==raw else json.dumps({'object':{'sha':self_new}})
        self_new=self.new; gh=PublicGitHub({},source_cache=self.cache); gh.authorize=lambda:None
        with patch('lts_research.dot_github.PublicGitHub.for_project',return_value=gh),patch('lts_research.dot_github.Mailbox',return_value=Bridge()):
            actual=client(self.root,{},None,use_compare_cache=True)
            self.assertEqual(actual.historical_source(head,'proofs/old.lean'),'old proposal'); self.assertEqual(calls,[raw]); actual.require_untainted()
    def test_collector_optional_wiki_cannot_hide_terminal_taint(self):
        from lts_research import collector
        gh=Fake(self.cache,{}); src=CompareSource(gh); github=Mock(); github.revision.return_value=self.new; github.tree.return_value={}
        def malformed(): raise ConfigError('Synthetic malformed comparison')
        github.problem_changes.side_effect=lambda *a:src.guard(malformed); github.require_untainted=src.require_untainted
        public=Mock(); public.guides.return_value={}; public.revision.return_value=(self.old,{})
        run={'permissions':{},'searchStrategy':'quick-wins'}
        with patch.object(collector.onboarding,'require_closed'),patch.object(collector,'require_snapshot'),patch.object(collector,'authorize_read'),patch.object(collector,'_proof') as proof,patch.object(collector.managed,'save_input') as save,patch.object(collector.intake,'write') as stage:
            self.assertRaises(ConfigError,collector.prepare,self.root,run,target='example',public=public,github=github)
            proof.assert_not_called(); save.assert_not_called(); stage.assert_not_called(); self.assertTrue(src.failed)

if __name__=='__main__': unittest.main()
