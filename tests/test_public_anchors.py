"""Durable public anchors, bounded readback and safe exact selection, offline."""
import copy, pathlib, sqlite3, unittest, zlib, hashlib
from unittest.mock import patch
from lts_research.config import ConfigError
from lts_research.public_anchors import PublicAnchors, bounded_unpack, digest
from lts_research.source_reconstruction import reconstruct, reconstruct_next, git_hash
from lts_research.connector_source import CompareSource
import test_source_reconstruction as fixtures
from test_connector_source import Fake,FakeCache,compared,route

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
        from lts_research.source_reconstruction import VerifiedTree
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

if __name__=='__main__': unittest.main()
