"""Bounded exact-tree compare acquisition. Explicit connector route, no fallback."""
from lts_research.config import ConfigError, check
from lts_research.lts.screen import sha
from lts_research.lts.source_reconstruction import (API, Refusal, VerifiedTree, authenticated_commit,
    baseline, reconstruct_next, tree_root, git_hash, git, oid)
from lts_research.lts.source_cache import SourceCache
from lts_research.ledger import canonical, digest
from lts_research.lts.public_compare_plan import PublicPlan, build as build_plan
from urllib.parse import urlsplit
from collections import deque
import re
from pathlib import Path
import sqlite3
import subprocess

MAX_READS=18
MAX_DEPTH=7
MAX_SNAPSHOTS=3
PLAN_PAGE_SIZE=100
MAX_PLAN_PARENTS=32

class AnchorTooNew(ConfigError):
    pass

class ScopeDisqualified(ConfigError):
    """Exact evidence, but changed paths make this scope unsuitable."""


def _metadata(ok, predicate):
    # Static predicate labels only: never echo connector response data.
    check(ok, 'Invalid exact comparison metadata: '+predicate+'.')


def _is_sha(value):
    return isinstance(value,str) and re.fullmatch('[0-9a-f]{40}',value) is not None


def compare_metadata(row,old,new,*,files=True,allow_behind=False,
                     page_size=1,page=1,expected_ahead=None):
    _metadata(isinstance(row,dict),'response object')
    raw_url=row.get('url')
    _metadata(isinstance(raw_url,str),'URL type')
    try: url=urlsplit(raw_url)
    except ValueError: raise ConfigError('Invalid exact comparison metadata: URL syntax.') from None
    _metadata(url.scheme=='https' and url.netloc=='api.github.com'
              and url.path==f'/repos/lefttosolve2/open-math-agents/compare/{old}...{new}'
              and not url.fragment,'exact SHA pair URL')
    base,merge=row.get('base_commit'),row.get('merge_base_commit')
    _metadata(isinstance(base,dict) and base.get('sha')==old,'base commit')
    _metadata(isinstance(merge,dict),'merge base object')
    ahead,behind,total=row.get('ahead_by'),row.get('behind_by'),row.get('total_commits')
    _metadata(type(ahead)is int,'ahead_by type')
    _metadata(type(behind)is int,'behind_by type')
    _metadata(type(total)is int,'total_commits type')
    if allow_behind and row.get('status')=='behind':
        _metadata(merge.get('sha')==new,'behind merge base')
        _metadata(ahead==0 and behind>0 and total==0,'behind counts')
        _metadata(row.get('commits')==[],'behind commits')
        raise AnchorTooNew('Exact authenticated anchor is newer than requested pin.')
    _metadata(row.get('status')=='ahead','forward status')
    _metadata(behind==0,'behind_by zero')
    _metadata(merge.get('sha')==old,'forward merge base')
    _metadata(ahead>0,'ahead_by positive')
    _metadata(total==ahead,'total_commits equals ahead_by')
    if expected_ahead is not None:
        _metadata(ahead==expected_ahead,'consistent ahead_by across pages')
    if files:
        rows=row.get('files')
        _metadata(isinstance(rows,list) and 0<=len(rows)<=300
                  and all(isinstance(f,dict) and isinstance(f.get('filename'),str) for f in rows),
                  'comparison paths shape')
        _metadata(len({f['filename'] for f in rows})==len(rows),'unique comparison paths')
    commits=row.get('commits')
    expected=min(page_size,ahead-(page-1)*page_size)
    _metadata(expected>0 and isinstance(commits,list) and len(commits)==expected,
              'exact commit page length')
    _metadata(all(isinstance(c,dict) and _is_sha(c.get('sha')) for c in commits),
              'commit page SHA')
    return ahead


def ordered_parents(row):
    parents=row.get('parents')
    _metadata(isinstance(parents,list) and len(parents)<=MAX_PLAN_PARENTS
              and all(isinstance(p,dict) and _is_sha(p.get('sha')) for p in parents),
              'ordered parent SHA array')
    result=tuple(p['sha'] for p in parents)
    _metadata(len(set(result))==len(result),'unique parent SHAs')
    return result


