"""Offline prototype: prove a reconstructed public Git source tree against exact connector pin.
No remote operations, ref updates, object writes, or fallback. Inputs must have already
been obtained by the authorized coordinator, after its cooldown and source checks.
No proof/PR/eligibility decision is made here.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import product
import hashlib
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

UPSTREAM = 'lefttosolve2/open-math-agents'
API = 'https://api.github.com/repos/' + UPSTREAM
REGULAR = {b'100644', b'100755'}
MAX_ENTRIES=500_000
MAX_DEPTH=64
VALID = {b'100644':b'blob', b'100755':b'blob', b'120000':b'blob', b'160000':b'commit', b'040000':b'tree'}

class Refusal(ValueError): pass

def require(condition, reason):
    if not condition: raise Refusal(reason)

def oid(value):
    require(isinstance(value,str) and re.fullmatch('[0-9a-f]{40}',value) is not None,'Invalid object ID')
    return value

def git_hash(kind,payload):
    return hashlib.sha1(kind+b' '+str(len(payload)).encode('ascii')+b'\0'+payload).hexdigest()

def components(text):
    require(isinstance(text,bytes) and 0<len(text)<=4096 and b'\0' not in text and b'\\' not in text,'Invalid path')
    try: text.decode('utf-8')
    except UnicodeError as exc: raise Refusal('Non-UTF8 path') from exc
    names=text.split(b'/')
    require(len(names)<=MAX_DEPTH and all(n and n not in (b'.',b'..') and n.lower()!=b'.git' for n in names),'Path traversal/collision or depth limit')
    return names

def git(root,*args):
    env={k:v for k,v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0',GIT_NO_LAZY_FETCH='1')
    result=subprocess.run(['git','--no-replace-objects','-c','protocol.allow=never','--git-dir',str(root),*args],env=env,capture_output=True,timeout=20)
    require(result.returncode==0 and len(result.stdout)<=64_000_000,'Incomplete local Git evidence')
    return result.stdout

def tree_root(node):
    data=[]
    for name,child in sorted(node.items(),key=lambda item:item[0]+(b'/' if isinstance(item[1],dict) else b'')):
        mode,h=(b'40000',tree_root(child)) if isinstance(child,dict) else child
        data.append(mode+b' '+name+b'\0'+bytes.fromhex(h))
    return git_hash(b'tree',b''.join(data))

def locate(node,names,*,create=False):
    for name in names:
        if create: node=node.setdefault(name,{})
        else: node=node.get(name)
        require(isinstance(node,dict),'File/directory collision or missing path')
    return node

def baseline(repo,old):
    old=oid(old); repo=Path(repo).resolve()
    require(repo.is_dir() and git(repo,'rev-parse','--is-bare-repository').strip()==b'true','Require a bare public source cache')
    require(git(repo,'rev-parse','--verify',old+'^{commit}').decode().strip()==old,'Old commit absent')
    require(git_hash(b'commit',git(repo,'cat-file','commit',old))==old,'Old commit object hash mismatch')
    official=oid(git(repo,'rev-parse','--verify',old+'^{tree}').decode().strip())
    raw=git(repo,'ls-tree','-r','-t','-z',old)
    require(not raw or raw.endswith(b'\0'),'Truncated local tree')
    node={}; seen=set()
    for item in raw.split(b'\0')[:-1]:
        meta,tab,path=item.partition(b'\t'); fields=meta.split()
        require(tab and len(fields)==3 and path not in seen,'Invalid or duplicate old entry'); seen.add(path)
        require(len(seen)<=MAX_ENTRIES,'Public tree entry count limit exceeded')
        mode,kind,h=fields; require(VALID.get(mode)==kind,'Unsupported old entry mode')
        h=oid(h.decode('ascii')); parts=components(path); parent=locate(node,parts[:-1],create=True)
        key=parts[-1]
        if kind==b'tree': require(isinstance(parent.setdefault(key,{}),dict),'Directory collision')
        else:
            require(key not in parent,'Duplicate or conflicting old path')
            parent[key]=(mode,h)
    require(tree_root(node)==official,'Old complete tree hash mismatch')
    return node,official

# GitHub's ordinary Git-data date strings may be normalized to UTC. Git
# object headers retain the original numeric offset. Search only a small,
# documented modern offset grid; exact authenticated SHA equality, not an
# offset guess, is the acceptance criterion. Unsupported variants fail closed.
UNSIGNED_MESSAGE_BYTES=16_384
# Long batch merge messages are supported only on the authenticated explicit
# offset / canonical UTC grid, with a much smaller hashing cost than the
# original short-message grid. This stays below PublicAnchors.MAX_COMMIT.
UNSIGNED_LONG_MESSAGE_BYTES=262_144
UNSIGNED_LONG_CANDIDATE_CAP=18
UNSIGNED_IDENTITY_BYTES=1_024
UNSIGNED_PARENT_CAP=32
UNSIGNED_CANDIDATE_CAP=30_000
DATE=re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})")


def _offsets(explicit):
    def offset(minutes):
        sign='-' if minutes<0 else '+'; value=abs(minutes)
        return f'{sign}{value//60:02d}{value%60:02d}'
    # Includes UTC, half-hour and quarter-hour modern zones. Preserve / test
    # an explicit valid unusual offset returned by the authenticated metadata.
    return list(dict.fromkeys((explicit,'+0000','-0000',*(offset(n) for n in range(-14*60,14*60+1,15)))))


def _identity(row):
    require(isinstance(row,dict),'Missing unsigned commit identity')
    name,email,date=row.get('name'),row.get('email'),row.get('date')
    require(all(isinstance(v,str) and v and v==v.strip() and not any(c in v for c in '<>\r\n\0')
                for v in (name,email)),'Invalid unsigned commit identity')
    try: ident=(name+' <'+email+'> ').encode('utf-8')
    except UnicodeError as exc: raise Refusal('Invalid unsigned identity encoding') from exc
    require(len(ident)<=UNSIGNED_IDENTITY_BYTES,'Unsigned identity exceeds byte budget')
    match=DATE.fullmatch(date) if isinstance(date,str) else None
    require(match is not None,'Unsupported unsigned commit timestamp')
    zone=match[1]; explicit='+0000' if zone=='Z' else zone.replace(':','')
    if zone!='Z':
        hour,minute=int(zone[1:3]),int(zone[4:6])
        require(hour<=14 and minute<60 and hour*60+minute<=14*60,'Unsupported unsigned commit timezone')
    try:
        parsed=datetime.fromisoformat(date.replace('Z','+00:00')).astimezone(timezone.utc)
        delta=parsed-datetime(1970,1,1,tzinfo=timezone.utc)
        epoch=delta.days*86400+delta.seconds
    except (ValueError,OverflowError) as exc: raise Refusal('Invalid unsigned commit timestamp') from exc
    require(epoch>=0,'Unsupported pre-epoch unsigned commit')
    return ident+str(epoch).encode('ascii')+b' ',_offsets(explicit)


def _unsigned_object(commit,root,new):
    ver=commit.get('verification',{})
    require(ver.get('verified') is False and ver.get('reason')=='unsigned'
            and 'signature' in ver and ver['signature'] is None
            and 'payload' in ver and ver['payload'] is None,'No verified signed or ordinary unsigned commit metadata')
    parents=commit.get('parents')
    require(isinstance(parents,list) and len(parents)<=UNSIGNED_PARENT_CAP and all(isinstance(p,dict) for p in parents),'Invalid unsigned commit parents')
    parents=[oid(p.get('sha')) for p in parents]
    require(len(parents)==len(set(parents)),'Duplicate unsigned commit parent')
    message=commit.get('message')
    require(isinstance(message,str) and '\0' not in message,'Missing or invalid unsigned commit message')
    try: message=message.encode('utf-8')
    except UnicodeError as exc: raise Refusal('Invalid unsigned commit message encoding') from exc
    require(len(message)<UNSIGNED_LONG_MESSAGE_BYTES,'Unsigned commit message exceeds byte budget')
    long_message=len(message)>=UNSIGNED_MESSAGE_BYTES
    author,az=_identity(commit.get('author')); committer,cz=_identity(commit.get('committer'))
    if long_message:
        # _offsets starts with authenticated explicit offset, then +0000
        # and -0000 (deduplicated). Restrict the long-body search to those
        # exact possibilities: no wider timezone enumeration or guessing.
        az=list(dict.fromkeys((az[0],'+0000','-0000')))
        cz=list(dict.fromkeys((cz[0],'+0000','-0000')))
    prefix=b'tree '+root.encode()+b'\n'+b''.join(b'parent '+parent.encode()+b'\n' for parent in parents)+b'author '+author
    # These are the only two supported message representations: exact API
    # bytes, and the same bytes with a single terminal LF. Do not trim or
    # normalize anything, reconstruct extra headers, or invent signatures.
    bodies=(message,message+b'\n')
    require(len(az)*len(cz)*len(bodies)<=(UNSIGNED_LONG_CANDIDATE_CAP if long_message else UNSIGNED_CANDIDATE_CAP),'Unsigned reconstruction candidate budget exceeded')
    matches=set()
    for a,c in product(az,cz):
        header=prefix+a.encode()+b'\ncommitter '+committer+c.encode()+b'\n\n'
        for body in bodies:
            obj=header+body
            if git_hash(b'commit',obj)==new: matches.add(obj)
    require(len(matches)==1,'Exact ordinary unsigned commit object hash mismatch or ambiguity')
    return matches.pop()


def authenticated_commit(commit,new):
    """Reassemble exact signed or ordinary unsigned Git data.
    For signed objects signature validity is reported by the authenticated
    connector; for genuinely unsigned objects only bounded ordinary metadata
    variants are supported. Both require the exact independent object hash.
    """
    new=oid(new)
    require(commit.get('sha')==new,'Commit did not match exact live pin')
    root=oid(commit.get('tree',{}).get('sha'))
    ver=commit.get('verification',{})
    require(isinstance(ver,dict),'Missing commit verification metadata')
    if ver.get('verified') is False and ver.get('reason')=='unsigned':
        return root,_unsigned_object(commit,root,new)
    require(ver.get('verified') is True and ver.get('reason')=='valid','No verified signed commit payload')
    payload,signature=ver.get('payload'),ver.get('signature')
    require(isinstance(payload,str) and isinstance(signature,str) and '\r' not in payload+signature and '\0' not in payload+signature,'Invalid signed payload')
    require(signature.startswith('-----BEGIN PGP SIGNATURE-----\n') and signature.endswith('-----END PGP SIGNATURE-----\n'),'Unsupported signature representation')
    headers,sep,message=payload.partition('\n\n'); lines=headers.split('\n')
    parents=[oid(p.get('sha')) for p in commit.get('parents',[])]
    require(sep and lines[:1]==['tree '+root] and lines[1:1+len(parents)]==['parent '+p for p in parents] and len(lines)==3+len(parents) and lines[-2].startswith('author ') and lines[-1].startswith('committer '),'Commit headers mismatch')
    require(message==commit.get('message'),'Commit message mismatch')
    obj=(headers+'\ngpgsig '+signature.replace('\n','\n ')+'\n\n'+message).encode('utf-8')
    require(git_hash(b'commit',obj)==new,'Exact signed commit object hash mismatch')
    return root,obj

def apply_compare(node,compare,old,new):
    """Accept only explicit ordinary file changes; verify the resulting whole tree later.
    Additions assume regular non-executable mode; root verification rejects any
    different mode, unreported change, absent file, omitted mode change, etc.
    """
    path=urlsplit(compare.get('url',''))
    require(path.scheme=='https' and path.netloc=='api.github.com' and path.path==f'/repos/{UPSTREAM}/compare/{old}...{new}' and not path.fragment,'Compare not bound to exact public SHA pair')
    require(compare.get('status')=='ahead' and compare.get('behind_by')==0 and compare.get('base_commit',{}).get('sha')==old and compare.get('merge_base_commit',{}).get('sha')==old,'Not a forward comparison')
    ahead=compare.get('ahead_by'); require(type(ahead)is int and ahead>0 and compare.get('total_commits')==ahead,'Incomplete compare metadata')
    changes=compare.get('files'); require(isinstance(changes,list) and 0<len(changes)<300,'Missing or potentially truncated compare')
    seen=set(); plan=[]
    for f in changes:
        require(isinstance(f,dict) and isinstance(f.get('filename'),str) and 'previous_filename' not in f,'Unsupported renamed/copied path')
        parts=components(f['filename'].encode('utf-8')); name=parts[-1]; key=tuple(parts)
        require(key not in seen,'Duplicate changed path'); seen.add(key)
        status=f.get('status'); h=oid(f.get('sha'))
        require(status in ('added','modified','removed'),'Unsupported compare status')
        if status!='added':
            parent=locate(node,parts[:-1]); before=parent.get(name)
            require(isinstance(before,tuple) and before[0] in REGULAR,'Missing old regular file')
            require((h==before[1]) if status=='removed' else (h!=before[1]),'Compare blob inconsistent or mode-only change')
        else: before=None
        plan.append((status,parts,h,before))
    # Remove deepest paths first and prune empty ancestors. The verified root
    # refuses a genuine empty directory that should remain.
    for status,parts,h,before in sorted(plan,key=lambda p:len(p[1]),reverse=True):
        if status!='removed': continue
        parent=locate(node,parts[:-1]); del parent[parts[-1]]
        for i in range(len(parts)-1,0,-1):
            ancestor=locate(node,parts[:i-1]); child=ancestor[parts[i-1]]
            if child: break
            del ancestor[parts[i-1]]
    for status,parts,h,before in plan:
        if status=='removed': continue
        parent=locate(node,parts[:-1],create=(status=='added')); name=parts[-1]
        if status=='added':
            require(name not in parent,'Added path already exists'); parent[name]=(b'100644',h)
        else:
            require(parent.get(name)==before,'Modified path disappeared'); parent[name]=(before[0],h)
    return node

@dataclass(frozen=True)
class VerifiedTree:
    previous: str
    revision: str
    root: str
    entries: dict
    commit_object: bytes

    def regular_blobs(self):
        def walk(node,prefix=b''):
            for n,child in node.items():
                p=prefix+n
                if isinstance(child,dict): yield from walk(child,p+b'/')
                elif child[0] in REGULAR: yield p.decode('utf-8'),child[1]
        return dict(walk(self.entries))

def reconstruct(repo,old,new,compare,new_commit):
    old,new=oid(old),oid(new); require(old!=new,'Expected distinct revisions')
    root,obj=authenticated_commit(new_commit,new)
    node,prior=baseline(repo,old)
    apply_compare(node,compare,old,new)
    require(tree_root(node)==root,'Candidate did not reproduce official root; incomplete or unsupported comparison')
    return VerifiedTree(old,new,root,node,obj)


def reconstruct_next(prior, new, compare, new_commit):
    """Extend an already verified snapshot by another bounded exact comparison.
    Caller must independently authenticate each forward pair and commit response.
    Never assume that a truncated whole comparison was complete.
    """
    from copy import deepcopy
    require(isinstance(prior,VerifiedTree),'Require a verified previous tree')
    old,new=oid(prior.revision),oid(new)
    require(old!=new and git_hash(b'commit',prior.commit_object)==old
            and prior.commit_object.startswith(b'tree '+oid(prior.root).encode()+b'\n')
            and tree_root(prior.entries)==prior.root,'Previous verified checkpoint corrupted')
    root,obj=authenticated_commit(new_commit,new)
    node=deepcopy(prior.entries)
    apply_compare(node,compare,old,new)
    require(tree_root(node)==root,'Candidate did not reproduce official root; incomplete or unsupported comparison')
    return VerifiedTree(old,new,root,node,obj)
