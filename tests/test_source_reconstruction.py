"""Synthetic local Git objects only; no network or real signature claim."""
import copy, pathlib, subprocess, tempfile, unittest
from lts_research.lts.git_tree import API, Refusal, baseline, oid, reconstruct_next, git_hash, verified_update

class Test(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.repo=pathlib.Path(self.tmp.name)/'public.git'
        subprocess.run(['git','init','--bare','--template=',str(self.repo)],check=True,capture_output=True)
        self.a=self.hash('blob',b'original'); self.b=self.hash('blob',b'updated'); self.c=self.hash('blob',b'added'); self.symlink=self.hash('blob',b'target')
        subtree=self.tree([('100644','blob',self.a,'proof.lean')])
        self.oldroot=self.tree([('040000','tree',subtree,'nested'),('100755','blob',self.a,'exec'),('120000','blob',self.symlink,'link')])
        self.old=self.hash('commit',(f'tree {self.oldroot}\nauthor Fixture <fixture@local> 1 +0000\ncommitter Fixture <fixture@local> 1 +0000\n\nold').encode())
        self.newroot=self.tree([('040000','tree',self.tree([('100644','blob',self.c,'new.lean')]),'nested'),('100755','blob',self.b,'exec'),('120000','blob',self.symlink,'link')])
        self.new,self.commit=self.signed_fixture(self.newroot)
        self.compare={'url':API+f'/compare/{self.old}...{self.new}','status':'ahead','ahead_by':1,'behind_by':0,'total_commits':1,'base_commit':{'sha':self.old},'merge_base_commit':{'sha':self.old},'files':[{'filename':'nested/proof.lean','status':'removed','sha':self.a},{'filename':'nested/new.lean','status':'added','sha':self.c},{'filename':'exec','status':'modified','sha':self.b}]}
        self.oldobjects=self.object_names()
    def object_names(self): return sorted(str(p.relative_to(self.repo)) for p in self.repo.rglob('*') if p.is_file())
    def git(self,*args,input=None): return subprocess.check_output(['git','--git-dir',str(self.repo),*args],input=input).decode().strip()
    def hash(self,kind,data): return self.git('hash-object','-w','-t',kind,'--stdin',input=data)
    def tree(self,rows): return self.git('mktree',input=''.join(f'{mode} {kind} {oid}\t{name}\n' for mode,kind,oid,name in rows).encode())
    def signed_fixture(self,root):
        message='synthetic fixture, not a verified real signature'; payload=f'tree {root}\nparent {self.old}\nauthor Fixture <fixture@local> 2 +0000\ncommitter Fixture <fixture@local> 2 +0000\n\n{message}'
        signature='-----BEGIN PGP SIGNATURE-----\n\nSYNTHETIC-TEST-DATA\n-----END PGP SIGNATURE-----\n'; head,_,body=payload.partition('\n\n')
        raw=(head+'\ngpgsig '+signature.replace('\n','\n ')+'\n\n'+body).encode(); revision=git_hash(b'commit',raw)
        # Fixture deliberately NOT stored in local Git: helper must not fetch/write it.
        return revision,{'sha':revision,'tree':{'sha':root},'parents':[{'sha':self.old}],'message':message,'verification':{'verified':True,'reason':'valid','payload':payload,'signature':signature}}
    def verify(self,comp=None,commit=None,new=None): return reconstruct(self.repo,self.old,new or self.new,comp if comp is not None else self.compare,commit if commit is not None else self.commit)
    def test_exact_happy_path(self):
        out=self.verify(); self.assertEqual(out.root,self.newroot); self.assertEqual(out.regular_blobs(),{'nested/new.lean':self.c,'exec':self.b}); self.assertEqual(git_hash(b'commit',out.commit_object),self.new); self.assertEqual(self.object_names(),self.oldobjects)
    def test_missing_item(self):
        c=copy.deepcopy(self.compare); c['files'].pop(); self.assertRaises(Refusal,self.verify,c)
    def test_truncated_boundary(self):
        c=copy.deepcopy(self.compare); c['files']*=100; self.assertRaises(Refusal,self.verify,c)
    def test_malformed_file_changes_refuse_without_writing(self):
        cases = (
            ("wrong blob", lambda c: c["files"][1].update(sha=self.b)),
            ("rename", lambda c: c["files"][1].update(status="renamed", previous_filename="nested/old")),
            ("duplicate", lambda c: c["files"].extend(c["files"][:1])),
            ("path traversal", lambda c: c["files"][1].update(filename="nested/../new.lean")),
            ("modified symlink", lambda c: c["files"].append(dict(filename="link", status="modified", sha=self.b))),
        )
        for name, mutate in cases:
            with self.subTest(case=name):
                changes = copy.deepcopy(self.compare)
                mutate(changes)
                self.assertRaises(Refusal, self.verify, changes)
                self.assertEqual(self.object_names(), self.oldobjects)
    def test_unsupported_mode_change(self):
        r=self.tree([('040000','tree',self.tree([('100644','blob',self.c,'new.lean')]),'nested'),('100644','blob',self.b,'exec'),('120000','blob',self.symlink,'link')]); n,k=self.signed_fixture(r); c=copy.deepcopy(self.compare); c['url']=API+f'/compare/{self.old}...{n}'; self.assertRaises(Refusal,self.verify,c,k,n)
    def test_bad_signed_payload(self):
        k=copy.deepcopy(self.commit); k['verification']['signature']=k['verification']['signature'].replace('TEST','FAKE'); self.assertRaises(Refusal,self.verify,self.compare,k)
    def test_unsigned(self):
        k=copy.deepcopy(self.commit); k['verification']['verified']=False; self.assertRaises(Refusal,self.verify,self.compare,k)
    def test_wrong_compare_pair(self):
        c=copy.deepcopy(self.compare); c['url']=API+f'/compare/{self.old}...{self.old}'; self.assertRaises(Refusal,self.verify,c)
    def test_divergent_compare(self):
        c=copy.deepcopy(self.compare); c['behind_by']=1; self.assertRaises(Refusal,self.verify,c)
    def test_wrong_new_root(self):
        k=copy.deepcopy(self.commit); k['tree']['sha']=self.oldroot; self.assertRaises(Refusal,self.verify,self.compare,k)
    def test_chain(self):
        prior=self.verify(); before=prior.regular_blobs(); old=self.old; self.old=self.new
        r=self.tree([('040000','tree',self.tree([('100644','blob',self.c,'new.lean')]),'nested'),('100755','blob',self.a,'exec'),('120000','blob',self.symlink,'link')]); n,k=self.signed_fixture(r); self.old=old
        comp={'url':API+f'/compare/{self.new}...{n}','status':'ahead','ahead_by':1,'behind_by':0,'total_commits':1,'base_commit':{'sha':self.new},'merge_base_commit':{'sha':self.new},'files':[{'filename':'exec','status':'modified','sha':self.a}]}
        verified=reconstruct_next(prior,n,comp,k); self.assertEqual(verified.root,r); self.assertEqual(verified.regular_blobs()['exec'],self.a); self.assertEqual(prior.regular_blobs(),before)
        del comp['files'][:]; self.assertRaises(Refusal,reconstruct_next,prior,n,comp,k)
    def test_chain_refuses_prior_tamper(self):
        prior=self.verify(); prior.entries[b'exec']=(b'100755',self.a); self.assertRaises(Refusal,reconstruct_next,prior,self.old,{}, {})

if __name__=='__main__': unittest.main()


def reconstruct(repo, old, new, compare, new_commit):
    if oid(old) == oid(new):
        raise Refusal("Expected distinct revisions")
    node, _ = baseline(repo, old)
    return verified_update(node, old, new, compare, new_commit)