def capped_path_metadata(rows):
    """Compare only stable change metadata, never optional patch bodies."""
    _metadata(isinstance(rows,list) and len(rows)==300,'capped path count')
    normalized=[]
    for row in rows:
        _metadata(isinstance(row,dict) and isinstance(row.get('filename'),str)
                  and bool(row.get('filename')),'capped path filename')
        _metadata(isinstance(row.get('status'),str) and bool(row.get('status'))
                  and _is_sha(row.get('sha')),'capped path status/SHA')
        previous=row.get('previous_filename')
        _metadata('previous_filename' not in row or
                  (isinstance(previous,str) and bool(previous)),
                  'capped previous filename')
        normalized.append((row['filename'],row['status'],row['sha'],previous))
    _metadata(len({row[0] for row in normalized})==len(normalized),'unique capped paths')
    return sorted(normalized)


def ancestor_path(old,new,parents):
    """A longest explicit parent path, not a chronological-list midpoint.

    Outside parents are historical boundaries of the exact ahead set. Never
    traverse them or infer ancestry from them. Only an explicit edge to old
    can start a usable path. All selected segments still require independent
    authenticated forward comparisons and exact root reconstruction.
    """
    _metadata(old not in parents,'old absent from ahead set')
    _metadata(new in parents,'new present in ahead set')
    # Every listed commit must be an ancestor of new in the returned graph.
    reached=set()
    pending=[new]
    while pending:
        current=pending.pop()
        if current in reached: continue
        reached.add(current)
        pending.extend(p for p in parents[current] if p in parents and p not in reached)
    _metadata(len(reached)==len(parents),'all commits reachable backward from new')
    # Kahn traversal checks cycles and computes the longest path from old.
    # Ties retain the first in the ordered parent list, not page chronology.
    children={c:[] for c in parents}
    indegree={c:0 for c in parents}
    for c,ps in parents.items():
        for p in ps:
            if p in parents:
                children[p].append(c); indegree[c]+=1
    ready=deque(sorted(c for c,n in indegree.items() if not n))
    lengths={old:0}; previous={}; visited=0
    while ready:
        c=ready.popleft(); visited+=1
        eligible=[p for p in parents[c] if p in lengths]
        if eligible:
            p=max(eligible,key=lengths.__getitem__)
            lengths[c]=lengths[p]+1; previous[c]=p
        for child in children[c]:
            indegree[child]-=1
            if not indegree[child]: ready.append(child)
    _metadata(visited==len(parents),'acyclic parent graph')
    _metadata(new in previous,'explicit old-to-new parent path')
    path=[new]
    while path[-1]!=old: path.append(previous[path[-1]])
    return tuple(reversed(path))


