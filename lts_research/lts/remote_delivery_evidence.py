"""Offline advisory verification of caller-observed official GitHub GET evidence.

No transport, retries, credentials, receipts for pre-push, writes, or delivery
authority. A trusted coordinator must authenticate and pin the actual reads.
"""
from base64 import b64decode
from hashlib import sha1
import re
from time import time
from urllib.parse import quote

from lts_research.config import check, fields, parse
from lts_research.memory.dot_vault import bounded
from lts_research.ledger import digest
from lts_research.project import local
from lts_research.lts.verification import UPSTREAM

API = "https://api.github.com/repos/"
JSON = "application/vnd.github+json"
DIFF = "application/vnd.github.diff"
DIFF_V3 = "application/vnd.github.v3.diff"
MAX_PACKET = 64 * 1024 * 1024
MAX_RESPONSE = 2 * 1024 * 1024
MAX_BLOB = 512 * 1024
MAX_COMMITS = 100
MAX_AGE = 300
OID = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
INPUT = re.compile(r"(?:experiments|reports)/[A-Za-z0-9_.-]+\.json")
INDEX = re.compile(rb"index ([0-9a-f]{7,40})\.\.([0-9a-f]{7,40})(?: (100644))?")
HUNK = re.compile(rb"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?")
NO_NEWLINE = b"\\ No newline at end of file"


def oid(value):
    check(isinstance(value,str) and OID.fullmatch(value), "Invalid Git object identity.")
    return value


def git_blob(body):
    return sha1(b"blob "+str(len(body)).encode("ascii")+b"\0"+body,usedforsecurity=False).hexdigest()


def nonnegative(value):
    check(type(value) is int and 0 <= value <= MAX_RESPONSE, "Invalid GitHub count.")
    return value


class Observations:
    """Consume an exact, ordered list of authenticated caller observations."""
    def __init__(self,responses,now):
        check(isinstance(responses,list) and 0 < len(responses) <= 2*MAX_COMMITS+9,
              "Invalid bounded response inventory.")
        self.responses=responses
        self.offset=0
        self.now=now
        self.first=None
        self.last=None

    def get(self,repo,route,accept=JSON):
        check(self.offset<len(self.responses),"Missing official API response.")
        row=self.responses[self.offset]
        self.offset+=1
        fields(row,("method","url","finalUrl","accept","contentType","status","link",
                    "observedAt","bodySha256","body"))
        url=API+repo+"/"+route if route else API+repo
        check(row["method"]=="GET" and row["url"]==row["finalUrl"]==url
              and row["accept"]==accept and type(row["status"]) is int and row["status"]==200
              and row["link"] is None, "Wrong, incomplete, redirected or non-success official GET response.")
        check(isinstance(row["contentType"],str), "Missing response media type.")
        content_type=row["contentType"].split(";",1)[0].strip().lower()
        check(content_type in (("application/json",JSON) if accept==JSON else (DIFF,DIFF_V3,"text/plain")),
              "Unexpected response media type.")
        observed=row["observedAt"]
        check(type(observed) is int and 0<=self.now-observed<=MAX_AGE
              and (self.last is None or self.last<=observed), "Stale or unordered API observations.")
        self.first=observed if self.first is None else self.first
        self.last=observed
        check(isinstance(row["body"],str),"Expected exact UTF-8 response body.")
        raw=row["body"].encode("utf-8")
        check(0<len(raw)<=MAX_RESPONSE and digest(raw)==row["bodySha256"],"Response size or digest differs.")
        if accept==DIFF:
            return raw
        value=parse(raw)
        check(isinstance(value,dict) and not value.get("errors")
              and value.get("truncated",False) is False,"Incomplete or unknown official JSON response.")
        return value

    def finish(self):
        check(self.offset==len(self.responses),"Unexpected extra API responses.")


def repository(row,expected):
    check(row["full_name"]==expected and type(row["id"]) is int and row["id"]>0
          and row["private"] is False and row["visibility"]=="public",
          "Wrong or nonpublic repository identity.")
    return row["id"]


def ref(row,name,sha):
    check(row["ref"]=="refs/heads/"+name and row["object"]["type"]=="commit"
          and oid(row["object"]["sha"])==sha,"Main or topic ref changed.")


