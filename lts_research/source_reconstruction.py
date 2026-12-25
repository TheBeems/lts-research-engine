"""Offline prototype: prove a reconstructed public Git source tree against exact connector pin.
No remote operations, ref updates, object writes, or fallback. Inputs must have already
been obtained by the authorized coordinator, after its cooldown and source checks.
No proof/PR/eligibility decision is made here.
"""
from dataclasses import dataclass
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

def authenticated_commit(commit,new):
    """Reassemble exact GitHub-signed object. No signature forgery or timezone guessing.
    Signature validity is reported by authenticated connector; we independently hash
    exact object bytes. Other signature formats or unsigned objects are refused.
    """
    new=oid(new)
    require(commit.get('sha')==new,'Commit did not match exact live pin')
    root=oid(commit.get('tree',{}).get('sha'))
    ver=commit.get('verification',{})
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
