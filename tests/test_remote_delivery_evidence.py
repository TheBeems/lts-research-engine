"""Synthetic pinned GET packets only. No network or delivery calls."""
import base64
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from hashlib import sha1,sha256
from io import BytesIO,StringIO,TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from unittest import TestCase
from unittest.mock import patch

from lts_research.lts import remote_delivery_evidence as remote
from lts_research import onboarding
from lts_research.cli import main
from lts_research.config import ConfigError,parse
from lts_research.ledger import canonical

UP="lefttosolve2/open-math-agents"
FORK="TheBeems/open-math-agents"
PATH="proofs/sample.R1.H2.lean"
BASE,MIDDLE,HEAD="a"*40,"b"*40,"c"*40
BRANCH="lts-proof/topic"
OLD=b"theorem main : True := by\n  trivial\n"
NEW=b"theorem main : True := by\n  exact True.intro"


def git_hash(data):
    return sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()


def sha(data):
    return sha256(data).hexdigest()


def body(row,value):
    raw=value if isinstance(value,bytes) else canonical(value)
    row.update(body=raw.decode(),bodySha256=sha(raw))
    return row


def get(repo,route,value,now,*,diff=False):
    url="https://api.github.com/repos/"+repo+("/"+route if route else "")
    accept="application/vnd.github.diff" if diff else "application/vnd.github+json"
    return body(dict(method="GET",url=url,finalUrl=url,accept=accept,
                     contentType=accept if diff else "application/json; charset=utf-8",status=200,link=None,
                     observedAt=now),value)


def file(raw,status,add,remove):
    return dict(filename=PATH,status=status,sha=git_hash(raw),
                additions=add,deletions=remove,changes=add+remove)


def blob(raw):
    return dict(sha=git_hash(raw),size=len(raw),encoding="base64",
                content=base64.b64encode(raw).decode())


def fixture(now,*,modified=False):
    spec=dict(repository=UP,fork=FORK,branch=BRANCH,base=BASE,head=HEAD,
              path=PATH,file=PATH,sha256=sha(NEW))
    source=dict(full_name=UP,id=17,private=False,visibility="public",default_branch="main")
    fork=dict(full_name=FORK,id=23,private=False,visibility="public",fork=True,parent=dict(id=17,full_name=UP))
    def refs():
        return [get(UP,"git/ref/heads/main",dict(ref="refs/heads/main",object=dict(type="commit",sha=BASE)),now),
                get(FORK,"git/ref/heads/"+BRANCH,dict(ref="refs/heads/"+BRANCH,object=dict(type="commit",sha=HEAD)),now)]
    def commit(sha_,parent,entry):
        return dict(sha=sha_,parents=[dict(sha=parent)],files=[entry],
                    stats=dict(additions=entry["additions"],deletions=entry["deletions"],total=entry["changes"]))
    p=PATH.encode()
    prefix=b"diff --git a/"+p+b" b/"+p+b"\n"
    # Independent textual Git patch fixtures, including missing final LF.
    modify=(prefix+b"index "+git_hash(OLD).encode()[:7]+b".."+git_hash(NEW).encode()[:7]+b" 100644\n"
            b"--- a/"+p+b"\n+++ b/"+p+b"\n@@ -1,2 +1,2 @@\n"
            b" theorem main : True := by\n-  trivial\n+  exact True.intro\n\\ No newline at end of file\n")
    add=(prefix+b"new file mode 100644\nindex 0000000.."+git_hash(OLD).encode()[:7]+b"\n"
         b"--- /dev/null\n+++ b/"+p+b"\n@@ -0,0 +1,2 @@\n+theorem main : True := by\n+  trivial\n")
    cs=[dict(sha=HEAD,parents=[dict(sha=BASE)])] if modified else [
        dict(sha=MIDDLE,parents=[dict(sha=BASE)]),dict(sha=HEAD,parents=[dict(sha=MIDDLE)])]
    comparison=dict(status="ahead",ahead_by=len(cs),behind_by=0,total_commits=len(cs),
                    base_commit=dict(sha=BASE),merge_base_commit=dict(sha=BASE),commits=cs,
                    files=[file(NEW,"modified" if modified else "added",1 if modified else 2,1 if modified else 0)])
    responses=[get(UP,"",source,now),get(FORK,"",fork,now),*refs(),
               get(UP,f"compare/{BASE}...{HEAD}?per_page=100&page=1",comparison,now)]
    if modified:
        responses.append(get(UP,"contents/"+PATH+"?ref="+BASE,
                             dict(path=PATH,type="file",**blob(OLD)),now))
    else:
        responses+= [get(FORK,f"commits/{MIDDLE}?per_page=100&page=1",commit(MIDDLE,BASE,file(OLD,"added",2,0)),now),
                     get(FORK,f"commits/{MIDDLE}",add,now,diff=True)]
    responses += [get(FORK,f"commits/{HEAD}?per_page=100&page=1",commit(HEAD,BASE if modified else MIDDLE,file(NEW,"modified",1,1)),now),
                  get(FORK,f"commits/{HEAD}",modify,now,diff=True),
                  get(FORK,"git/blobs/"+git_hash(NEW),blob(NEW),now),*refs()]
    return spec,responses


