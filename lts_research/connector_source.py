"""Bounded exact-tree compare acquisition. Explicit connector route, no fallback."""
from .config import ConfigError, check
from .screen import sha
from .source_reconstruction import (API, Refusal, VerifiedTree, authenticated_commit,
    baseline, reconstruct_next, tree_root, git_hash, git, oid)
from .source_cache import SourceCache
from urllib.parse import urlsplit
from pathlib import Path
import sqlite3
import subprocess

MAX_READS=18
MAX_DEPTH=7
MAX_SNAPSHOTS=3

class AnchorTooNew(ConfigError):
    pass

class ScopeDisqualified(ConfigError):
    """Exact evidence, but changed paths make this scope unsuitable."""


def compare_metadata(row,old,new,*,files=True,allow_behind=False):
    url=urlsplit(row.get('url',''))
    check(url.scheme=='https' and url.netloc=='api.github.com' and url.path==f'/repos/lefttosolve2/open-math-agents/compare/{old}...{new}' and not url.fragment,
          'Compare response does not bind the exact SHA pair.')
    ahead=row.get('ahead_by')
    if allow_behind and row.get('status')=='behind':
        check(row.get('base_commit',{}).get('sha')==old and row.get('merge_base_commit',{}).get('sha')==new
              and ahead==0 and type(row.get('behind_by'))is int and row['behind_by']>0
              and row.get('total_commits')==0 and row.get('commits')==[], 'Incomplete behind-anchor metadata.')
        raise AnchorTooNew('Exact authenticated anchor is newer than requested pin.')
    check(row.get('status')=='ahead' and row.get('behind_by')==0 and row.get('base_commit',{}).get('sha')==old
          and row.get('merge_base_commit',{}).get('sha')==old and type(ahead)is int and ahead>0 and row.get('total_commits')==ahead,
          'Incomplete or divergent exact comparison.')
    if files:
        rows=row.get('files')
        check(isinstance(rows,list) and 0<=len(rows)<=300 and all(isinstance(f,dict) and isinstance(f.get('filename'),str) for f in rows)
              and len({f['filename'] for f in rows})==len(rows),'Missing or malformed comparison paths.')
    commits=row.get('commits')
    check(isinstance(commits,list) and len(commits)==1 and isinstance(commits[0],dict),'Incomplete bounded commit page.')
    sha(commits[0].get('sha'))
    return ahead