class CompareSource:
    def __init__(self, github, *, baseline_repo=None, baseline_revision=None, limit=MAX_READS, anchor_store=None):
        self.github=github
        self.cache=github.source_cache
        self.initial=baseline_revision or self.cache.ref()
        self.repo=Path(baseline_repo or self.cache.path)
        self.anchor_store=anchor_store
        self.plan_store=PublicPlan(anchor_store.path) if anchor_store is not None else None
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
        from lts_research.lts.scope import Refresh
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

    def _plan(self,old,new,comparison):
        ahead=comparison['ahead_by']
        check(ahead>1,'Single commit reaches compare cap; no exact reconstruction.')
        pages=(ahead+PLAN_PAGE_SIZE-1)//PLAN_PAGE_SIZE
        # At least two segment compares and two authenticated commit reads
        # must remain even if each segment is immediately below the cap.
        check(self.limit-self.reads>=pages+4,'Exact compare plan exceeds remaining read budget.')
        original_paths=capped_path_metadata(comparison['files'])
        parents={}
        for page in range(1,pages+1):
            result=self.read(f'compare/{old}...{new}?per_page={PLAN_PAGE_SIZE}&page={page}')
            compare_metadata(result,old,new,files=page==1,page_size=PLAN_PAGE_SIZE,
                             page=page,expected_ahead=ahead)
            if page==1:
                _metadata(capped_path_metadata(result['files'])==original_paths,
                          'consistent capped path metadata across page sizes')
                _metadata(result['commits'][0]['sha']==comparison['commits'][0]['sha'],
                          'consistent first commit across page sizes')
            for row in result['commits']:
                revision=row['sha']
                _metadata(revision not in parents,'unique ahead commit SHAs')
                parents[revision]=ordered_parents(row)
        _metadata(len(parents)==ahead,'complete ahead commit count')
        path=ancestor_path(old,new,parents)
        return path,parents

    def _suffix(self,plan,base,old,new,comparison):
        # A cached plan is only a pivot hint. It never supplies a source
        # revision, compare result or exact commit/root. All selected segments
        # still receive independent current connector evidence.
        if plan is None or plan.base!=base or plan.goal!=new or old not in plan.path:
            return None
        suffix=plan.path[plan.path.index(old):]
        _metadata(len(suffix)>=2 and comparison['ahead_by']>=len(suffix)-1,
                  'retained historical plan suffix')
        if old==plan.start:
            _metadata(comparison['ahead_by']==len(plan.parents)
                      and comparison['commits'][0]['sha']==plan.first
                      and digest(canonical(capped_path_metadata(comparison['files'])))==plan.capped_digest,
                      'retained comparison metadata matches original capped pair')
        return suffix,plan.parents

    def _plan_and_save(self,old,new,comparison,progress):
        path,parents=self._plan(old,new,comparison)
        if progress is not None:
            # Only the explicit live-main acquisition from retained official
            # main can write the singleton historical plan. Unchanged anchor
            # CAS, no arbitrary-Wiki or scope plan.
            check(self.anchor_store.slots().get('main')==progress['base'],
                  'Public anchor changed before historical plan save.')
            plan=build_plan(progress['base'],old,new,comparison['commits'][0]['sha'],
                            digest(canonical(capped_path_metadata(comparison['files']))),path,parents)
            self.plan_store.save(plan,expected=progress['plan'].identity if progress['plan'] else None)
            progress['plan']=plan
        return path,parents

    def _main_chain(self,prior,new,progress):
        # If live main moved forward, finish an existing historical suffix as
        # a waypoint only after *fresh* authenticated old-goal -> new ancestry.
        # Prior -> new was already authenticated by the caller. No source
        # promotion, no fallback on divergence/refusal, same read/depth budget.
        plan=progress['plan'] if progress is not None else None
        if (plan is not None and plan.base==progress['base'] and plan.goal!=new
                and prior.revision in plan.path and prior.revision!=plan.goal):
            try:self.compare(plan.goal,new,allow_behind=True)
            except AnchorTooNew:
                # Proven behind relation alone excludes a now-too-new plan.
                pass
            else:
                comparison=self.compare(prior.revision,plan.goal)
                if prior.revision==plan.start:
                    _metadata(len(comparison['files'])==300,'retained original capped pair remains capped')
                # Use cached metadata only when a capped split is actually
                # needed. A direct verified segment remains a normal compare.
                if len(comparison['files'])==300:
                    suffix=self._suffix(plan,progress['base'],prior.revision,plan.goal,comparison)
                    check(suffix is not None,'Missing retained historical suffix.')
                    path,parents=suffix
                else:
                    path=plan.path[plan.path.index(prior.revision):]
                    parents=plan.parents
                first=self._chain(prior,plan.goal,path=path,parents=parents,progress=progress)
                return self._chain(first,new,progress=progress)
        return self._chain(prior,new,progress=progress)

    def _chain(self,prior,new,depth=0,*,path=None,parents=None,progress=None):
        check(depth<=MAX_DEPTH,'Bounded exact compare chain exhausted.')
        if prior.revision==new: return prior
        old=prior.revision; comparison=self.compare(old,new)
        if path is not None:
            _metadata(path[0]==old and path[-1]==new,'planned segment endpoints')
            _metadata(comparison['ahead_by']>=len(path)-1,'planned segment ahead_by')
        count=len(comparison['files'])
        retained_plan=progress['plan'] if progress is not None else None
        if (retained_plan is not None and retained_plan.base==progress['base']
                and retained_plan.start==old and retained_plan.goal==new):
            _metadata(count==300,'retained original capped pair remains capped')
            self._suffix(retained_plan,progress['base'],old,new,comparison)
        if count==300:
            check(comparison['ahead_by']>1,'Single commit reaches compare cap; no exact reconstruction.')
            if path is None:
                retained=(self._suffix(progress['plan'],progress['base'],old,new,comparison)
                          if progress is not None else None)
                path,parents=retained or self._plan_and_save(old,new,comparison,progress)
            check(len(path)>2,'Adjacent parent segment reaches compare cap; no exact reconstruction.')
            check(depth<MAX_DEPTH,'Bounded exact compare chain exhausted.')
            check(self.limit-self.reads>=4,'Exact compare split exceeds remaining read budget.')
            pivot_index=len(path)//2
            pivot=path[pivot_index]
            first=self._chain(prior,pivot,depth+1,path=path[:pivot_index+1],parents=parents,progress=progress)
            return self._chain(first,new,depth+1,path=path[pivot_index:],parents=parents,progress=progress)
        commit=self.read('git/commits/'+new)
        if parents is not None:
            _metadata(ordered_parents(commit)==parents[new],'planned endpoint parent order')
        try:
            # Empty forward diff is valid only if exact authenticated new root is
            # unchanged; no compare assumptions. Same commit format requirements.
            if count==0:
                root,obj=authenticated_commit(commit,new)
                check(root==prior.root and tree_root(prior.entries)==root,'Empty comparison changed tree.')
                result=VerifiedTree(old,new,root,prior.entries,obj)
            else: result=reconstruct_next(prior,new,comparison,commit)
        except Refusal as exc: raise ConfigError(str(exc)) from exc
        # Save only a verified internal segment on an explicit authenticated
        # ancestor path towards the fresh live main. This never authorizes
        # the intermediate as a current source/Wiki pin.
        if progress is not None and parents is not None and path is not None and new!=progress["goal"]:
            progress["expected"]=self.anchor_store.save_progress(progress["base"],progress["goal"],result,
                                                                expected=progress["expected"])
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
        plan=(self.plan_store.load() if rev==self.latest_main and self.plan_store is not None and stored.get('main') else None)
        progress=(self.anchor_store.load_progress(stored['main'])
                  if rev==self.latest_main and self.anchor_store is not None and stored.get('main') else None)
        result=self._load(rev,stored)
        if result is None:
            # Deterministic bounded selection. A successful authenticated
            # 'behind' relation can exclude a too-new anchor. Any remote
            # refusal, malformed response or hash mismatch aborts immediately.
            # Original public Git cache anchors are never overwritten.
            # Progress exists only outside official slots. Verify the stored
            # exact snapshot and its retained-main ancestry afresh before a
            # subsequent main attempt. Never use it to acquire a Wiki pin.
            if progress is not None and progress.snapshot.revision!=rev:
                check(self._load(progress.base,stored) is not None,
                      "Missing exact retained main for historical progress.")
                # This additional read is counted in the unchanged limit.
                self.compare(progress.base,progress.snapshot.revision)
                try: self.compare(progress.snapshot.revision,rev,allow_behind=True)
                except AnchorTooNew: pass
                else:
                    result=self._main_chain(progress.snapshot,rev,progress=dict(
                        base=progress.base,goal=rev,expected=progress.identity,plan=plan))
            candidates=list(dict.fromkeys(x for x in (stored.get('main'),stored.get('previous'),stored.get('wiki'),self.initial,self.cache.comparison_ref()) if x is not None))
            for candidate in candidates if result is None else ():
                prior=self._load(candidate,stored)
                check(prior is not None,'Missing selected public anchor.')
                try: self.compare(prior.revision,rev,allow_behind=True)
                except AnchorTooNew: continue
                checkpoint=(dict(base=stored['main'],goal=rev,expected=None,plan=plan)
                    if rev==self.latest_main and candidate==stored.get('main')
                    and self.anchor_store is not None and progress is None else None)
                result=self._main_chain(prior,rev,progress=checkpoint)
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
