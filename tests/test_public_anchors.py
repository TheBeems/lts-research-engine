"""Durable public anchors, bounded readback and safe exact selection, offline."""
import copy, pathlib, sqlite3, unittest, zlib, hashlib
from unittest.mock import patch
from lts_research.config import ConfigError
from lts_research.lts.public_anchors import PublicAnchors, bounded_unpack, digest
from test_source_reconstruction import reconstruct
from lts_research.lts.git_tree import reconstruct_next, git_hash
from lts_research.lts.connector_source import CompareSource
from lts_research.lts.public_compare_plan import PublicPlan
import test_source_reconstruction as fixtures
from test_connector_source import Fake,FakeCache,compared,route,plan_page,signed_with_parents

class Anchors(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.Test(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.path=pathlib.Path(self.f.tmp.name)/'anchors.sqlite'; self.store=PublicAnchors(self.path)
        self.one=self.f.verify(); self.two,self.c2,self.k2=self.next(self.one,self.f.a)
        self.three,self.c3,self.k3=self.next(self.two,self.f.b)
        self.four,self.c4,self.k4=self.next(self.three,self.f.c)
    def next(self,prior,h):
        f=self.f; root=f.tree([('040000','tree',f.tree([('100644','blob',f.c,'new.lean')]),'nested'),('100755','blob',h,'exec'),('120000','blob',f.symlink,'link')]); old=f.old; f.old=prior.revision; n,k=f.signed_fixture(root); f.old=old
        c=compared(prior.revision,n,[{'filename':'exec','status':'modified','sha':h}]); return reconstruct_next(prior,n,c,k),c,k
    def test_rotation_and_restart(self):
        self.assertEqual(self.store.slots(),{}); self.assertFalse(self.path.exists())
        self.store.save('main',self.one); self.store.save('wiki',self.one)
        self.store.save('main',self.two,expected_current=self.one.revision)
        self.store.save('main',self.three,expected_current=self.two.revision)
        self.store.save('main',self.four,expected_current=self.three.revision)
        again=PublicAnchors(self.path); self.assertEqual(again.slots(),{'main':self.four.revision,'previous':self.three.revision,'wiki':self.one.revision})
        self.assertIsNone(again.load(self.two.revision))
        for p in (self.one,self.three,self.four):
            restored=again.load(p.revision); self.assertEqual(restored.commit_object,p.commit_object); self.assertEqual(restored.root,p.root); self.assertEqual(restored.regular_blobs(),p.regular_blobs())
        self.assertEqual(self.store.load(self.one.revision).root,self.one.root)
    def test_compare_and_set(self):
        self.store.save('main',self.one); self.store.save('main',self.two,expected_current=self.one.revision)
        self.assertRaises(ConfigError,self.store.save,'main',self.three,expected_current=self.one.revision)
        self.assertEqual(self.store.slots()['main'],self.two.revision)
    def test_transaction_readback_failure_preserves_pointer(self):
        self.store.save('main',self.one); real=self.store._read; count=[0]
        def fail(db,rev):
            count[0]+=1
            if count[0]==2: raise ConfigError('Synthetic readback failure')
            return real(db,rev)
        with patch.object(self.store,'_read',side_effect=fail): self.assertRaises(ConfigError,self.store.save,'main',self.two,expected_current=self.one.revision)
        self.assertEqual(self.store.slots(),{'main':self.one.revision}); self.assertIsNone(self.store.load(self.two.revision))
    def test_packed_corruption(self):
        self.store.save('main',self.one)
        with sqlite3.connect(self.path) as db: db.execute('UPDATE anchors SET packed=?',(b'bad',))
        self.assertRaises(ConfigError,self.store.load,self.one.revision)
    def test_tampered_tree_even_with_recomputed_byte_hash(self):
        self.store.save('main',self.one)
        with sqlite3.connect(self.path) as db:
            packed=db.execute('SELECT packed FROM anchors').fetchone()[0]; raw=zlib.decompress(packed).replace(self.f.c.encode(),self.f.a.encode()); changed=zlib.compress(raw)
            db.execute('UPDATE anchors SET packed=?,raw_size=?,raw_hash=?,packed_hash=?',(changed,len(raw),digest(raw),digest(changed)))
        self.assertRaises(ConfigError,self.store.load,self.one.revision)
    def test_tampered_commit(self):
        self.store.save('main',self.one)
        with sqlite3.connect(self.path) as db: db.execute('UPDATE anchors SET commit_object=?',(b'wrong',))
        self.assertRaises(ConfigError,self.store.load,self.one.revision)
    def test_bounded_decompress(self):
        self.assertRaises(ConfigError,bounded_unpack,zlib.compress(b'x'*1000),10)
        self.assertRaises(ConfigError,bounded_unpack,zlib.compress(b'a')+b'garbage',1)
        self.assertEqual(bounded_unpack(zlib.compress(b'a'),1),b'a')
    def test_unknown_database_left_unchanged(self):
        with sqlite3.connect(self.path) as db: db.execute('CREATE TABLE unrelated (x)')
        before=self.path.read_bytes(); self.assertRaises(ConfigError,self.store.save,'main',self.one); self.assertEqual(self.path.read_bytes(),before)
    def test_restart_selects_durable_anchor(self):
        self.store.save('main',self.one)
        gh=Fake(FakeCache(self.f.repo,self.f.old),{route(self.one.revision,self.two.revision):self.c2,'git/commits/'+self.two.revision:self.k2})
        src=CompareSource(gh,anchor_store=PublicAnchors(self.path)); src.allow_main(self.two.revision)
        self.assertEqual(src.regular(self.two.revision),self.two.regular_blobs()); self.assertEqual(len(gh.calls),2)
        self.assertEqual(self.store.slots()['main'],self.two.revision)
    def test_repeated_source_lookups_reuse_verified_storage_and_map(self):
        from lts_research.lts.git_tree import VerifiedTree
        self.store.save('main',self.one)
        gh=Fake(FakeCache(self.f.repo,None),{}); src=CompareSource(gh,anchor_store=self.store); src.allow_main(self.one.revision)
        original=VerifiedTree.regular_blobs
        with patch.object(self.store,'load',wraps=self.store.load) as load,patch.object(self.store,'slots',wraps=self.store.slots) as slots,patch.object(VerifiedTree,'regular_blobs',autospec=True,side_effect=original) as maps:
            self.assertEqual(src.blob(self.one.revision,'exec'),self.f.b)
            count=(load.call_count,slots.call_count,maps.call_count)
            for _ in range(10): self.assertEqual(src.blob(self.one.revision,'exec'),self.f.b)
            self.assertEqual((load.call_count,slots.call_count,maps.call_count),count)
            self.assertEqual(maps.call_count,1); self.assertEqual(gh.calls,[])
            full=src.regular(self.one.revision); full.pop('exec'); self.assertEqual(src.blob(self.one.revision,'exec'),self.f.b)

    def test_slow_older_run_cannot_rotate_newer_anchor(self):
        self.store.save('main',self.one)
        gh=Fake(FakeCache(self.f.repo,self.f.old),{route(self.one.revision,self.two.revision):self.c2,'git/commits/'+self.two.revision:self.k2})
        original=gh.read
        def competing(path):
            if path==route(self.one.revision,self.two.revision):
                self.store.save('main',self.three,expected_current=self.one.revision)
            return original(path)
        gh.read=competing; src=CompareSource(gh,anchor_store=self.store); src.allow_main(self.two.revision)
        self.assertRaises(ConfigError,src.regular,self.two.revision); self.assertTrue(src.failed)
        self.assertEqual(self.store.slots()['main'],self.three.revision)
        self.assertIsNone(self.store.load(self.two.revision))

    def test_exact_durable_anchor_does_not_need_original_git_cache(self):
        self.store.save('main',self.one)
        cache=FakeCache(self.f.repo,None); gh=Fake(cache,{})
        src=CompareSource(gh,anchor_store=self.store); src.allow_main(self.one.revision)
        self.assertEqual(src.regular(self.one.revision),self.one.regular_blobs()); self.assertEqual(gh.calls,[])
    def test_older_wiki_selects_previous_only_after_authentic_behind(self):
        self.store.save('main',self.one); self.store.save('main',self.three,expected_current=self.one.revision)
        # Wiki pin two is between previous and current main; first anchor is too new.
        newer,older=self.three.revision,self.two.revision
        behind=dict(compared(newer,older,[]),status='behind',ahead_by=0,behind_by=1,total_commits=0,commits=[],merge_base_commit={'sha':older})
        routes={route(newer,older):behind,route(self.one.revision,older):self.c2,'git/commits/'+older:self.k2,route(older,newer):self.c3}
        gh=Fake(FakeCache(self.f.repo,self.f.old),routes); src=CompareSource(gh,anchor_store=self.store); src.allow_main(newer)
        self.assertEqual(src.changed(older,newer),[{'filename':'exec','status':'modified'}]); self.assertEqual(self.store.slots()['wiki'],older)
        self.assertIn(route(newer,older),gh.calls)
    def test_older_than_all_valid_anchors_is_terminal(self):
        self.store.save('main',self.one)
        fake='f'*40; old=self.one.revision
        ahead=compared(fake,old,[{'filename':'exec','status':'modified','sha':self.f.b}]); behind=dict(compared(old,fake,[]),status='behind',ahead_by=0,behind_by=1,total_commits=0,commits=[],merge_base_commit={'sha':fake})
        gh=Fake(FakeCache(self.f.repo,None),{route(fake,old):ahead,route(old,fake):behind}); src=CompareSource(gh,anchor_store=self.store); src.allow_main(old)
        self.assertRaises(ConfigError,src.changed,fake,old); self.assertTrue(src.failed); self.assertEqual(len(gh.calls),2)
    def test_corrupt_anchor_is_terminal_no_remote_fallback(self):
        self.store.save('main',self.one)
        with sqlite3.connect(self.path) as db: db.execute('UPDATE anchors SET packed=?',(b'bad',))
        gh=Fake(FakeCache(self.f.repo,self.f.old),{}); src=CompareSource(gh,anchor_store=self.store); src.allow_main(self.two.revision)
        self.assertRaises(ConfigError,src.regular,self.two.revision); self.assertTrue(src.failed); self.assertEqual(gh.calls,[])

    def waves(self):
        """Four exact synthetic 150-file waves; 600 additions overall."""
        f=self.f;base=self.one.revision
        rows=[('040000','tree',f.tree([('100644','blob',f.c,'new.lean')]),'nested'),
              ('100755','blob',f.b,'exec'),('120000','blob',f.symlink,'link')]
        revisions=[base]; commits={};changes=[]
        for i in range(4):
            files=[('100644','blob',f.a,f'{j:03}.lean') for j in range(150)]
            rows.append(('040000','tree',f.tree(files),f'wave-{i}'))
            rev,commit=signed_with_parents(f,f.tree(rows),[revisions[-1]])
            revisions.append(rev);commits[rev]=commit
            changes.append([dict(filename=f'wave-{i}/{name}',status='added',sha=oid) for _,_,oid,name in files])
        routes={}
        for i in range(4):
            for j in range(i+1,5):
                old,new=revisions[i],revisions[j]
                all_files=[f for wave in changes[i:j] for f in wave]
                comp=compared(old,new,all_files[:300],pivot=revisions[i+1],ahead=j-i)
                routes[route(old,new)]=comp
                if len(all_files)>=300:
                    routes[route(old,new,size=100)]=plan_page(comp,[(revisions[k],[revisions[k-1]]) for k in range(i+1,j+1)])
                routes['git/commits/'+new]=commits[new]
        return revisions,routes,commits

    def test_budget_checkpoint_exact_resume_without_rotating_official_slots(self):
        # Start with all three distinct official slots.
        self.store.save('main',self.four);self.store.save('wiki',self.two)
        self.store.save('main',self.one,expected_current=self.four.revision)
        original=self.store.slots()
        revs,routes,commits=self.waves();p0,p1,p2,p3,goal=revs
        gh=Fake(FakeCache(self.f.repo,None),routes)
        source=CompareSource(gh,anchor_store=self.store,limit=9);source.allow_main(goal)
        with self.assertRaisesRegex(ConfigError,'remaining read budget'):source.snapshot(goal)
        self.assertTrue(source.failed);self.assertEqual(len(gh.calls),8)
        self.assertEqual(self.store.slots(),original)
        self.assertIsNone(self.store.load(p2))
        progress=self.store.load_progress(p0)
        self.assertEqual(progress.identity[:3],(p0,goal,p2))
        self.assertEqual(progress.snapshot.root,commits[p2]['tree']['sha'])
        with self.assertRaises(ConfigError):source.snapshot(p2)
        self.assertEqual(len(gh.calls),8)
        # New host run, same observed pin and both fresh ancestry comparisons.
        gh2=Fake(FakeCache(self.f.repo,None),routes)
        resumed=CompareSource(gh2,anchor_store=PublicAnchors(self.path),limit=6);resumed.allow_main(goal)
        out=resumed.snapshot(goal)
        self.assertEqual(out.root,commits[goal]['tree']['sha'])
        self.assertEqual(gh2.calls[:2],[route(p0,p2),route(p2,goal)])
        self.assertEqual(len(gh2.calls),6)
        self.assertNotIn(route(p2,goal,size=100),gh2.calls)
        self.assertNotIn(route(p0,goal),gh2.calls)
        self.assertEqual(self.store.slots(),dict(main=goal,previous=p0,wiki=self.two.revision))
        self.assertIsNone(self.store.load_progress(goal))
        self.assertIsNone(self.store.load(p2))

    def test_progress_integrity_and_cas(self):
        self.store.save('main',self.one)
        key=self.store.save_progress(self.one.revision,self.four.revision,self.two)
        self.assertEqual(self.store.load_progress(self.one.revision).identity,key)
        self.assertRaises(ConfigError,self.store.save_progress,self.one.revision,self.four.revision,self.three)
        self.assertRaises(ConfigError,self.store.save_progress,self.one.revision,self.four.revision,self.two,expected=key)
        key2=self.store.save_progress(self.one.revision,self.four.revision,self.three,expected=key)
        self.assertNotEqual(key,key2)
        self.assertEqual(self.store.slots(),{'main':self.one.revision})
        with sqlite3.connect(self.path) as db: db.execute('UPDATE progress SET packed=?',(b'bad',))
        gh=Fake(FakeCache(self.f.repo,None),{})
        src=CompareSource(gh,anchor_store=self.store);src.allow_main(self.four.revision)
        self.assertRaises(ConfigError,src.snapshot,self.four.revision);self.assertTrue(src.failed);self.assertEqual(gh.calls,[])
        self.assertEqual(self.store.slots(),{'main':self.one.revision})

    def test_progress_fresh_ancestry_refusal_cannot_fallback(self):
        self.store.save('main',self.one);self.store.save_progress(self.one.revision,self.four.revision,self.two)
        base,advance,goal=self.one.revision,self.two.revision,self.four.revision
        invalid=dict(self.c2,status='diverged')
        for routes in [{route(base,advance):invalid},{route(base,advance):self.c2,route(advance,goal):ConfigError('Connector denied')}]:
            gh=Fake(FakeCache(self.f.repo,None),routes);src=CompareSource(gh,anchor_store=self.store);src.allow_main(goal)
            self.assertRaises(ConfigError,src.snapshot,goal);self.assertTrue(src.failed)
            self.assertNotIn(route(base,goal),gh.calls)
            self.assertEqual(self.store.slots(),{'main':base})
            self.assertEqual(self.store.load_progress(base).snapshot.revision,advance)

    def test_progress_is_not_authorized_for_wiki_or_rollback_promotion(self):
        self.store.save('main',self.one);self.store.save_progress(self.one.revision,self.four.revision,self.two)
        base,advance=self.one.revision,self.two.revision
        # New live main actually equals the historical intermediate: bypass
        # progress preselection and reconstruct from retained official anchor.
        gh=Fake(FakeCache(self.f.repo,None),{route(base,advance):self.c2,'git/commits/'+advance:self.k2})
        src=CompareSource(gh,anchor_store=self.store);src.allow_main(advance)
        self.assertEqual(src.snapshot(advance).root,self.two.root)
        self.assertEqual(gh.calls,[route(base,advance),'git/commits/'+advance])
        self.assertIsNone(self.store.load_progress(advance))
        # Recreate a distinct progress and show it cannot seed older Wiki acquisition.
        self.store.save_progress(advance,self.four.revision,self.three)
        middle=self.three.revision
        routes={route(middle,advance):dict(compared(middle,advance,[]),status='behind',
                ahead_by=0,behind_by=1,total_commits=0,commits=[],merge_base_commit={'sha':advance})}
        gh=Fake(FakeCache(self.f.repo,None),routes);src=CompareSource(gh,anchor_store=self.store);src.allow_main(advance)
        with self.assertRaises(ConfigError):src.snapshot(middle)
        self.assertEqual(gh.calls,[])
        self.assertIsNone(self.store.load(middle))

    def test_authenticated_behind_excludes_progress_before_ordinary_anchor(self):
        self.store.save('main',self.one)
        revs,routes,commits=self.waves();base,p1,p2,p3,goal=revs
        first=CompareSource(Fake(FakeCache(self.f.repo,None),routes),anchor_store=self.store,limit=9)
        first.allow_main(goal);self.assertRaises(ConfigError,first.snapshot,goal)
        self.assertEqual(self.store.load_progress(base).snapshot.revision,p2)
        routes[route(p2,p1)]=dict(compared(p2,p1,[]),status='behind',ahead_by=0,behind_by=1,
                                   total_commits=0,commits=[],merge_base_commit={'sha':p1})
        gh=Fake(FakeCache(self.f.repo,None),routes);src=CompareSource(gh,anchor_store=self.store)
        src.allow_main(p1);self.assertEqual(src.snapshot(p1).root,commits[p1]['tree']['sha'])
        self.assertEqual(gh.calls,[route(base,p2),route(p2,p1),route(base,p1),'git/commits/'+p1])
        self.assertEqual(self.store.slots()['main'],p1);self.assertIsNone(self.store.load_progress(p1))

    def test_corrupt_base_anchor_is_terminal_even_with_valid_progress(self):
        self.store.save('main',self.one);self.store.save_progress(self.one.revision,self.four.revision,self.two)
        with sqlite3.connect(self.path) as db:db.execute('UPDATE anchors SET packed=?',(b'bad',))
        gh=Fake(FakeCache(self.f.repo,None),{});src=CompareSource(gh,anchor_store=self.store)
        src.allow_main(self.four.revision);self.assertRaises(ConfigError,src.snapshot,self.four.revision)
        self.assertTrue(src.failed);self.assertEqual(gh.calls,[])

    def test_budget_failure_acquiring_wiki_never_creates_progress(self):
        self.store.save('main',self.one);revs,routes,_=self.waves();wiki=revs[-1];live='f'*40
        routes[route(wiki,live)]=compared(wiki,live,[])
        gh=Fake(FakeCache(self.f.repo,None),routes);src=CompareSource(gh,anchor_store=self.store,limit=10)
        src.allow_main(live)
        with self.assertRaisesRegex(ConfigError,'remaining read budget'):src.changed(wiki,live)
        self.assertTrue(src.failed)
        self.assertEqual(self.store.slots(),{'main':self.one.revision})
        self.assertIsNone(self.store.load_progress(self.one.revision))

    def test_progress_base_metadata_mismatch_fails_closed(self):
        self.store.save('main',self.one);self.store.save_progress(self.one.revision,self.four.revision,self.two)
        with sqlite3.connect(self.path) as db:db.execute('UPDATE progress SET base=?',(self.three.revision,))
        gh=Fake(FakeCache(self.f.repo,None),{})
        with self.assertRaises(ConfigError):CompareSource(gh,anchor_store=self.store)
        self.assertEqual(gh.calls,[])


    def test_progress_v1_migration_failure_is_atomic(self):
        self.store.save('main',self.one)
        before=self.path.read_bytes()
        self.assertRaises(ConfigError,self.store.save_progress,self.one.revision,self.four.revision,self.three)
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],1)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='progress'").fetchone())
        self.assertEqual(self.path.read_bytes(),before)
        self.assertIsNone(self.store.load_progress(self.one.revision))

    def saved_plan_fixture(self):
        self.store.save('main',self.one)
        revs,routes,commits=self.waves(); p0,p1,p2,p3,goal=revs
        gh=Fake(FakeCache(self.f.repo,None),routes)
        src=CompareSource(gh,anchor_store=self.store,limit=9);src.allow_main(goal)
        with self.assertRaisesRegex(ConfigError,'remaining read budget'):src.snapshot(goal)
        plan=PublicPlan(self.path).load()
        self.assertEqual((plan.base,plan.start,plan.goal,plan.path),(p0,p0,goal,tuple(revs)))
        self.assertEqual(self.store.load_progress(p0).snapshot.revision,p2)
        return revs,routes,commits,plan

    def test_moving_tip_finishes_old_waypoint_then_exact_new_root(self):
        revs,routes,commits,plan=self.saved_plan_fixture()
        p0,p1,p2,p3,goal=revs
        # New exact commit with unchanged tree, so the old goal is an actual
        # historical waypoint, never a source authorized by the new live pin.
        new,k=signed_with_parents(self.f,commits[goal]['tree']['sha'],[goal])
        routes[route(p2,new)]=compared(p2,new,routes[route(p2,goal)]['files'],pivot=p3,ahead=3)
        routes[route(goal,new)]=compared(goal,new,[],pivot=new)
        routes['git/commits/'+new]=k
        gh=Fake(FakeCache(self.f.repo,None),routes)
        src=CompareSource(gh,anchor_store=self.store,limit=9);src.allow_main(new)
        exact=src.snapshot(new)
        self.assertEqual(exact.root,k['tree']['sha']);self.assertEqual(exact.revision,new)
        self.assertEqual(gh.calls[:4],[route(p0,p2),route(p2,new),route(goal,new),route(p2,goal)])
        self.assertEqual(len(gh.calls),9)
        self.assertNotIn(route(p2,goal,size=100),gh.calls)
        self.assertNotIn(route(p2,new,size=100),gh.calls)
        self.assertEqual(self.store.slots(),dict(main=new,previous=p0))
        self.assertIsNone(self.store.load_progress(new))
        self.assertNotIn(goal,src.authorized)
        with self.assertRaises(ConfigError):src.snapshot(goal)
        self.assertEqual(len(gh.calls),9)

    def test_moving_tip_denied_waypoint_is_terminal(self):
        revs,routes,commits,plan=self.saved_plan_fixture()
        p0,p1,p2,p3,goal=revs;new='f'*40
        routes[route(p2,new)]=compared(p2,new,routes[route(p2,goal)]['files'],pivot=p3,ahead=3)
        routes[route(goal,new)]=ConfigError('Connector denied')
        gh=Fake(FakeCache(self.f.repo,None),routes)
        src=CompareSource(gh,anchor_store=self.store);src.allow_main(new)
        with self.assertRaises(ConfigError):src.snapshot(new)
        self.assertTrue(src.failed)
        self.assertEqual(gh.calls,[route(p0,p2),route(p2,new),route(goal,new)])
        self.assertEqual(self.store.load_progress(p0).snapshot.revision,p2)
        self.assertEqual(PublicPlan(self.path).load(),plan)
        self.assertEqual(self.store.slots(),{'main':p0})

    def test_plan_corruption_cas_and_restore(self):
        revs,routes,commits,plan=self.saved_plan_fixture()
        store=PublicPlan(self.path)
        with self.assertRaisesRegex(ConfigError,'concurrently'):store.save(plan,expected=None)
        self.assertEqual(store.save(plan,expected=plan.identity),plan.identity)
        copy_path=self.path.with_name('restored.sqlite')
        restored=PublicPlan(copy_path)
        restored.path.write_bytes(store.path.read_bytes())
        self.assertEqual(restored.load(),plan)
        # Corrupt sidecar fails closed before any connector or current-source
        # action; the separate verified progress and official slots are intact.
        with sqlite3.connect(store.path) as db:db.execute("UPDATE plan SET body=?",(b'{}',))
        gh=Fake(FakeCache(self.f.repo,None),routes)
        src=CompareSource(gh,anchor_store=self.store);src.allow_main(revs[-1])
        with self.assertRaises(ConfigError):src.snapshot(revs[-1])
        self.assertTrue(src.failed);self.assertEqual(gh.calls,[])
        self.assertEqual(self.store.load_progress(revs[0]).snapshot.revision,revs[2])
        self.assertEqual(self.store.slots(),{'main':revs[0]})

    def test_cached_plan_does_not_authorize_a_wiki_pin(self):
        revs,routes,commits,plan=self.saved_plan_fixture()
        gh=Fake(FakeCache(self.f.repo,None),routes)
        src=CompareSource(gh,anchor_store=self.store)
        with self.assertRaises(ConfigError):src.snapshot(revs[-1])
        self.assertEqual(gh.calls,[])
        self.assertIsNone(self.store.load(revs[-1]))

    def test_locally_rehashed_parent_order_still_requires_authenticated_endpoint(self):
        from lts_research.ledger import canonical
        revs,routes,commits,plan=self.saved_plan_fixture()
        p0,p1,p2,p3,goal=revs
        # A local coherent rewrite is not external authenticity. The path
        # still derives even with a fictitious outside parent, but the actual
        # authenticated endpoint parent order must reject before progress.
        record=plan.record()
        record['parents'][p3].append('a'*40)
        raw=canonical(record)
        with sqlite3.connect(PublicPlan(self.path).path) as db:
            db.execute("UPDATE plan SET body=?,digest=?",(raw,digest(raw)))
        self.assertEqual(PublicPlan(self.path).load().path,plan.path)
        gh=Fake(FakeCache(self.f.repo,None),routes)
        src=CompareSource(gh,anchor_store=self.store);src.allow_main(goal)
        with self.assertRaisesRegex(ConfigError,'planned endpoint parent order'):src.snapshot(goal)
        self.assertTrue(src.failed);self.assertEqual(self.store.slots(),{'main':p0})
        self.assertEqual(self.store.load_progress(p0).snapshot.revision,p2)
        self.assertIn('git/commits/'+p3,gh.calls)

    def test_original_capped_metadata_mismatch_refuses_reuse(self):
        revs,routes,commits,plan=self.saved_plan_fixture()
        p0,p1,p2,p3,goal=revs
        # Fresh local anchor without progress (e.g. a metadata-only planning
        # interruption). The original immutable compare pair must agree.
        other=PublicAnchors(self.path.with_name('other.sqlite'))
        other.save('main',self.one)
        store=PublicPlan(other.path);store.save(plan,expected=None)
        changed=copy.deepcopy(routes[route(p0,goal)])
        changed['files'][0]['sha']='a'*40 if changed['files'][0]['sha']!='a'*40 else 'b'*40
        routes[route(p0,goal)]=changed
        gh=Fake(FakeCache(self.f.repo,None),routes)
        src=CompareSource(gh,anchor_store=other);src.allow_main(goal)
        with self.assertRaisesRegex(ConfigError,'retained comparison metadata'):src.snapshot(goal)
        self.assertTrue(src.failed);self.assertEqual(gh.calls,[route(p0,goal)])
        self.assertEqual(other.slots(),{'main':p0});self.assertIsNone(other.load_progress(p0))

    def test_coherently_rehashed_fabricated_pivot_refuses_without_fallback(self):
        from lts_research.ledger import canonical
        revs,routes,commits,plan=self.saved_plan_fixture()
        p0,p1,p2,p3,goal=revs;fake='f'*40
        record=plan.record()
        record['parents'].pop(p3)
        record['parents'][fake]=[p2]
        record['parents'][goal]=[fake]
        record['path']=[p0,p1,p2,fake,goal]
        raw=canonical(record)
        with sqlite3.connect(PublicPlan(self.path).path) as db:
            db.execute("UPDATE plan SET body=?,digest=?",(raw,digest(raw)))
        self.assertEqual(PublicPlan(self.path).load().path,tuple(record['path']))
        # Even coherent local fabrication is not evidence of a remote commit.
        # The fixed upstream connector must refuse the fabricated exact pair.
        routes[route(p2,fake)]=ConfigError('Connector refused fabricated pivot')
        gh=Fake(FakeCache(self.f.repo,None),routes)
        src=CompareSource(gh,anchor_store=self.store);src.allow_main(goal)
        with self.assertRaisesRegex(ConfigError,'fabricated pivot'):src.snapshot(goal)
        self.assertTrue(src.failed)
        self.assertEqual(gh.calls,[route(p0,p2),route(p2,goal),route(p2,fake)])
        self.assertEqual(self.store.slots(),{'main':p0})
        self.assertEqual(self.store.load_progress(p0).snapshot.revision,p2)
        self.assertIsNone(self.store.load(fake))
        with self.assertRaises(ConfigError):src.snapshot(goal)
        self.assertEqual(len(gh.calls),3)


if __name__=='__main__': unittest.main()
