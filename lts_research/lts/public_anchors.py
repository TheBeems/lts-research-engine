"""Durable, transactionally bounded *public* exact-tree anchors. No external IO.

This is a separate cache, never the official Git cache or a research vault.
Snapshots contain tree names/modes/object IDs and exact Git commit bytes only.
Every read checks compressed and expanded byte bounds, hashes, commit SHA and
full root SHA. A live authenticated pin/compare is still required before use.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import sqlite3
import zlib
from lts_research.config import ConfigError, check
from lts_research.lts.source_reconstruction import (VerifiedTree, Refusal, VALID, MAX_ENTRIES, components,
    git_hash, oid, locate, tree_root)

APPLICATION=0x4c545350
VERSION=1
MAX_RAW=64_000_000
MAX_PACKED=16_000_000
MAX_COMMIT=1_000_000
MAX_DB=96_000_000
SLOTS=('main','previous','wiki')
SCHEMA={
    'anchors': '''CREATE TABLE anchors (revision TEXT PRIMARY KEY, previous TEXT NOT NULL, root TEXT NOT NULL, commit_object BLOB NOT NULL, packed BLOB NOT NULL, raw_size INTEGER NOT NULL, raw_hash TEXT NOT NULL, packed_hash TEXT NOT NULL)''',
    'slots': '''CREATE TABLE slots (slot TEXT PRIMARY KEY CHECK(slot IN ('main','previous','wiki')), revision TEXT NOT NULL REFERENCES anchors(revision))''',
}

# Keep the v1 three-slot format readable. A successful transaction introducing a
# single historical progress checkpoint is the only v2 schema migration.
PROGRESS_VERSION=2
PROGRESS_SCHEMA="""CREATE TABLE progress (singleton INTEGER PRIMARY KEY CHECK(singleton=1), base TEXT NOT NULL, goal TEXT NOT NULL, revision TEXT NOT NULL, previous TEXT NOT NULL, root TEXT NOT NULL, commit_object BLOB NOT NULL, packed BLOB NOT NULL, raw_size INTEGER NOT NULL, raw_hash TEXT NOT NULL, packed_hash TEXT NOT NULL, metadata_hash TEXT NOT NULL)"""
SCHEMA_V2={**SCHEMA, 'progress':PROGRESS_SCHEMA}


@dataclass(frozen=True)
class HistoricalProgress:
    base: str
    goal: str
    snapshot: VerifiedTree
    record_digest: str

    @property
    def identity(self):
        return (self.base,self.goal,self.snapshot.revision,self.record_digest)


def progress_hash(base,goal,rev,prev,root):
    try:
        return digest(" ".join(oid(x) for x in (base,goal,rev,prev,root)).encode("ascii"))
    except (Refusal,TypeError,UnicodeError) as exc:
        raise ConfigError("Invalid historical progress identity.") from exc


def digest(b): return hashlib.sha256(b).hexdigest()


def encode_tree(snapshot):
    check(isinstance(snapshot,VerifiedTree),'Require verified public snapshot.')
    try:
        check(git_hash(b'commit',snapshot.commit_object)==oid(snapshot.revision)
              and len(snapshot.commit_object)<=MAX_COMMIT and snapshot.commit_object.startswith(b'tree '+oid(snapshot.root).encode()+b'\n')
              and tree_root(snapshot.entries)==snapshot.root,'Public snapshot integrity failure.')
        rows=[]; total=0
        def walk(node,prefix=b''):
            nonlocal total
            for name,child in sorted(node.items(),key=lambda x:x[0]):
                path=prefix+name; components(path)
                if isinstance(child,dict): mode,kind,h=b'040000',b'tree',tree_root(child)
                else: mode,h=child; kind=VALID.get(mode); check(kind and kind!=b'tree','Invalid anchor mode.')
                row=mode+b' '+kind+b' '+oid(h).encode()+b'\t'+path+b'\0'
                total+=len(row); check(total<=MAX_RAW and len(rows)<MAX_ENTRIES,'Public anchor exceeds byte or entry budget.'); rows.append(row)
                if isinstance(child,dict): walk(child,path+b'/')
        walk(snapshot.entries)
        raw=b''.join(rows); packed=zlib.compress(raw,6)
        check(len(packed)<=MAX_PACKED,'Public anchor exceeds compressed byte budget.')
        return raw,packed
    except (Refusal,UnicodeError,RecursionError,TypeError) as exc:
        raise ConfigError('Invalid public anchor snapshot.') from exc


def decode_tree(raw):
    check(isinstance(raw,bytes) and len(raw)<=MAX_RAW and (not raw or raw.endswith(b'\0')),'Incomplete public anchor tree.')
    node={}; seen=set(); dirs={}
    try:
        for row in raw.split(b'\0')[:-1]:
            meta,tab,path=row.partition(b'\t'); fields=meta.split()
            check(tab and len(fields)==3 and path not in seen,'Duplicate or malformed public anchor path.'); seen.add(path)
            check(len(seen)<=MAX_ENTRIES,'Public anchor entry limit exceeded.')
            mode,kind,h=fields; check(VALID.get(mode)==kind,'Invalid public anchor mode.'); h=oid(h.decode('ascii'))
            parts=components(path); parent=locate(node,parts[:-1],create=True); name=parts[-1]
            if kind==b'tree':
                check(isinstance(parent.setdefault(name,{}),dict),'Public anchor directory collision.'); dirs[path]=h
            else:
                check(name not in parent,'Public anchor path collision.'); parent[name]=(mode,h)
        # Explicit directory entries shall match their real child trees; the
        # root check alone would otherwise ignore tampered directory metadata.
        for path,h in dirs.items(): check(tree_root(locate(node,components(path)))==h,'Public anchor subtree hash mismatch.')
        return node
    except (Refusal,UnicodeError,RecursionError,TypeError) as exc:
        raise ConfigError('Invalid public anchor tree.') from exc


def bounded_unpack(packed,size):
    check(isinstance(packed,bytes) and len(packed)<=MAX_PACKED and type(size)is int and 0<=size<=MAX_RAW,'Invalid public anchor byte bounds.')
    try:
        decoder=zlib.decompressobj(); raw=decoder.decompress(packed,size+1)
        check(len(raw)==size and decoder.eof and not decoder.unconsumed_tail and not decoder.unused_data,'Incomplete or oversized public anchor payload.')
        return raw
    except zlib.error as exc: raise ConfigError('Corrupt public anchor payload.') from exc


class PublicAnchors:
    def __init__(self,path):
        self.path=Path(path).absolute()
        check(self.path==self.path.resolve() and self.path.parent.is_dir() and not self.path.is_symlink(),'Invalid public anchor location.')

    @contextmanager
    def _db(self,*,create=False,progress=False):
        fresh=False
        if self.path.exists():
            check(self.path.is_file() and not self.path.is_symlink() and self.path.stat().st_size<=MAX_DB,'Invalid public anchor database.')
        elif not create:
            yield None; return
        else:
            # Reserve only this new dedicated cache; do not initialize another
            # existing file (including an interrupted or unrelated empty DB).
            try:
                fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600); os.close(fd); fresh=True
            except FileExistsError:
                raise ConfigError('Public anchor database appeared concurrently. Retry a later round.')
        for suffix in ('-journal','-wal','-shm'):
            side=Path(str(self.path)+suffix)
            check(not side.is_symlink() and (not side.exists() or (side.is_file() and side.stat().st_size<=MAX_DB)), 'Invalid public anchor sidecar.')
        try:
            with closing(sqlite3.connect(self.path,timeout=5)) as db:
                db.execute('PRAGMA trusted_schema=OFF'); db.execute('PRAGMA foreign_keys=ON')
                check(db.execute('PRAGMA journal_mode').fetchone()[0]=='delete', 'Unexpected public anchor journal mode.')
                db.execute('BEGIN IMMEDIATE')
                if fresh:
                    db.execute(f'PRAGMA application_id={APPLICATION}'); db.execute(f'PRAGMA user_version={VERSION}')
                    for sql in SCHEMA.values(): db.execute(sql)
                app=db.execute('PRAGMA application_id').fetchone()[0]; version=db.execute('PRAGMA user_version').fetchone()[0]
                schema={name:sql for name,sql in db.execute("SELECT name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")}
                check(app==APPLICATION and ((version==VERSION and schema==SCHEMA)
                      or (version==PROGRESS_VERSION and schema==SCHEMA_V2)),
                      'Unrecognized public anchor database; left unchanged.')
                if progress and version==VERSION:
                    db.execute(PROGRESS_SCHEMA); db.execute(f'PRAGMA user_version={PROGRESS_VERSION}')
                    version=PROGRESS_VERSION
                page=db.execute('PRAGMA page_size').fetchone()[0]
                check(db.execute('PRAGMA page_count').fetchone()[0]*page<=MAX_DB,'Public anchor storage budget exceeded.')
                db.execute(f'PRAGMA max_page_count={MAX_DB//page}')
                n=db.execute('SELECT COUNT(*) FROM anchors').fetchone()[0]
                check(n<=len(SLOTS),'Public anchor count exceeds retention bound.')
                slots=dict(db.execute('SELECT slot,revision FROM slots'))
                check(set(slots)<=set(SLOTS) and set(slots.values())=={x[0] for x in db.execute('SELECT revision FROM anchors')},'Invalid public anchor ownership/retention metadata.')
                if version==PROGRESS_VERSION:
                    lengths=db.execute('SELECT singleton,length(base) FROM progress').fetchall()
                    check(not lengths or lengths==[(1,40)], 'Invalid historical progress base bounds.')
                    rows=db.execute('SELECT singleton,base FROM progress').fetchall()
                    check(not rows or rows==[(1,slots.get('main'))],
                          'Historical progress is not bound to retained main.')
                try:
                    yield db
                    db.commit()
                except BaseException:
                    db.rollback(); raise
        except (sqlite3.Error,OSError) as exc: raise ConfigError('Public anchor cache unavailable; no alternative route.') from exc

    def slots(self):
        with self._db() as db:
            return dict(db.execute('SELECT slot,revision FROM slots')) if db is not None else {}

    def _read(self,db,rev):
        rev=oid(rev)
        # Check lengths before fetching any BLOB from SQLite. Tampered cache
        # cannot force allocation of arbitrary large record bytes.
        sizes=db.execute('SELECT length(commit_object),length(packed),raw_size FROM anchors WHERE revision=?',(rev,)).fetchone()
        if sizes is None: return None
        check(0<sizes[0]<=MAX_COMMIT and 0<=sizes[1]<=MAX_PACKED and 0<=sizes[2]<=MAX_RAW,'Public anchor stored byte bounds exceeded.')
        prev,root,obj,packed,size,rawhash,packhash=db.execute('SELECT previous,root,commit_object,packed,raw_size,raw_hash,packed_hash FROM anchors WHERE revision=?',(rev,)).fetchone()
        try:
            prev,root=oid(prev),oid(root)
            check(digest(packed)==packhash,'Public anchor compressed hash mismatch.')
            raw=bounded_unpack(packed,size); check(digest(raw)==rawhash,'Public anchor expanded hash mismatch.')
            entries=decode_tree(raw)
            check(git_hash(b'commit',obj)==rev and obj.startswith(b'tree '+root.encode()+b'\n') and tree_root(entries)==root,'Public anchor exact commit/tree mismatch.')
            return VerifiedTree(prev,rev,root,entries,obj)
        except (Refusal,TypeError,UnicodeError) as exc: raise ConfigError('Invalid stored public anchor.') from exc

    def load(self,rev):
        with self._db() as db: return self._read(db,rev) if db is not None else None

    def _read_progress(self,db):
        version=db.execute('PRAGMA user_version').fetchone()[0]
        if version==VERSION: return None
        sizes=db.execute('SELECT length(commit_object),length(packed),raw_size,length(base),length(goal),length(revision),length(previous),length(root),length(raw_hash),length(packed_hash),length(metadata_hash) FROM progress WHERE singleton=1').fetchone()
        if sizes is None: return None
        check(0<sizes[0]<=MAX_COMMIT and 0<=sizes[1]<=MAX_PACKED and type(sizes[2]) is int and 0<=sizes[2]<=MAX_RAW
              and sizes[3:]==(40,40,40,40,40,64,64,64), 'Historical progress stored byte bounds exceeded.')
        base,goal,rev,prev,root,obj,packed,size,rawhash,packhash,meta=db.execute(
            'SELECT base,goal,revision,previous,root,commit_object,packed,raw_size,raw_hash,packed_hash,metadata_hash FROM progress WHERE singleton=1').fetchone()
        try:
            check(progress_hash(base,goal,rev,prev,root)==meta and len({base,goal,rev})==3 and prev!=rev,
                  'Historical progress identity mismatch.')
            check(digest(packed)==packhash,'Historical progress compressed hash mismatch.')
            raw=bounded_unpack(packed,size)
            check(digest(raw)==rawhash,'Historical progress expanded hash mismatch.')
            entries=decode_tree(raw)
            check(git_hash(b'commit',obj)==rev and obj.startswith(b'tree '+root.encode()+b'\n')
                  and tree_root(entries)==root,'Historical progress exact commit/tree mismatch.')
            return HistoricalProgress(base,goal,VerifiedTree(prev,rev,root,entries,obj),digest((meta+rawhash+packhash).encode("ascii")))
        except (Refusal,TypeError,UnicodeError) as exc:
            raise ConfigError('Invalid stored historical progress.') from exc

    def load_progress(self,expected_base):
        with self._db() as db:
            if db is None: return None
            old=db.execute("SELECT revision FROM slots WHERE slot='main'").fetchone()
            check((old[0] if old else None)==expected_base,'Public anchor changed concurrently. Retry a later round.')
            return self._read_progress(db)

    def save_progress(self,base,goal,snapshot,*,expected=None):
        """Only an exact validated intermediate, never an official anchor slot."""
        raw,packed=encode_tree(snapshot);rev=snapshot.revision;prev=snapshot.previous;root=snapshot.root
        meta=progress_hash(base,goal,rev,prev,root)
        check(len({base,goal,rev})==3 and prev!=rev,'Historical progress cannot be current main or its goal.')
        with self._db(progress=True) as db:
            check(db is not None,'Historical progress requires retained main.')
            old=db.execute("SELECT revision FROM slots WHERE slot='main'").fetchone()
            check(old==(base,),'Historical progress base changed concurrently.')
            prior=self._read_progress(db)
            check((prior.identity if prior else None)==expected,
                  'Historical progress changed concurrently. Retry a later round.')
            check(prev==(prior.snapshot.revision if prior else base),
                  'Historical progress must extend the exact previous segment.')
            db.execute('INSERT OR REPLACE INTO progress VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                (1,base,goal,rev,prev,root,snapshot.commit_object,packed,len(raw),digest(raw),digest(packed),meta))
            confirmed=self._read_progress(db)
            check(confirmed is not None and confirmed.identity[:3]==(base,goal,rev)
                  and confirmed.snapshot.commit_object==snapshot.commit_object and confirmed.snapshot.root==root,
                  'Historical progress readback failure.')
            stored=db.execute('SELECT raw_size,raw_hash,packed_hash,packed FROM progress WHERE singleton=1').fetchone()
            check(stored==(len(raw),digest(raw),digest(packed),packed),'Historical progress byte readback failure.')
        return confirmed.identity

    def save(self,slot,snapshot,*,expected_current=None):
        check(slot in ('main','wiki'),'Invalid public anchor slot.')
        raw,packed=encode_tree(snapshot); rev=snapshot.revision
        with self._db(create=True) as db:
            old=db.execute('SELECT revision FROM slots WHERE slot=?',(slot,)).fetchone()
            check((old[0] if old is not None else None)==expected_current or (old is not None and old[0]==rev),
                  'Public anchor changed concurrently. Retry a later round.')
            prior=self._read(db,rev)
            if prior is None:
                db.execute('INSERT INTO anchors VALUES (?,?,?,?,?,?,?,?)',(rev,snapshot.previous,snapshot.root,snapshot.commit_object,packed,len(raw),digest(raw),digest(packed)))
            else:
                check(prior.root==snapshot.root and prior.commit_object==snapshot.commit_object and tree_root(prior.entries)==snapshot.root
                      and db.execute('SELECT raw_hash FROM anchors WHERE revision=?',(rev,)).fetchone()[0]==digest(raw),'Conflicting public anchor bytes.')
            # Read back exact candidate before rotating pointers. Atomic SQLite
            # rollback preserves previous anchors on any failure.
            confirmed=self._read(db,rev)
            check(confirmed is not None and confirmed.root==snapshot.root and confirmed.commit_object==snapshot.commit_object,'Public anchor readback failure.')
            stored=db.execute('SELECT raw_size,raw_hash,packed_hash,packed FROM anchors WHERE revision=?',(rev,)).fetchone()
            check(stored[:2]==(len(raw),digest(raw)) and digest(stored[3])==stored[2]
                  and (prior is not None or stored[2:]==(digest(packed),packed)),'Public anchor byte readback failure.')
            if slot=='main' and old is not None and old[0]!=rev:
                if db.execute('PRAGMA user_version').fetchone()[0]==PROGRESS_VERSION:
                    # Never silently delete corrupted evidence. On a valid main
                    # advance retirement is in the same atomic transaction.
                    self._read_progress(db)
                    db.execute('DELETE FROM progress')
                db.execute('INSERT OR REPLACE INTO slots VALUES (?,?)',('previous',old[0]))
            db.execute('INSERT OR REPLACE INTO slots VALUES (?,?)',(slot,rev))
            db.execute('DELETE FROM anchors WHERE revision NOT IN (SELECT revision FROM slots)')
            check(db.execute('SELECT COUNT(*) FROM anchors').fetchone()[0]<=len(SLOTS),'Public anchor retention exceeded.')
        return dict(revision=rev,root=snapshot.root,stored=True,slot=slot)