class Advisory(TestCase):
    def test_exact_add_modify_and_no_gate_receipt(self):
        for modified in (False,True):
            with self.subTest(modified=modified):
                spec,observations=fixture(100,modified=modified)
                result=remote.verify(spec,observations,NEW,now=100)
                self.assertEqual(result["blob"],git_hash(NEW))
                self.assertEqual(result["commits"],[HEAD] if modified else [MIDDLE,HEAD])
                self.assertEqual(result["change"],"modified" if modified else "added")
                self.assertTrue(result["advisoryOnly"])
                for k in ("publicAuthorized","submitted","mandatoryLocalPrepushSatisfied"):
                    self.assertIs(result[k],False)
                self.assertNotIn("ready",result)
                self.assertNotIn("prepushClear",result)
                # GitHub can return a versioned response type for an
                # unversioned diff Accept header. Preserve the exact media
                # metadata and verify that the replay is still identical.
                versioned=deepcopy(observations)
                for row in versioned:
                    if row["accept"]==remote.DIFF:
                        row["contentType"]="application/vnd.github.v3.diff; charset=utf-8"
                self.assertEqual(remote.verify(spec,versioned,NEW,now=100),result)

    def test_incomplete_or_ambiguous_official_data_fails_closed(self):
        spec,observations=fixture(100)
        def replace_json(rows,i,modify):
            value=parse(rows[i]["body"])
            modify(value)
            body(rows[i],value)
        def compare(rows,**changes):
            replace_json(rows,4,lambda val:val.update(changes))
        def commit(rows,modify):
            replace_json(rows,5,modify)
        mutations=[
            lambda r:r[0].update(finalUrl="https://example.invalid"),
            lambda r:replace_json(r,1,lambda v:v["parent"].update(id=99)),
            lambda r:compare(r,ahead_by=3),
            lambda r:compare(r,ahead_by=101,total_commits=101),
            lambda r:compare(r,merge_base_commit={"sha":"d"*40}),
            lambda r:compare(r,behind_by=1),
            lambda r:compare(r,truncated=True),
            lambda r:commit(r,lambda v:v["parents"].append({"sha":"d"*40})),
            lambda r:commit(r,lambda v:v["files"].append(file(NEW,"added",2,0))),
            lambda r:commit(r,lambda v:v["files"][0].update(previous_filename=PATH)),
            lambda r:r[5].update(link="<next-page>"),
            lambda r:r[6].update(contentType="application/vnd.github.v3.patch"),
            lambda r:r[-1].update(observedAt=99),
            lambda r:replace_json(r,-2,lambda v:v["object"].update(sha="d"*40)),
            lambda r:r.pop(6),
            lambda r:r.append(deepcopy(r[-1])),
        ]
        for i,alter in enumerate(mutations):
            with self.subTest(case=i):
                rows=deepcopy(observations)
                alter(rows)
                with self.assertRaises(ConfigError):
                    remote.verify(spec,rows,NEW,now=100)
        with self.assertRaises(ConfigError):
            remote.verify(spec,observations,NEW,now=401)

    def test_mode_hunk_and_blob_integrity(self):
        spec,observations=fixture(100)
        d=observations[6]["body"].encode()
        for patch_bytes in (d.replace(b"100644",b"120000"), d.replace(b"100644",b"100755"),
                            d[:-8], d.replace(b"+  trivial",b"+  forged"),d+b"diff --git a/other b/other\n"):
            with self.subTest():
                rows=deepcopy(observations)
                body(rows[6],patch_bytes)
                with self.assertRaises(ConfigError):
                    remote.verify(spec,rows,NEW,now=100)
        rows=deepcopy(observations)
        value=parse(rows[-3]["body"])
        value["content"]=base64.b64encode(OLD).decode()
        body(rows[-3],value)
        with self.assertRaises(ConfigError):
            remote.verify(spec,rows,NEW,now=100)
        with self.assertRaises(ConfigError):
            remote.verify(spec,observations,OLD,now=100)
        # CRLF is content, not normalization. A genuine mode-preserving
        # patch with CRLF must replay exact bytes and hash.
        old,new=b"first\r\n",b"second\r\n"
        path=PATH.encode()
        crlf=(b"diff --git a/"+path+b" b/"+path+b"\nindex "+git_hash(old).encode()[:7]+
              b".."+git_hash(new).encode()[:7]+b" 100644\n--- a/"+path+b"\n+++ b/"+path+
              b"\n@@ -1 +1 @@\n-first\r\n+second\r\n")
        self.assertEqual(remote.apply_diff(crlf,PATH,old,git_hash(old),git_hash(new),"modified",1,1),new)

    def test_cli_is_offline_and_requires_explicit_capture_confirmation(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()/"project"
            onboarding.install(root,{})
            now=int(time())
            spec,observations=fixture(now)
            (root/PATH).write_bytes(NEW)
            packet=canonical(dict(version=1,spec=spec,responses=observations))
            (root/"experiments/advisory.json").write_bytes(packet)
            def run(confirm):
                buf=BytesIO()
                with patch("subprocess.Popen",side_effect=AssertionError("Live adapter forbidden")), redirect_stdout(TextIOWrapper(buf,encoding="utf-8")) as out,redirect_stderr(StringIO()):
                    args=["--project",str(root),"delivery","remote-evidence","experiments/advisory.json"]
                    if confirm:
                        args.append("--confirmed")
                    self.assertEqual(main(args),0 if confirm else 1)
                    out.flush()
                    return parse(buf.getvalue()) if confirm else None
            self.assertIsNone(run(False))
            result=run(True)
            self.assertEqual(result["evidencePacketSha256"],sha(packet))
            self.assertFalse(result["mandatoryLocalPrepushSatisfied"])
            self.assertFalse((root/"vault/delivery.sqlite").exists())
