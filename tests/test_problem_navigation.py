"""Private navigation contract: exact source evidence, safe derived updates."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO, BytesIO, TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from lts_research.memory import problem_navigation as nav, shared, dot_vault, dot_observer
from lts_research.research import research_notes
from lts_research import onboarding, project
from lts_research.memory.archive_remote import HISTORY, MAIN, blob_id
from lts_research.cli import main
from lts_research.ledger import canonical, digest
from lts_research.config import ConfigError, parse
from lts_research.store import Store

REPO = "Example/lts-research-vault"
REV = "a"*40
ROOT = "arxiv-2509.13432"
TARGET = ROOT+".R1.H2"


class Navigation(TestCase):
    def setUp(self):
        self.objects = {HISTORY:{},MAIN:{}}
        self.repo = REPO

    def add(self, branch, path, data):
        self.objects[branch][path] = data if isinstance(data,bytes) else canonical(data)+b"\n"

    def tree(self, branch):
        return {k:blob_id(v) for k,v in self.objects[branch].items()}

    def read(self, branch,path):
        return self.objects[branch][path]

    def apply(self, files):
        self.objects[HISTORY].update(files)

    def plan(self):
        return nav.backfill(self.tree(HISTORY),self.tree(MAIN),self.read,self.repo)

    def row(self,key,target):
        return dict(id=key,target=target,ended="2026-01-01T10:00:00+00:00",tokens=None,
                    verification="unconfirmed",outcome="partial",failure="unknown",next="verify lift",
                    method="reduction",lemmas=[])

    def observed(self):
        key="b"*24
        a=dict(version=1,id=key,target="catalogue/"+ROOT+"/R1/H2",family="graph",upstream=REV,
               engine=REV,started=100,profile="research-five",kind="step",difficulty=None,budgetSeconds=900,
               method="baseline",selectionPolicy="lead",experiment=None)
        c=dict(version=1,id=key,ended=200,outcome="completed",researchSeconds=30,infraSeconds=10,tokens=None,
               agents=[dict(slot=1,role="lead",model="model",effort="high",recommended=None,chosen=[],used=[]),
                       dict(slot=2,role="proof_reviewer",model="model",effort="high",recommended=None,chosen=[],used=[])],
               artifacts=[dict(resultId="c"*24,file="proofs/"+TARGET+".R1.lean",sha256="d"*64,kind="reduction",checkpointSha256=None),
                          dict(resultId="e"*24,file="experiments/generic-result.json",sha256="7"*64,kind="reduction",checkpointSha256=None),
                          dict(resultId="f"*24,file="proofs/other-problem.R1.lean",sha256="8"*64,kind="reduction",checkpointSha256=None)],
               strategistReport=None)
        row=dot_observer.round_record(a,c,dict(repo=REPO,id=7,branch=HISTORY))
        self.apply(shared.round_files(row))
        e=dict(version=1,round=key,artifactSha256="d"*64,kind="independent-verified",observedAt=201,source="independent-review",
               evidenceSha256="e"*64,receiptSha256="f"*64,review=dict(author=1,reviewer=2),pr=None)
        def event(row):
            raw=canonical(row)+b"\n"
            self.add(HISTORY,f"supplements/{key}/dot-observer-{digest(raw)}.json",raw)
        event(e)
        event(dict(e,artifactSha256="7"*64))
        event(dict(e,artifactSha256="8"*64))
        pr=dict(number=42,url="https://github.com/lefttosolve2/open-math-agents/pull/42",path="reductions/"+TARGET+".R1.lean",head=REV,merge=None)
        event(dict(e,kind="submitted",source="github",review=None,pr=pr))
        event(dict(e,kind="merged",source="github",review=None,pr=dict(pr,merge=REV)))
        # A fabricated status without its exact submitted head is unmapped.
        event(dict(e,kind="accepted",source="lts",review=None,pr=dict(pr,head="9"*40)))
        # Later local check exercises the same incremental planner native writers use.
        raw=canonical(dict(e,kind="lean-pass",source="local-lean",review=None))+b"\n"
        return {f"supplements/{key}/dot-observer-{digest(raw)}.json":raw}

    def test_backfill_lossless_and_exact_status(self):
        for target in ("catalogue/"+ROOT+"/R1/H2","reductions/"+TARGET+".lean","extra/"+ROOT+"/R1.H2",TARGET):
            self.assertEqual(nav.root_of(target),ROOT)
            self.assertEqual(shared.identity(target),(ROOT,("R1","H2")))
        self.assertIsNone(nav.root_of("../"+TARGET))
        self.assertIsNone(nav.root_of("discovery"))
        self.assertNotEqual(nav.slug("con"),"con")
        legacy = (nav.LEGACY_MARK+"\n# Previous detailed catalogue\n").encode()
        for path in ("PROBLEMS.md","NOTES.md"):
            self.add(HISTORY,path,legacy)
        self.add(HISTORY,"README.md",b"# Vault\nRound pages kept.\n")
        self.add(HISTORY,"PROBLEMS-0001.md",legacy)
        self.add(HISTORY,"rounds/historical/record.json",self.row("historical","old"))
        row=self.row("a"*24,TARGET)
        self.apply(shared.round_files(row))
        note=research_notes.build(row,dict(review="independent check"),
                                  dict(approach="exact certificate",finding="counterexample",gap="remaining leaves",
                                       next="test another hypothesis",lemmas="unknown"),"reviewed","topic",
                                  counterexample=dict(steps=[TARGET],confirmation="independent",evidence="certificate checked"))
        self.add(HISTORY,f"rounds/{row['id']}/research.json",note)
        later = self.observed()
        self.add(MAIN,"evidence/reductions/"+TARGET+"/archive.json",
                 dict(path="reductions/"+TARGET+".lean",sha256="a"*64,status="reviewed",review="approved"))
        before={p:b for p,b in self.objects[HISTORY].items()}
        plan=self.plan()
        self.assertEqual(plan["problems"],1)
        self.assertIn("rounds/historical/record.json",plan["unmapped"])
        self.assertEqual(plan["files"]["PROBLEMS-legacy.md"],legacy)
        self.assertFalse(set(plan["files"])&{p for p in before if p.startswith(("rounds/","supplements/"))})
        doc=parse(plan["files"][nav.root_path(ROOT)])
        self.assertEqual(sum(nav.verified_core(c) for c in doc["entries"]),1)
        verified=next(c for c in doc["entries"] if nav.verified_core(c))
        self.assertEqual(verified["target"],"proofs/"+TARGET+".R1.lean")
        self.assertEqual(verified["openingTarget"],"catalogue/"+ROOT+"/R1/H2")
        self.assertEqual(verified["targetScope"],"exact")
        unresolved=[c for c in doc["entries"] if c.get("targetScope")=="unresolved"]
        self.assertEqual(len(unresolved),2)
        self.assertTrue(all(c["target"] is None and c["root"]==ROOT for c in unresolved))
        self.assertIn(b"Unresolved artifact target",plan["files"][nav.root_path(ROOT).replace("index.json","README.md")])
        self.assertTrue(any(nav.negative(c) for c in doc["entries"]))
        self.assertIn("merged",[e.get("event") for e in doc["entries"]])
        self.assertNotIn("accepted",[e.get("event") for e in doc["entries"]])
        self.assertTrue(all(e["source"]["sha256"]==digest(self.read(e["source"]["branch"],e["source"]["path"])) for e in doc["entries"]))
        self.apply(plan["files"])
        self.assertEqual(self.objects[HISTORY]["PROBLEMS-0001.md"],before["PROBLEMS-0001.md"])
        self.assertEqual(self.plan()["files"],{})
        increment=nav.incremental(self.tree(HISTORY),self.read,REPO,later)
        self.assertEqual(increment["status"],"ready")
        event=next(c for c in parse(increment["files"][nav.root_path(ROOT)])["entries"] if c.get("event")=="lean-pass")
        self.assertEqual(event["target"],"proofs/"+TARGET+".R1.lean")
        self.assertEqual(event["targetScope"],"exact")
        self.apply(later|increment["files"])
        self.assertEqual(self.plan()["files"],{})

    def test_pending_packet_coverage_uses_only_tree_metadata(self):
        """LTS risk: raw checkpoints are missed or counted again after projection."""
        key = "c"*64
        path = dot_vault.PREFIX + key + ".json"
        self.add(HISTORY, path, b"opaque")
        plan = self.plan()
        directory = parse(plan["files"][nav.GLOBAL])
        self.assertEqual(directory["pendingDot"], [path])
        self.add(HISTORY, "rounds/"+dot_vault.checkpoint_id(key)+"/record.json", b"{}")
        self.assertEqual(nav.global_doc(self.tree(HISTORY), None, [], [])["pendingDot"], [])

    def test_history_pages_preserve_identity(self):
        """LTS risk: splitting a growing dossier must not drop or duplicate old evidence."""
        from unittest.mock import patch
        with patch.object(nav, "PART_BYTES", 550):
            for i in range(1, 5):
                self.apply(shared.round_files(self.row(str(i)*24, TARGET)))
            self.apply(self.plan()["files"])
            path = nav.root_path(nav.root_of(TARGET))
            raw = self.objects[HISTORY][path]
            self.assertIn(b'"parts"', raw)
            doc = nav.read_document(self.tree(HISTORY), self.read, raw)
            self.assertEqual(len(doc["entries"]), 4)
            addition = shared.round_files(self.row("5"*24, TARGET))
            delta = nav.incremental(self.tree(HISTORY), self.read, REPO, addition)
            self.apply(addition | delta["files"])
            self.assertFalse(self.plan()["files"])
            self.assertEqual(len(nav.read_document(self.tree(HISTORY), self.read,
                                                   self.objects[HISTORY][path])["entries"]), 5)

    def test_incremental_only_affected_root_and_stale_recovery(self):
        for key,target in (("1"*24,TARGET),("2"*24,"oeis-A123456.R1")):
            self.apply(shared.round_files(self.row(key,target)))
        self.apply(self.plan()["files"])
        new_row=self.row("3"*24,"proofs/"+TARGET+".R1.lean")
        addition=shared.round_files(new_row)
        result=nav.incremental(self.tree(HISTORY),self.read,REPO,addition)
        class NativeSource:
            repo=REPO
            def blob(_,sha,limit=nav.MAX_SOURCE):
                return next(raw for raw in self.objects[HISTORY].values() if blob_id(raw)==sha)
        native=shared.indexed_files(NativeSource(),new_row,self.tree(HISTORY))
        self.assertEqual(native,addition | result["files"])
        self.assertEqual(result["status"],"ready")
        self.assertIn(nav.root_path(ROOT),result["files"])
        self.assertNotIn(nav.root_path("oeis-a123456"),result["files"])
        self.apply(addition | result["files"])
        self.assertEqual(self.plan()["files"],{})
        self.apply(shared.round_files(self.row("4"*24,"new.R1")))
        self.assertEqual(nav.incremental(self.tree(HISTORY),self.read,REPO,{})["status"],"stale; backfill")
        self.apply(self.plan()["files"])
        self.assertEqual(self.plan()["files"],{})
        # A missing machine directory does not interfere with original round archiving.
        del self.objects[HISTORY][nav.GLOBAL]
        self.assertFalse(nav.incremental(self.tree(HISTORY),self.read,REPO,addition)["files"])

    def test_connector_cli_exact_bytes_no_writes(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()/"project"
            onboarding.install(root,{})
            dot_vault.bind(root,REPO,7)
            with Store(project.settings(root)) as db:
                db.bind(dict(profileId="deep-research"),action="select")
            self.apply(shared.round_files(self.row("1"*24,TARGET)))
            def objects(branch):
                return {p:dict(sha256=digest(raw),text=raw.decode()) for p,raw in self.objects[branch].items() if nav.source_kind(branch,p)}
            row=dict(vault=dict(repo=REPO,id=7),head=REV,mainHead=REV,mode="backfill",history=objects(HISTORY),main={},prior={},
                     inventory=nav.inventory(HISTORY,self.tree(HISTORY)))
            packet=root/"experiments/plan.json"
            def run(expected,confirmed=True):
                packet.write_bytes(canonical(row))
                buffer=BytesIO()
                stream=TextIOWrapper(buffer,encoding="utf-8")
                with patch("subprocess.Popen",side_effect=AssertionError("no network")), redirect_stdout(stream), redirect_stderr(StringIO()) as err:
                    args=["--project",str(root),"archive","navigation-plan","experiments/plan.json"]
                    if confirmed:
                        args.append("--confirmed")
                    self.assertEqual(main(args),expected,err.getvalue())
                    stream.flush()
                    return parse(buffer.getvalue()) if expected==0 else err.getvalue()
            result=run(0)
            self.assertFalse(result["applied"])
            self.assertFalse((root/"problems").exists())
            self.assertIn(nav.root_path(ROOT),result["files"])
            initial=dict(row)
            self.apply({p:v["text"].encode() for p,v in result["files"].items()})
            prior={p:dict(sha256=digest(raw),text=raw.decode()) for p,raw in self.objects[HISTORY].items()
                   if p in ("PROBLEMS.md","NOTES.md",nav.GLOBAL,nav.root_path(ROOT),nav.root_path(ROOT).replace("index.json","README.md"))}
            new=shared.round_files(self.row("2"*24,"extra/"+ROOT+"/R1/H2"))
            row.update(mode="incremental",history={},prior=prior,
                       new={p:dict(sha256=digest(raw),text=raw.decode()) for p,raw in new.items()})
            inc=run(0)
            self.assertEqual(inc["status"],"ready")
            self.assertIn(nav.root_path(ROOT),inc["files"])
            self.assertFalse(set(new)&set(inc["files"]))
            row.clear()
            row.update(initial)
            run(1,False)
            k=next(iter(row["history"]))
            row["history"][k]["text"]+=" "
            run(1)