class CompareSource:
    def __init__(self, github, *, baseline_repo=None, baseline_revision=None, limit=MAX_READS, anchor_store=None):
        self.github=github
        self.cache=github.source_cache
        self.initial=baseline_revision or self.cache.ref()
        self.repo=Path(baseline_repo or self.cache.path)
        self.anchor_store=anchor_store
        stored=anchor_store.slots() if anchor_store is not None else {}
        check(self.initial is not None or stored, 'No complete local public tree anchor. Choose another route in a new authorized run.')
        self.initial=sha(self.initial) if self.initial is not None else None
        self.limit=limit; self.reads=0; self.failed=False; self.memo={}; self.compares={}
        self.authorized=set(); self.main_pins=set(); self.latest_main=None
        self.persisted={}; self.regular_maps={}; self.mode_maps={}

    def allow_main(self,rev):
        rev=sha(rev); self.authorized.add(rev); self.main_pins.add(rev); self.latest_main=rev

    def require_untainted(self):
        check(not self.failed,'Connector evidence acquisition stopped. No alternate route or staging.')

    def guard(self,operation,*args,**kwargs):
        from .scope import Refresh
        self.require_untainted()
        try: return operation(*args,**kwargs)
        except (ScopeDisqualified,Refresh,AnchorTooNew):
            # Scope incompatibility is not a transport or integrity failure.
            # A Refresh wrapping a prior terminal failure cannot clear it.
            raise
        except (ConfigError, OSError, KeyError, TypeError, ValueError, AttributeError, RecursionError, subprocess.SubprocessError, sqlite3.Error) as exc:
            self.failed=True
            if isinstance(exc,ConfigError): raise
            raise ConfigError('Invalid connector evidence. No alternate route or staging.') from exc

    def read(self,path):
        def bounded():
            check(self.reads<self.limit,'Exact compare acquisition budget exhausted.')
            self.reads+=1
            return self.github.read(path)
        return self.guard(bounded)

    def compare(self,old,new,page=1,*,allow_behind=False):
        key=(old,new,page)
        if key in self.compares: return self.compares[key]
        result=self.read(f'compare/{old}...{new}?per_page=1&page={page}')
        compare_metadata(result,old,new,files=page==1,allow_behind=allow_behind)
        self.compares[key]=result
        return result

    def _anchor(self,rev,repo):
        try:
            node,root=baseline(repo,rev)
            obj=git(repo,'cat-file','commit',rev)
            check(git_hash(b'commit',obj)==rev,'Local public commit differs.')
            return VerifiedTree(rev,rev,root,node,obj)
        except Refusal as exc: raise ConfigError(str(exc)) from exc

    def _remember(self,result):
        # Bound process memory. Preserve the original locally recoverable anchor;
        # evict old intermediate in-process trees, never change the pinned cache.
        self.memo[result.revision]=result
        while len(self.memo)>MAX_SNAPSHOTS:
            evicted=next(iter(self.memo)); del self.memo[evicted]
            self.regular_maps.pop(evicted,None); self.mode_maps.pop(evicted,None)
        return result

    def _chain(self,prior,new,depth=0):
        check(depth<=MAX_DEPTH,'Bounded exact compare chain exhausted.')
        if prior.revision==new: return prior
        old=prior.revision; comparison=self.compare(old,new)
        count=len(comparison['files'])
        if count==300:
            ahead=comparison['ahead_by']; check(ahead>1,'Single commit reaches compare cap; no exact reconstruction.')
            page=max(1,ahead//2)
            pivot=sha(self.compare(old,new,page)['commits'][0]['sha'])
            check(pivot not in (old,new),'No interior authenticated comparison pivot.')
            # Both recursive comparisons must independently establish ancestry.
            first=self._chain(prior,pivot,depth+1)
            return self._chain(first,new,depth+1)
        commit=self.read('git/commits/'+new)
        try:
            # Empty forward diff is valid only if exact authenticated new root is
            # unchanged; no compare assumptions. Same commit format requirements.
            if count==0:
                root,obj=authenticated_commit(commit,new)
                check(root==prior.root and tree_root(prior.entries)==root,'Empty comparison changed tree.')
                result=VerifiedTree(old,new,root,prior.entries,obj)
            else: result=reconstruct_next(prior,new,comparison,commit)
        except Refusal as exc: raise ConfigError(str(exc)) from exc
        return self._remember(result)

    def _persist(self,slot,result,expected):
        if self.anchor_store is not None and self.persisted.get(slot)!=result.revision:
            self.anchor_store.save(slot,result,expected_current=expected)
            self.persisted[slot]=result.revision
        return result

    def _load(self,rev,stored):
        if rev in self.memo: return self.memo[rev]
        if rev in stored.values():
            result=self.anchor_store.load(rev)
            check(result is not None,'Stored public anchor disappeared.')
            return self._remember(result)
        if rev in (self.initial,self.cache.comparison_ref()):
            return self._remember(self._anchor(rev,self.repo))
        return None

    def snapshot(self,rev):
        return self.guard(self._snapshot,rev)

    def _snapshot(self,rev):
        rev=sha(rev)
        check(not self.failed and rev in self.authorized,'Revision not authorized by live main or exact comparison.')
        if rev in self.memo:
            result=self.memo[rev]
            if rev==self.latest_main and self.persisted.get('main')!=rev:
                expected=self.anchor_store.slots().get('main') if self.anchor_store is not None else None
                self._persist('main',result,expected)
            return result
        stored=self.anchor_store.slots() if self.anchor_store is not None else {}
        result=self._load(rev,stored)
        if result is None:
            # Deterministic bounded selection. A successful authenticated
            # 'behind' relation can exclude a too-new anchor. Any remote
            # refusal, malformed response or hash mismatch aborts immediately.
            # Original public Git cache anchors are never overwritten.
            candidates=list(dict.fromkeys(x for x in (stored.get('main'),stored.get('previous'),stored.get('wiki'),self.initial,self.cache.comparison_ref()) if x is not None))
            for candidate in candidates:
                prior=self._load(candidate,stored)
                check(prior is not None,'Missing selected public anchor.')
                try: self.compare(prior.revision,rev,allow_behind=True)
                except AnchorTooNew: continue
                result=self._chain(prior,rev)
                break
            check(result is not None,'Requested Wiki/source pin predates all valid retained anchors.')
        if rev==self.latest_main: self._persist('main',result,stored.get('main'))
        return result

    def _regular_map(self,rev):
        snapshot=self.snapshot(rev)
        if rev not in self.regular_maps: self.regular_maps[rev]=snapshot.regular_blobs()
        return self.regular_maps[rev]

    def regular(self,rev):
        # Callers that receive the whole tree cannot mutate our verified map.
        return self._regular_map(rev).copy()

    def blob(self,rev,path): return self._regular_map(rev).get(path)

    def mode_tree(self,rev):
        snapshot=self.snapshot(rev)
        if rev not in self.mode_maps:
            def walk(node,prefix=b''):
                for n,c in node.items():
                    p=prefix+n
                    if isinstance(c,dict): yield from walk(c,p+b'/')
                    else: yield p.decode('utf-8'),(c[0].decode('ascii'),'commit' if c[0]==b'160000' else 'blob',c[1])
            self.mode_maps[rev]=dict(walk(snapshot.entries))
        return self.mode_maps[rev].copy()

    def changed(self,old,new):
        return self.guard(self._changed,old,new)

    def _changed(self,old,new):
        old,new=sha(old),sha(new)
        # Only caller's existing authorized Wiki/current comparison route may
        # invoke this after main has been pinned. Require exact forward relation.
        check(new in self.authorized or old in self.authorized,'Neither comparison endpoint was authorized.')
        expected_wiki=self.anchor_store.slots().get('wiki') if self.anchor_store is not None else None
        self.compare(old,new)
        self.authorized.update((old,new))
        before,after=self.mode_tree(old),self.mode_tree(new)
        wiki=new if new not in self.main_pins else old if old not in self.main_pins else None
        if wiki is not None: self._persist('wiki',self.snapshot(wiki),expected_wiki)
        changes={p for p in before.keys()|after.keys() if before.get(p)!=after.get(p)}
        rows=[]
        for p in changes:
            a,b=before.get(p),after.get(p)
            if not (all(r is None or r[:2] in (('100644','blob'),('100755','blob')) for r in (a,b))
                    and (a is None or b is None or a[:2]==b[:2])):
                raise ScopeDisqualified('Nonregular or mode-changing comparison path.')
            rows.append(dict(filename=p,status='removed' if b is None else ('added' if a is None else 'modified')))
        return rows