def parent(row,expected):
    parents=row["parents"]
    check(isinstance(parents,list) and len(parents)==1 and oid(parents[0]["sha"])==expected,
          "Outgoing history is not a single-parent linear chain.")


def changed_file(row,path,status=None):
    files=row["files"]
    check(isinstance(files,list) and len(files)==1,"Expected one complete changed-file entry.")
    f=files[0]
    check(f["filename"]==path and f["status"] in ("added","modified")
          and (status is None or f["status"]==status) and "previous_filename" not in f,
          "Unexpected path, rename or file status.")
    added,removed=nonnegative(f["additions"]),nonnegative(f["deletions"])
    check(nonnegative(f["changes"])==added+removed,"Inconsistent changed-file counts.")
    return f,oid(f["sha"]),added,removed


def blob_body(row,expected):
    check(row["encoding"]=="base64" and oid(row["sha"])==expected
          and type(row["size"]) is int and 0<=row["size"]<=MAX_BLOB
          and isinstance(row["content"],str),"Unsupported exact blob response.")
    # GitHub wraps base64 with newlines. Do not ignore arbitrary characters.
    raw=b64decode(row["content"].replace("\n",""),validate=True)
    check(len(raw)==row["size"] and git_blob(raw)==expected,"Git blob size or identity differs.")
    raw.decode("utf-8")
    return raw


def text_lines(body):
    # Split only on LF: CRLF and missing final LF are part of the Git blob.
    parts=body.split(b"\n")
    return [line+b"\n" for line in parts[:-1]]+([parts[-1]] if parts[-1] else [])


def apply_diff(raw,path,old,old_blob,new_blob,status,added,removed):
    """Replay a complete regular-file textual diff, verifying exact old bytes.

    No mode-only, binary, rename, submodule or combined diff is accepted.
    Abbreviated index OIDs must match the separately pinned full blob IDs.
    """
    path=path.encode("ascii")
    check(raw.endswith(b"\n"),"Truncated textual diff.")
    rows=raw.split(b"\n")[:-1]
    check(rows and rows[0]==b"diff --git a/"+path+b" b/"+path,
          "Unexpected diff path or non-textual diff.")
    pos=1
    if status=="added":
        check(pos<len(rows) and rows[pos]==b"new file mode 100644" and old==b"",
              "Expected a regular new file.")
        pos+=1
    index=INDEX.fullmatch(rows[pos]) if pos<len(rows) else None
    check(index and (index[3] is None if status=="added" else index[3]==b"100644"),
          "Missing exact regular-file diff mode.")
    expected_old=b"0"*40 if status=="added" else old_blob.encode("ascii")
    check(expected_old.startswith(index[1]) and new_blob.encode("ascii").startswith(index[2]),
          "Diff index differs from pinned blob IDs.")
    pos+=1
    # An empty added file has no hunks; it is accepted only if the empty blob
    # and zero counts are exact. A nonempty reviewed final file is mandatory.
    if pos==len(rows):
        check(status=="added" and added==removed==0 and git_blob(b"")==new_blob,
              "Missing complete textual hunks.")
        return b""
    check(rows[pos:pos+2]==[b"--- "+(b"/dev/null" if status=="added" else b"a/"+path),b"+++ b/"+path],
          "Missing exact old/new file headers.")
    pos+=2
    previous=text_lines(old)
    out=[]
    cursor=0
    actual_add=actual_remove=0
    hunks=0
    while pos<len(rows):
        hit=HUNK.fullmatch(rows[pos])
        check(hit is not None,"Malformed or extra textual diff.")
        pos+=1
        old_start,old_count,new_start,new_count=(int(hit[1]),int(hit[2] or b"1"),int(hit[3]),int(hit[4] or b"1"))
        check(all(0<=x<=MAX_BLOB+1 for x in (old_start,old_count,new_start,new_count))
              and (old_count==0 or old_start>0) and (new_count==0 or new_start>0),
              "Invalid diff hunk coordinates.")
        old_index=old_start-(old_count>0)
        new_index=new_start-(new_count>0)
        check(cursor<=old_index<=len(previous),"Overlapping or out-of-range old hunk.")
        out.extend(previous[cursor:old_index])
        cursor=old_index
        check(len(out)==new_index,"Unexpected new hunk coordinate.")
        consumed=produced=0
        while pos<len(rows) and not rows[pos].startswith(b"@@ "):
            line=rows[pos]
            check(line[:1] in (b" ",b"-",b"+"),"Unexpected diff line or extra file.")
            pos+=1
            content=line[1:]+b"\n"
            if pos<len(rows) and rows[pos]==NO_NEWLINE:
                content=line[1:]
                pos+=1
            if line[:1] in (b" ",b"-"):
                check(cursor<len(previous) and previous[cursor]==content,"Old hunk bytes do not match pinned content.")
                cursor+=1
                consumed+=1
            if line[:1] in (b" ",b"+"):
                out.append(content)
                produced+=1
            actual_add+=line[:1]==b"+"
            actual_remove+=line[:1]==b"-"
        check(consumed==old_count and produced==new_count,"Incomplete diff hunk.")
        hunks+=1
    check(hunks>0 and (actual_add,actual_remove)==(added,removed),"Diff completeness counts differ.")
    out.extend(previous[cursor:])
    result=b"".join(out)
    check(len(result)<=MAX_BLOB and git_blob(result)==new_blob,"Replayed file blob differs.")
    result.decode("utf-8")
    return result


