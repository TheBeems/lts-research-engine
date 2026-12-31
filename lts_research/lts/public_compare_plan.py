"""Bounded historical comparison metadata; never a source/anchor authority.

Separate singleton DB: existing public anchors/progress schema and recovery
remain compatible. The cached DAG is advisory (digest != remote authenticity);
each chosen segment still needs a fresh exact forward compare and object/tree
verification. Only exact public SHA edges and capped metadata digest persist.
"""
from contextlib import contextmanager, closing
from dataclasses import dataclass
import os
from pathlib import Path
import sqlite3

from lts_research.config import check, fields, parse, ConfigError
from lts_research.ledger import canonical, digest
from lts_research.lts.source_reconstruction import oid

MAX_NODES=1400  # At most 14 metadata pages (18 reads minus minimum four segments).
MAX_PARENTS=32
MAX_RAW=2_000_000
MAX_DB=4_000_000
APP=0x4C545350
SCHEMA="CREATE TABLE plan (singleton INTEGER PRIMARY KEY CHECK(singleton=1), body BLOB NOT NULL, digest TEXT NOT NULL)"


@dataclass(frozen=True)
class Plan:
    base:str
    start:str
    goal:str
    first:str
    capped_digest:str
    path:tuple
    parents:dict
    identity:str

    def record(self):
        return dict(base=self.base,start=self.start,goal=self.goal,first=self.first,cappedDigest=self.capped_digest,
                    path=list(self.path),parents={k:list(v) for k,v in self.parents.items()})


def checked(raw,expected):
    from lts_research.lts.connector_source import ancestor_path
    check(isinstance(raw,bytes) and 0<len(raw)<=MAX_RAW and digest(raw)==expected,"Historical compare plan byte mismatch.")
    value=parse(raw)
    fields(value,("base","start","goal","first","cappedDigest","path","parents"))
    base,start,goal,first=(oid(value[k]) for k in ("base","start","goal","first"))
    capped=value["cappedDigest"]
    check(isinstance(capped,str) and len(capped)==64 and all(c in "0123456789abcdef" for c in capped),"Invalid historical capped digest.")
    parents=value["parents"];path=value["path"]
    check(isinstance(parents,dict) and 1<len(parents)<=MAX_NODES and first in parents
          and isinstance(path,list) and 3<=len(path)<=MAX_NODES+1 and start!=goal and base!=goal,
          "Invalid historical compare plan bounds.")
    normalized={}
    for revision,edges in parents.items():
        revision=oid(revision)
        check(isinstance(edges,list) and len(edges)<=MAX_PARENTS,"Invalid historical parent list.")
        e=tuple(oid(x) for x in edges)
        check(len(set(e))==len(e),"Duplicate historical parent edge.")
        normalized[revision]=e
    path=tuple(oid(x) for x in path)
    check(ancestor_path(start,goal,normalized)==path,"Historical compare path does not derive from complete DAG.")
    plan=Plan(base,start,goal,first,capped,path,normalized,expected)
    check(canonical(plan.record())==raw,"Noncanonical historical compare plan.")
    return plan


def build(base,start,goal,first,capped_digest,path,parents):
    raw=canonical(dict(base=base,start=start,goal=goal,first=first,cappedDigest=capped_digest,
                       path=list(path),parents={k:list(v) for k,v in parents.items()}))
    return checked(raw,digest(raw))


class PublicPlan:
    def __init__(self,anchor_path):
        path=Path(anchor_path).absolute()
        self.path=path.with_name(path.name+".plan.sqlite")
        check(self.path==self.path.resolve() and self.path.parent.is_dir() and not self.path.is_symlink(),"Invalid historical plan location.")

    @contextmanager
    def _db(self,create=False):
        fresh=False
        if self.path.exists():
            check(self.path.is_file() and not self.path.is_symlink() and self.path.stat().st_size<=MAX_DB,"Invalid historical plan database.")
        elif not create:
            yield None;return
        else:
            try:
                fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd);fresh=True
            except FileExistsError:raise ConfigError("Historical compare plan appeared concurrently.") from None
        for suffix in ("-journal","-wal","-shm"):
            side=Path(str(self.path)+suffix)
            check(not side.is_symlink() and (not side.exists() or suffix=="-journal" and side.is_file() and side.stat().st_size<=MAX_DB),"Invalid historical plan sidecar.")
        try:
            with closing(sqlite3.connect(self.path,timeout=5)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                check(db.execute("PRAGMA journal_mode").fetchone()==("delete",),"Unexpected historical plan journal mode.")
                db.execute("BEGIN IMMEDIATE")
                if fresh:
                    db.execute(f"PRAGMA application_id={APP}")
                    db.execute("PRAGMA user_version=1")
                    db.execute(SCHEMA)
                check(db.execute("PRAGMA application_id").fetchone()==(APP,) and db.execute("PRAGMA user_version").fetchone()==(1,)
                      and db.execute("SELECT type,name,sql FROM sqlite_master").fetchall()==[("table","plan",SCHEMA)]
                      and db.execute("PRAGMA quick_check(1)").fetchall()==[("ok",)],
                      "Unrecognized historical plan database.")
                page=db.execute("PRAGMA page_size").fetchone()[0]
                check(db.execute("PRAGMA page_count").fetchone()[0]*page<=MAX_DB,"Historical plan storage budget exceeded.")
                db.execute(f"PRAGMA max_page_count={MAX_DB//page}")
                try:
                    yield db
                    db.commit()
                except BaseException:
                    db.rollback();raise
        except (sqlite3.Error,OSError):
            raise ConfigError("Historical plan unavailable; no alternate route.") from None

    def _read(self,db):
        sizes=db.execute("SELECT singleton,length(body),length(digest) FROM plan").fetchall()
        check(len(sizes)<=1,"Historical plan retention exceeded.")
        if not sizes:return None
        check(sizes[0][0]==1 and 0<sizes[0][1]<=MAX_RAW and sizes[0][2]==64,"Historical plan size bounds.")
        raw,sha=db.execute("SELECT body,digest FROM plan WHERE singleton=1").fetchone()
        try:return checked(raw,sha)
        except (TypeError,ValueError,KeyError,UnicodeError) as exc:
            raise ConfigError("Invalid stored historical compare plan.") from exc

    def load(self):
        with self._db() as db:return self._read(db) if db is not None else None

    def save(self,plan,*,expected):
        raw=canonical(plan.record());check(checked(raw,plan.identity)==plan,"Invalid plan to persist.")
        with self._db(create=True) as db:
            old=self._read(db)
            check((old.identity if old else None)==expected,"Historical plan changed concurrently.")
            db.execute("INSERT OR REPLACE INTO plan VALUES (1,?,?)",(raw,plan.identity))
            check(self._read(db)==plan,"Historical plan readback mismatch.")
        return plan.identity
