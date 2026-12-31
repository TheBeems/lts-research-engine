"""Synthetic private sources; all structural advice remains offline and unverified."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import sqlite3

from lts_research.memory import dot_vault, shared
from lts_research.research import research_notes, structural_recall as sr, witness_contract
from lts_research.config import ConfigError
from lts_research.ledger import canonical
from lts_research.skills.strategy_evidence import packet
from tests.test_shared import Source, CFG, P, ROW
from tests.test_witness_contract import EXAMPLE, EXTENDED

NOTES = dict(claim="Declared infinite family", blocker="Check quotient lift", next="Construct exact pins")
REV = "b" * 40
FAMILY = "catalogue/example"
ATLAS = dict(kind="method-refuted", obligation=EXAMPLE["proofObligations"][0]["claim"],
             scope="Residue model of odd states", assumptions=["positive and odd"], remaining=["Check actual orbit"])


def contract():
    return dict(deepcopy(EXTENDED), obstructions=[deepcopy(ATLAS)])


class Structure(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        for name in (".lts", "vault", "proofs", "experiments"):
            (self.root/name).mkdir()
        (self.root/".lts/shared.json").write_bytes(canonical(CFG))
        self.src = Source()

    def add(self, name, target=FAMILY, w=None, *, case=None, stage="unverified"):
        row = dict(ROW, id=name, target=target, tokens=None, revision=REV)
        path=f"rounds/{name}/"
        self.src.add("research-vault",path+"record.json",canonical(row)+b"\n")
        text = dict(approach="Witness return", finding="Example", gap="Repeat", next="Test", lemmas="unknown")
        note = research_notes.build(row, dict(lead="Private non-structural content", review="Separate review"), text,
                                    stage, "Exact mathematical contract", witness=w, counterexample=case)
        self.src.add("research-vault",path+"research.json",canonical(note)+b"\n")

    def advance(self, head):
        old=self.src.heads["research-vault"]
        self.src.heads["research-vault"]=head
        self.src.trees[head]=dict(self.src.trees[old])

    def sync(self):
        return shared.sync(self.root,CFG,self.src)

    def query(self, query="residue successor", **kw):
        return sr.preview(self.root,P,FAMILY,query,**kw)

    def test_optional_v2_atlas_and_v1_legacy(self):
        valid = contract()
        self.assertEqual(witness_contract.validate(valid), valid)
        for bad in (dict(valid, version=1), dict(valid, obstructions=[dict(ATLAS, kind="family-impossible")]),
                    dict(valid, obstructions=[dict(ATLAS, obligation="Different claim")]),
                    dict(valid, obstructions=[ATLAS, ATLAS]),dict(valid, obstructions=[dict(ATLAS, assumptions=["Bearer private"])])):
            with self.assertRaises(ConfigError):
                witness_contract.validate(bad)
        impossible = dict(ATLAS, kind="family-impossible")
        proved = dict(valid, proofObligations=[dict(valid["proofObligations"][0], status="proved"),
                                              valid["proofObligations"][1]], obstructions=[impossible])
        with self.assertRaises(ConfigError):
            witness_contract.validate(proved)
        proved["resultSha256"] = "e"*64
        self.assertEqual(witness_contract.validate(proved),proved)
        f = sr.fingerprint(EXAMPLE, {"target":FAMILY})
        self.assertEqual(f["obstructions"][0]["kind"],"refuted-obligation")
        self.assertEqual(f["horizon"],"unknown")
        other=sr.fingerprint(dict(EXAMPLE,sourceSha256="e"*64),{"target":"another"})
        self.assertEqual(f["structureSha256"],other["structureSha256"])
        self.assertNotEqual(f["fingerprintSha256"],other["fingerprintSha256"])

    def test_native_incremental_metadata_no_network_and_invalidation(self):
        self.add("a", w=contract())
        self.add("b")
        self.sync()
        before=self.src.reads
        with patch.object(sr, "_native_fingerprint", side_effect=AssertionError("unchanged cache should not decode")):
            self.sync()
        self.assertEqual(self.src.reads,before)
        with patch.object(shared, "Remote", side_effect=AssertionError("must stay offline")):
            r=self.query(current=EXTENDED)
        self.assertEqual(len(r["candidates"]),1)
        c=r["candidates"][0]
        self.assertTrue(c["reviewRequired"])
        self.assertFalse(c["verified"])
        self.assertEqual(c["source"]["revision"],REV)
        self.assertEqual(c["assumptions"]["matchingDeclared"],["n > 0, n odd","positive and odd","none"])
        self.assertEqual(c["obstructionAtlas"][0]["kind"],"method-refuted")
        self.assertEqual(c["remainingObligations"],[dict(claim="all steps",declaredStatus="open")])
        self.assertEqual(packet({"privateStructure":r})["cards"],[])
        self.assertFalse(r["frontier"]["exhaustive"])
        self.assertEqual(r["frontier"]["remaining"][0]["exceptions"],["Check actual orbit"])
        self.assertEqual(self.query()["candidates"][0]["assumptions"]["comparison"],"unknown")
        self.assertFalse(sr.preview(self.root,dict(storage="none"),FAMILY,"residue")["candidates"])
        self.assertFalse(self.query("nonexistentword")["candidates"])
        self.assertFalse(self.query("nonstructural")["candidates"])
        self.assertEqual(len(self.query("",atlas_only=True)["candidates"]),1)
        self.advance("9"*40)
        del self.src.trees["9"*40]["rounds/a/record.json"]
        del self.src.trees["9"*40]["rounds/a/research.json"]
        self.sync()
        self.assertFalse(self.query()["candidates"])

    def test_native_cache_migration_and_corrupt_candidate(self):
        self.add("a",w=contract())
        self.sync()
        with closing(shared.cache(self.root,CFG,write=True)) as db,db:
            db.execute(f"DROP TABLE {sr.ROWS}")
            db.execute(f"DROP TABLE {sr.TERMS}")
        self.assertFalse(self.query()["candidates"])
        before=self.src.reads
        self.sync()
        self.assertEqual(self.src.reads,before)
        self.assertTrue(self.query()["candidates"])
        with closing(shared.cache(self.root,CFG,write=True)) as db,db:
            db.execute(f"UPDATE {sr.ROWS} SET data=?",(b"{}",))
        self.assertFalse(self.query()["candidates"])

    def test_optional_index_failure_does_not_block_archive_sync(self):
        self.add("a",w=contract())
        with patch.object(sr,"sync_cached",side_effect=sqlite3.OperationalError("unavailable")):
            self.assertEqual(self.sync()["fetched"],1)
        self.assertTrue(research_notes.recall(self.root,P,FAMILY))
        self.assertFalse(self.query()["candidates"])

    def test_rank_bounded_and_explicit_missing_premises(self):
        for i in range(8):
            w=contract()
            w["transformations"]=[dict(w["transformations"][0],guard="special input accepted" if i==0 else "positive and odd")]
            # Retain the declaration as a source for comparison even when
            # the actual transformation guard changed.
            self.add(f"q{i}",w=w,target=FAMILY if i==0 else f"catalogue/other{i}")
        self.sync()
        r=self.query(current=EXTENDED)
        self.assertLessEqual(len(r["candidates"]),3)
        self.assertEqual(r,self.query(current=EXTENDED))
        self.assertGreater(r["omitted"],0)
        self.assertLessEqual(len(canonical(r)),sr.LIMIT)
        # A current contract with a different exact guard cannot validate it.
        different=deepcopy(EXTENDED)
        different["transformations"][0]["guard"]="new guard"
        r=self.query(current=different)
        self.assertTrue(all(c["assumptions"]["notDeclaredInQuery"] for c in r["candidates"]))

    def test_explicit_gap_retrieval_not_overridden_by_generic_current_contract(self):
        self.add("generic",FAMILY,w=contract())
        for name,description,guard in (("crown","crown halfcell","adjacent distinct pins"),
                                       ("forcing","same forcing clock","actual integer trajectory")):
            w=dict(deepcopy(EXAMPLE),
                   witnessSpace={"type":description,"domain":guard},
                   observations=[dict(name=name,definition=description,range="finite",rangeEvidence="fixture")],
                   transformations=[dict(name=name,kind="reduction",rule=description,guard=guard,loss="open")],
                   proofObligations=[dict(claim="exact scope",status="open",evidence="fixture")],
                   scope=description)
            self.add(name,"catalogue/"+name,w=w)
        self.sync()
        for term in ("crown","forcing"):
            r=self.query(term,current=EXTENDED)
            self.assertEqual(r["queryMode"],"explicit")
            self.assertEqual([c["source"]["target"] for c in r["candidates"]],["catalogue/"+term])
            self.assertTrue(r["candidates"][0]["assumptions"]["notDeclaredInQuery"])
        self.assertFalse(self.query("unknownmechanism",current=EXTENDED)["candidates"])
        typed=self.query("",current=EXTENDED)
        self.assertEqual(typed["queryMode"],"typed")
        self.assertEqual(typed["candidates"][0]["source"]["target"],FAMILY)

    def test_atlas_uses_reviewed_exact_hypothesis_not_family_disproof(self):
        step="example.R1.H2"
        self.add("review",step,case=dict(steps=[step],confirmation="independent",evidence="Explicit refutation"),stage="reviewed")
        self.sync()
        c=self.query("",atlas_only=True)["candidates"][0]["obstructionAtlas"][0]
        self.assertEqual(c["kind"],"reviewed-counterexample")
        self.assertEqual(c["steps"],[step])

    def test_dot_only_confirmed_restored_packet_and_reindex(self):
        dot_vault.bind(self.root,CFG["repo"],CFG["id"])
        body=b"example : True := trivial\n"
        (self.root/"proofs/demo.lean").write_bytes(body)
        r=dot_vault.prepare(self.root,FAMILY,REV,REV,"proofs/demo.lean",NOTES,witness=contract())
        key=r["sha256"]
        path=f"vault/dot-connector/inbox/{key}.json"
        f=self.root/path
        f.parent.mkdir()
        f.write_bytes(Path(r["packet"]).read_bytes())
        self.assertFalse(self.query()["candidates"])
        with self.assertRaises((ConfigError,OSError)):
            sr.index_restored(self.root,key,path)
        result=dot_vault.restore(self.root,key,FAMILY,REV,path)
        self.assertTrue(result["structureIndexed"])
        self.assertTrue(sr.index_restored(self.root,key,path,target=FAMILY,upstream=REV))
        c=self.query()["candidates"][0]
        self.assertEqual(c["source"]["checkpointSha256"],key)
        self.assertEqual(c["source"]["stage"],"unverified")
        self.assertEqual(c["source"]["path"],dot_vault.PREFIX+key+".json")
        self.assertFalse(c["verified"])
        # Exact restored bytes are rechecked only for shortlisted hits.
        Path(result["path"]).write_text("changed")
        self.assertFalse(self.query()["candidates"])

    def test_optional_index_failure_is_not_restore_failure(self):
        dot_vault.bind(self.root, CFG["repo"],CFG["id"])
        (self.root/"proofs/demo.lean").write_text("example : True := trivial")
        r=dot_vault.prepare(self.root,FAMILY,REV,REV,"proofs/demo.lean",NOTES,witness=contract())
        key=r["sha256"]
        f=self.root/f"vault/dot-connector/inbox/{key}.json"
        f.parent.mkdir()
        f.write_bytes(Path(r["packet"]).read_bytes())
        with patch.object(sr, "index_restored", side_effect=sqlite3.OperationalError("busy")):
            result=dot_vault.restore(self.root,key,FAMILY,REV,f.relative_to(self.root).as_posix())
        self.assertTrue(result["restored"])
        self.assertFalse(result["structureIndexed"])


class StrategyIntegration(TestCase):
    def setUp(self):
        from lts_research import onboarding
        self.root=Path(self.enterContext(TemporaryDirectory())).resolve()/"project"
        onboarding.install(self.root,{})
        dot_vault.bind(self.root,CFG["repo"],CFG["id"])
        (self.root/"proofs/demo.lean").write_text("example : True := trivial")
        r=dot_vault.prepare(self.root,FAMILY,REV,REV,"proofs/demo.lean",NOTES,witness=contract())
        key=r["sha256"]
        p=self.root/f"vault/dot-connector/inbox/{key}.json"
        p.parent.mkdir()
        p.write_bytes(Path(r["packet"]).read_bytes())
        dot_vault.restore(self.root,key,FAMILY,REV,p.relative_to(self.root).as_posix())

    def cli(self,*args,payload=None):
        from argparse import Namespace
        from contextlib import redirect_stdout
        from io import BytesIO,StringIO
        from lts_research.cli import main
        out=StringIO()
        with redirect_stdout(out),patch("sys.stdin",Namespace(buffer=BytesIO(canonical(payload)))):
            self.assertEqual(main(["--project",str(self.root),*args]),0,args)
        import json
        return json.loads(out.getvalue())

    def test_native_and_dot_preview_no_public_evidence_and_shadow_isolation(self):
        result=self.cli("strategy","preview",FAMILY,"--witness-query","residue")
        self.assertEqual(result["privateStructure"]["status"],"disabled")
        self.cli("strategy","configure","shadow")
        result=self.cli("strategy","preview",FAMILY,"--witness-query","residue","--evidence")
        self.assertTrue(result["privateStructure"]["candidates"])
        self.assertEqual(result["theoremEvidence"]["cards"],[])
        self.assertFalse(result["privateStructure"]["applied"])
        self.assertTrue(result["privateStructure"]["evaluationOnly"])
        ctx=dict(route="step",kind="known",target="example",revision=REV,domain="algebra",
                 gap="residue",phase="opening",budget=300,mix="fixed")
        payload=dict(context=ctx,initial=dict(methods={"lead":["lts-witness-preservation"]},prediction="lemma"))
        # Starts with a native shadow plan never fetch the new private hints.
        with patch("lts_research.evaluation.strategy_log.start",return_value={"applied":False}),patch.object(
                sr,"preview",side_effect=AssertionError("must retain frozen evidence")):
            self.assertNotIn("privateStructure",self.cli("strategy","start","20261230-demo","1",payload=payload))
        self.cli("strategy","configure","lead")
        with patch("lts_research.evaluation.strategy_log.start",side_effect=lambda *a,**k:{"applied":False}):
            self.assertTrue(self.cli("strategy","start","20261230-demo","1",payload=payload)
                            ["privateStructure"]["candidates"])
            with patch.object(sr,"preview",side_effect=sqlite3.OperationalError("unavailable")):
                self.assertEqual(self.cli("strategy","start","20261230-demo","1",payload=payload)
                                 ["privateStructure"]["status"],"unavailable")
            with patch.object(sr,"preview",side_effect=AssertionError("control A receives no fresh hints")):
                self.assertNotIn("privateStructure",self.cli("strategy","start","20261230-demo","1",
                                                            "--test","AB",payload=payload))


    def test_recognized_previous_skill_bytes_only(self):
        from lts_research import onboarding
        replacements={
            ".agents/skills/lts-skill-selection/SKILL.md":
                ("   For a structural match to an admitted private witness, use the optional\n"
                 "   [structural recall and obstruction atlas](references/structural-history.md).\n"
                 "   Keep declared premises and independently established premises separate.\n"
                 "   For a substantive result or decisive failed route, optionally preserve a\n"
                 "   short WST v2 contract if its actual witness structure is established or\n"
                 "   precisely scoped. Missing structure never blocks research or delivery.\n",""),
            ".agents/skills/lts-skill-selection/references/workflow.md":
                (" The optional private\n"
                 "   [structural recall](structural-history.md) compares admitted witness\n"
                 "   contracts and obstruction boundaries without changing the selection.\n"
                 "   Do not copy private cards into the public theorem packet.",""),
            ".agents/skills/lts-witness-preservation/references/contract.md": ("",""),
        }
        for name, (extra, replacement) in replacements.items():
            path=self.root/name
            raw=path.read_bytes()
            if name in ('.agents/skills/lts-arithmetic-tensor/SKILL.md', '.agents/skills/lts-arithmetic-tensor/references/index.md', '.agents/skills/lts-mathematical-research/SKILL.md', '.agents/skills/lts-skill-selection/SKILL.md', '.agents/skills/lts-skill-selection/references/strategist.md'):
                start = raw.index(b"   For `gln-bounded-deficit`")
                end = raw.index(b"   These routes require a concrete gap", start)
                raw = raw[:start] + raw[end:]
                self.assertIn(onboarding.digest(raw), onboarding.managed_files()[name])
            if name in ('.agents/skills/lts-skill-selection/SKILL.md', '.agents/skills/lts-witness-preservation/SKILL.md', '.agents/skills/lts-research-triage/SKILL.md'):
                start = raw.index(b"Describe the actual gap beyond")
                end = raw.index(b"If the gap is equal observations", start)
                raw = raw[:start] + raw[end:]
                self.assertIn(onboarding.digest(raw), onboarding.managed_files()[name])
            if extra:
                old=raw.replace(extra.encode(),replacement.encode())
            else:
                old=raw.split(b"\n\n## Optional obstruction declarations (version 2)")[0]
            self.assertIn(onboarding.digest(old), onboarding.managed_files()[name],name)
            path.write_bytes(old)
        self.assertFalse(onboarding.migration_plan(self.root,{})[1])
        for name in replacements:
            path=self.root/name
            path.write_bytes(path.read_bytes()+b"\ncustom edit")
        self.assertTrue(set(replacements)<=set(onboarding.migration_plan(self.root,{})[1]))