def verify(spec,responses,reviewed,*,now):
    return verify_observations(spec,Observations(responses,now),reviewed)


def verify_observations(spec,observations,reviewed,*,live=False):
    from lts_research.lts.delivery_cli import validate
    fields(spec,("repository","fork","branch","base","head","path","file","sha256"))
    check(spec["repository"]==UPSTREAM and isinstance(spec["fork"],str)
          and spec["fork"].endswith("/open-math-agents"),"Expected the official math repository and its fork.")
    owner=spec["fork"].split("/")[0]
    check(spec["fork"]==owner+"/open-math-agents","Invalid exact fork.")
    validate(dict(origin="original",owner=owner,branch=spec["branch"],head=spec["head"],
                  path=spec["path"],file=spec["file"],sha256=spec["sha256"]))
    base,head=oid(spec["base"]),oid(spec["head"])
    check(base!=head and isinstance(reviewed,bytes) and 0<len(reviewed)<=MAX_BLOB
          and digest(reviewed)==spec["sha256"],"Reviewed candidate or current base differs.")
    reviewed.decode("utf-8")
    fork,branch,path=spec["fork"],spec["branch"],spec["path"]
    upstream_repo=observations.get(UPSTREAM,"")
    upstream_id=repository(upstream_repo,UPSTREAM)
    check(upstream_repo["default_branch"]=="main","Unexpected upstream default branch.")
    fork_repo=observations.get(fork,"")
    fork_id=repository(fork_repo,fork)
    check(fork_id!=upstream_id and fork_repo["fork"] is True
          and type(fork_repo["parent"]["id"]) is int and fork_repo["parent"]["id"]==upstream_id and fork_repo["parent"]["full_name"]==UPSTREAM,
          "Not the exact official repository's fork.")
    if live:
        check(fork_repo.get("permissions",{}).get("push") is True,
              "Require the authenticated holder's writable fork.")
    def refs():
        main=observations.get(UPSTREAM,"git/ref/heads/main")
        current=oid(main["object"]["sha"])
        ref(main,"main",current if live else base)
        ref(observations.get(fork,"git/ref/heads/"+quote(branch,safe="/")),branch,head)
        return current
    first_main=refs()
    comparison=observations.get(UPSTREAM,f"compare/{base}...{head}?per_page=100&page=1")
    commits=comparison["commits"]
    count=comparison["total_commits"]
    check(comparison["status"]=="ahead" and type(comparison["behind_by"]) is int
          and comparison["behind_by"]==0 and type(count) is int and 1<=count<=MAX_COMMITS
          and type(comparison["ahead_by"]) is int and comparison["ahead_by"]==count
          and isinstance(commits,list) and len(commits)==count
          and oid(comparison["base_commit"]["sha"])==oid(comparison["merge_base_commit"]["sha"])==base,
          "Missing complete ahead-only comparison from current main.")
    changed,final_oid,_,_=changed_file(comparison,path)
    status=changed["status"]
    check(not live or status=="added","The API topology gate supports new additions only.")
    old=b""
    old_oid="0"*40
    if status=="modified":
        baseline=observations.get(UPSTREAM,"contents/"+quote(path,safe="/")+"?ref="+base)
        check(baseline["path"]==path and baseline["type"]=="file","Wrong pinned original file.")
        old_oid=oid(baseline["sha"])
        old=blob_body(baseline,old_oid)
    initial_oid=old_oid
    previous=base
    identities=[]
    for i,item in enumerate(commits):
        commit=oid(item["sha"])
        check(commit not in identities and commit!=base,"Duplicate or invalid outgoing commit.")
        parent(item,previous)
        actual=observations.get(fork,f"commits/{commit}?per_page=100&page=1")
        check(oid(actual["sha"])==commit,"Wrong actual commit.")
        parent(actual,previous)
        expected_status=status if i==0 else "modified"
        f,new_oid,added,removed=changed_file(actual,path,expected_status)
        stats=actual["stats"]
        check(nonnegative(stats["additions"])==added and nonnegative(stats["deletions"])==removed
              and nonnegative(stats["total"])==added+removed and new_oid!=old_oid,
              "Incomplete commit statistics or unchanged blob.")
        raw_diff=observations.get(fork,f"commits/{commit}",DIFF)
        old=apply_diff(raw_diff,path,old,old_oid,new_oid,f["status"],added,removed)
        old_oid=new_oid
        identities.append(commit)
        previous=commit
    check(previous==head and old_oid==final_oid and final_oid!=initial_oid,
          "Comparison head or final file differs from outgoing commits.")
    actual_blob=blob_body(observations.get(fork,"git/blobs/"+final_oid),final_oid)
    check(actual_blob==old==reviewed and digest(actual_blob)==spec["sha256"],"Exact remote blob differs from reviewed bytes.")
    last_main=refs()
    observations.finish()
    common=dict(repository=UPSTREAM,repositoryId=upstream_id,fork=fork,forkId=fork_id,
                branch=branch,base=base,head=head,path=path,change=status,
                blob=final_oid,sha256=spec["sha256"],commits=identities,
                observedFrom=observations.first,observedUntil=observations.last,
                responseCount=observations.offset)
    if live:
        # A moving main is NOT cleared here. The live gate must independently
        # establish exact target/dependency compatibility with last_main.
        return dict(**common,firstObservedMain=first_main,observedMain=last_main)
    return dict(status="advisory-evidence-consistent",advisoryOnly=True,publicAuthorized=False,
                submitted=False,mandatoryLocalPrepushSatisfied=False,
                repository=UPSTREAM,repositoryId=upstream_id,fork=fork,forkId=fork_id,
                branch=branch,base=base,head=head,path=path,change=status,
                blob=final_oid,sha256=spec["sha256"],commits=identities,
                observedFrom=observations.first,observedUntil=observations.last,
                responseCount=observations.offset,
                nextAction="Keep mandatory official lts-delivery.mjs pre-push and all existing delivery checks. This is not a checker receipt.")


def execute(root,filename,confirmed,clock=time):
    check(confirmed and isinstance(filename,str) and INPUT.fullmatch(filename),
          "Confirm authenticated, complete official GET observations in a project JSON packet.")
    raw=bounded(local(root,filename),MAX_PACKET)
    packet=parse(raw)
    fields(packet,("version","spec","responses"))
    check(type(packet["version"]) is int and packet["version"]==1,"Unknown advisory evidence packet.")
    spec=packet["spec"]
    fields(spec,("repository","fork","branch","base","head","path","file","sha256"))
    check(isinstance(spec["file"],str) and isinstance(spec["path"],str),"Expected one project-local Lean path.")
    selected=local(root,spec["file"])
    check(selected.name==spec["path"].split("/")[-1],"Different local candidate filename.")
    reviewed=bounded(selected,MAX_BLOB)
    result=verify(spec,packet["responses"],reviewed,now=clock())
    return dict(result,evidencePacketSha256=digest(raw))
