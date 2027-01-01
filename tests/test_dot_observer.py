"""Synthetic Dot coordinator; no model, network, proof compiler or publish calls."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.memory import dot_observer as obs, dot_vault, shared, round_index
from lts_research import onboarding, project
from lts_research.evaluation import observer_store
from lts_research.cli import main
from lts_research.config import parse
from lts_research.ledger import canonical, digest
from lts_research.store import Store

REV = 'a'*40
SKILL = 'b'*64


class DotObserver(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.install('project')
        self.enterContext(patch('subprocess.Popen', side_effect=AssertionError('No live adapters')))

    def install(self, name):
        root = self.base / name
        onboarding.install(root, {})
        dot_vault.bind(root, 'Example/lts-research-vault', 123)
        return root

    def enable(self, root=None):
        with Store(project.settings(root or self.root)) as db:
            db.bind(dict(profileId='deep-research'), action='select')

    def cli(self, *argv, root=None, expected=0):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            self.assertEqual(main(['--project', str(root or self.root), 'dot-observer', *argv]), expected, err.getvalue())
        return parse(out.getvalue()) if expected == 0 else err.getvalue()

    def write(self, name, row, root=None):
        file = (root or self.root) / name
        file.parent.mkdir(exist_ok=True, parents=True)
        data = canonical(row) + b'\n'
        file.write_bytes(data)
        return digest(data)

    def records(self, *, key='1'*24, target='catalogue/example.R1.H2', root=None):
        root = root or self.root
        opening = dict(version=1, id=key, target=target, family='graph', upstream=REV, engine=REV,
                       started=100, profile='research-five', kind='step', difficulty=50, budgetSeconds=900,
                       method='baseline', selectionPolicy='shadow', experiment=None)
        art = root/'proofs'/f'{target.split("/")[-1]}.lean'
        body = b'example : True := trivial\n'
        art.write_bytes(body)
        skill = [dict(name='template/finite-certificates', version=SKILL)]
        agents = [dict(slot=1, role='lead', model='gpt-6.2-sol', effort='high', recommended=skill,
                       chosen=skill, used=skill), dict(slot=2, role='proof_reviewer', model='gpt-6.2-sol',
                       effort='high', recommended=None, chosen=[], used=[])]
        closed = dict(version=1, id=key, ended=200, outcome='completed', researchSeconds=70,
                      infraSeconds=20, tokens=None, agents=agents, strategistReport=None,
                      artifacts=[dict(resultId="2"*24, file=f'proofs/{art.name}', sha256=digest(body), kind='proof', checkpointSha256=None)])
        return opening, closed

    def begin_close(self, opening, closed, root=None):
        for stage, row in [('begin', opening), ('close', closed)]:
            path = f'experiments/{stage}.json'
            self.write(path, row, root)
            self.assertTrue(self.cli(stage, path, root=root)['recorded'])
            self.assertFalse(self.cli(stage, path, root=root)['recorded'])

    def receipt(self, opening, closed, kind, *, pr=None, root=None):
        review = dict(author=1, reviewer=2) if kind == 'independent-verified' else None
        sha = closed['artifacts'][0]['sha256']
        row = dict(kind=kind, artifactSha256=sha, source=obs.SOURCE[kind], review=review, pr=pr,
                   sourceReceiptSha256='c'*64)
        if kind == 'lean-pass':
            row = dict(kind='local-lts-check', digest=sha, status='completed', exitCode=0, passed=True,
                       localVerdict={'verdict': 'accepted'}, messages='')
        elif kind in ('submitted', 'merged'):
            row['github'] = 'open' if kind == 'submitted' else 'merged'
        elif kind in ('accepted', 'rejected'):
            row['verdict'] = kind
        sha_evidence = self.write('reports/evidence.json', row, root)
        event = dict(version=1, round=opening['id'], artifactSha256=sha, kind=kind, observedAt=201,
                     source=obs.SOURCE[kind], evidenceSha256=sha_evidence, review=review, pr=pr)
        self.write('reports/event.json', event, root)
        return event

    def event(self, *, root=None, expected=0):
        return self.cli('event', 'reports/event.json', '--evidence-file', 'reports/evidence.json', '--confirmed',
                        root=root, expected=expected)

    def test_round_evidence_dedup_and_separate_verdicts(self):
        with Store(project.settings(self.root)) as db:
            db.bind(dict(profileId="quick-research"), action="select")
        self.assertFalse(self.cli('status')['enabled'])
        self.assertFalse((self.root/'vault/observer.sqlite').exists())
        self.cli('new-id', expected=1)
        self.enable()
        opening, closed = self.records()
        self.begin_close(opening, closed)
        self.receipt(opening, closed, 'independent-verified')
        self.assertTrue(self.event()['recorded'])
        self.assertFalse(self.event()['recorded'])
        self.receipt(opening, closed, 'lean-pass')
        self.assertTrue(self.event()['recorded'])
        pr = dict(number=12, url='https://github.com/lefttosolve2/open-math-agents/pull/12',
                  path=closed['artifacts'][0]['file'], head=REV, merge=None)
        self.receipt(opening, closed, 'merged', pr=dict(pr, merge=REV))
        self.event(expected=1)
        self.receipt(opening, closed, 'submitted', pr=pr)
        self.assertTrue(self.event()['recorded'])
        self.receipt(opening, closed, 'merged', pr=dict(pr, merge=REV))
        self.assertTrue(self.event()['recorded'])
        report = self.cli('status')['metrics']
        self.assertEqual(report['outcomes']['merged'], 1)
        self.assertEqual(report['outcomes']['accepted'], 0)
        self.assertEqual(report['outcomes']['independent-verified'], 1)
        self.assertEqual(report['outcomes']['lean-pass'], 1)
        self.assertIsNone(report['tokens'])
        self.assertEqual(report['independentlyVerifiedByKind']['proof'], 1)
        self.assertFalse(report['ranking'])
        self.assertEqual(report['researchSeconds'], 70)
        self.assertEqual(report['infraSeconds'], 20)
        self.receipt(opening, closed, 'accepted', pr=pr)
        self.assertTrue(self.event()['recorded'])
        self.assertEqual(self.cli('status')['metrics']['outcomes']['accepted'], 1)
        # Native samples and promotion tables are untouched.
        with observer_store.database(self.root) as db:
            self.assertEqual(observer_store.load(db, 'samples'), [])
            self.assertEqual(observer_store.load(db, 'versions'), [])

    def test_optional_proof_progress_reuse_advice_and_restore(self):
        from lts_research.research import proof_progress
        from lts_research.skills import strategy_policy
        self.enable()
        strategy_policy.configure(self.root, {"mode": "lead"})
        evidence = None
        for i in (1, 3):
            opening, closed = self.records(key=str(i)*24)
            opening["started"], closed["ended"] = i*100, i*100+100
            closed["artifacts"][0]["kind"] = "observation"
            evidence = closed["artifacts"][0]["sha256"]
            closed["proofProgress"] = dict(routeSha256="a"*64, firstMissingBefore="b"*64,
                firstMissingAfter="b"*64, closed=[], evidenceClass="bounded-example",
                scopeSha256="c"*64, evidenceSha256=evidence)
            self.begin_close(opening, closed)
        access = obs.permissions(self.root)
        self.assertEqual(obs.progress_advice(self.root, access, opening["target"], REV)["action"],
                         "consider-method-switch")
        self.assertIsNone(obs.progress_advice(self.root, access, opening["target"], "0"*40))
        self.assertIsNone(obs.progress_advice(self.root, dict(access, learning="off"), opening["target"], REV))
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(main(["--project", str(self.root), "strategy", "preview",
                opening["target"], "--gap", "stall", "--proof-progress", REV]), 0)
        self.assertFalse(parse(output.getvalue())["proofProgress"]["dot"]["applied"])
        report = self.cli("status")["metrics"]["proofProgress"]
        self.assertEqual(report["reportedClosed"], 0)
        self.assertIsNone(report["reviewedEvidenceClosed"])

        # Genuine independently reviewed progress supersedes the bounded streak.
        opening, closed = self.records(key="5"*24)
        opening["started"], closed["ended"] = 500, 600
        artifact = self.root/closed["artifacts"][0]["file"]
        artifact.write_bytes(b"example : True := by trivial\n")
        closed["artifacts"][0].update(resultId="6"*24, sha256=digest(artifact.read_bytes()))
        closed["proofProgress"] = dict(routeSha256="a"*64, firstMissingBefore="b"*64,
            firstMissingAfter="d"*64, closed=["b"*64], evidenceClass="general-proof",
            scopeSha256="e"*64, evidenceSha256=closed["artifacts"][0]["sha256"])
        self.write("experiments/begin.json", opening)
        self.cli("begin", "experiments/begin.json")
        bad = deepcopy(closed)
        bad["proofProgress"]["evidenceSha256"] = "0"*64
        self.write("experiments/close.json", bad)
        self.cli("close", "experiments/close.json", expected=1)
        self.write("experiments/close.json", closed)
        self.cli("close", "experiments/close.json")
        self.assertIsNone(obs.progress_advice(self.root, access, opening["target"], REV))
        self.assertEqual(self.cli("status")["metrics"]["proofProgress"]["reportedClosed"], 1)
        self.assertIsNone(self.cli("status")["metrics"]["proofProgress"]["reviewedEvidenceClosed"])
        event = self.receipt(opening, closed, "independent-verified")
        event["observedAt"] = 601
        self.write("reports/event.json", event)
        self.event()
        self.assertEqual(self.cli("status")["metrics"]["proofProgress"]["reviewedEvidenceClosed"], 1)
        packet = self.cli("export", opening["id"])
        other = self.install("progress-restore")
        self.enable(other)
        self.write("experiments/restore.json", {k: packet[k] for k in ("vault", "id", "files")} | dict(head=REV), other)
        self.cli("restore", "experiments/restore.json", "--confirmed", root=other)
        self.assertEqual(self.cli("status", root=other)["metrics"]["proofProgress"]["reviewedEvidenceClosed"], 1)
        self.assertEqual(self.cli("export", opening["id"], root=other)["files"], packet["files"])

    def test_exact_artifact_receipt_and_vault_round_restore(self):
        self.enable()
        opening, closed = self.records()
        self.begin_close(opening, closed)
        self.receipt(opening, closed, 'lean-pass')
        (self.root/'reports/evidence.json').write_text('{}')
        self.event(expected=1)
        self.receipt(opening, closed, 'lean-pass')
        self.event()
        export = self.cli('export', opening['id'])
        self.assertIn('Dot ', export['indexLine'])
        initial = round_index.VERSION + '\n'
        self.write('experiments/index.json', dict(id=opening['id'], index=initial, pages={}))
        patch = self.cli('plan-index', 'experiments/index.json')
        shard = round_index.page(opening['id'])
        self.assertIn(export['indexLine'], patch[shard])
        self.write('experiments/index.json', dict(id=opening['id'], index=patch['README.md'], pages={shard: patch[shard]}))
        self.assertEqual(self.cli('plan-index', 'experiments/index.json')[shard], patch[shard])
        record_path = f'rounds/{opening["id"]}/record.json'
        row = shared.extract(record_path, export['files'][record_path]['text'])
        self.assertEqual(row['origin'], obs.ORIGIN)
        self.assertIsNone(row['tokens'])
        self.assertEqual(row['verification'], 'unconfirmed')
        # Round and events are immutable, recovery does not require local original proof files.
        other = self.install('restore')
        self.enable(other)
        packet = {k: export[k] for k in ('vault', 'id', 'files')} | dict(head=REV)
        self.write('experiments/restore.json', packet, other)
        self.cli('restore', 'experiments/restore.json', '--confirmed', root=other)
        self.cli('restore', 'experiments/restore.json', '--confirmed', root=other)
        self.assertEqual(self.cli('status', root=other)['metrics'], self.cli('status')['metrics'])
        self.assertEqual(self.cli('export', opening['id'], root=other)['files'], export['files'])
        packet['files'][record_path]['text'] += ' '
        self.write('experiments/restore.json', packet, other)
        self.cli('restore', 'experiments/restore.json', '--confirmed', root=other, expected=1)
        changed = dict(closed, ended=201)
        self.write('experiments/close.json', changed)
        self.cli('close', 'experiments/close.json', expected=1)

    def test_lean_requires_explicit_check_and_rejects_admitted_declarations(self):
        self.enable()
        opening, closed = self.records()
        self.begin_close(opening, closed)
        row = self.receipt(opening, closed, 'lean-pass')
        sha = row['artifactSha256']
        native = dict(kind='local-diagnostic', digest=sha, status='completed', exitCode=0, passed=True)
        audit = canonical(dict(severity='information', data="'Candidate.main' depends on axioms: [propext, Quot.sound]")).decode()
        warning = canonical(dict(severity='warning', data="declaration uses 'sorry'")).decode()

        def observe(evidence, expected=0):
            row['evidenceSha256'] = self.write('reports/evidence.json', evidence)
            self.write('reports/event.json', row)
            return self.event(expected=expected)

        observe(dict(native, messages=audit+'\n'+warning), expected=1)
        observe(dict(native, messages=''), expected=1)
        observe(dict(native, kind='local-lts-check', localVerdict={'verdict': 'rejected'}, messages=audit), expected=1)
        observe(dict(sourceSha256=sha, status='completed', exitCode=0, messages=''), expected=1)
        observe(dict(native, messages=audit.replace('Quot.sound', 'sorryAx')), expected=1)
        observe(dict(native, messages=audit.replace('Quot.sound', 'untrustedAxiom')), expected=1)
        self.assertEqual(self.cli('status')['metrics']['outcomes']['lean-pass'], 0)
        self.assertTrue(observe(dict(sourceSha256=sha, status='completed', exitCode=0, messages=audit))['recorded'])
        self.assertFalse(observe(dict(native, messages=audit))['recorded'])
        # Guarded exact candidate receipts remain accepted without raw logs;
        # their distinct checked digest and real checker receipt are mandatory.
        guard = dict(kind='lean-pass', artifactSha256=sha, checkedSha256='d'*64,
                     checkerReceiptSha256='e'*64, guard='ok', status='completed', exitCode=0,
                     axioms=['propext', 'Classical.choice', 'Quot.sound'])
        self.assertFalse(observe(guard)['recorded'])
        observe(dict(guard, messages=warning), expected=1)

    def test_full_vault_inventory_can_be_restored_with_per_file_bounds(self):
        self.enable()
        opening, closed = self.records()
        self.begin_close(opening, closed)
        sha = closed['artifacts'][0]['sha256']
        # Populate a realistic, valid full inventory without making 510 separate
        # CLI invocations. Export and restoration use the real CLI entry point.
        with observer_store.database(self.root, write=True) as db:
            for i in range(1, obs.INVENTORY_LIMIT - 1):
                pr = dict(number=i, url=f'https://github.com/lefttosolve2/open-math-agents/pull/{i}',
                          path=closed['artifacts'][0]['file'], head=REV, merge=None)
                row = dict(version=1, round=opening['id'], artifactSha256=sha, kind='submitted', observedAt=201,
                           source='github', evidenceSha256='c'*64, receiptSha256='d'*64, review=None, pr=pr)
                obs.append_event(db, row, opening, closed)
        packet = self.cli('export', opening['id'])
        packet = {k: packet[k] for k in ('vault', 'id', 'files')} | dict(head=REV)
        self.assertEqual(len(packet['files']), obs.INVENTORY_LIMIT)
        self.assertGreater(len(canonical(packet)), obs.LIMIT)
        other = self.install('restore-large')
        self.enable(other)
        path = 'experiments/restore.json'
        self.write(path, packet, other)
        self.assertEqual(self.cli('restore', path, '--confirmed', root=other)['events'], 510)
        self.assertEqual(self.cli('status', root=other)['metrics'], self.cli('status')['metrics'])
        self.cli('restore', path, '--confirmed', root=other)
        # An aggregate packet is not permission to enlarge an individual file.
        key = f'rounds/{opening["id"]}/report.md'
        raw = b' ' * (obs.LIMIT + 1)
        packet['files'][key] = dict(sha256=digest(raw), text=raw.decode())
        self.write(path, packet, other)
        self.assertIn('Changed private observation file', self.cli('restore', path, '--confirmed', root=other, expected=1))

    def test_cohorts_never_mix_repeated_roots_or_unknown_actuals(self):
        opening, closed = self.records()
        opening['experiment'] = dict(name='method-v1', axis='method', arm='control', control='baseline', candidate='alternate')
        rows = []
        for i, arm in enumerate(('control','candidate','candidate','control')):
            a, c = deepcopy(opening), deepcopy(closed)
            a['id'] = c['id'] = f'{i+1:024x}'
            a['target'] = f'catalogue/root{i}'
            a['experiment']['arm'] = arm
            a['method'] = a['experiment'][arm]
            rows.append((a,c))
        rows[2][0]['target'] = rows[0][0]['target'] + '.R1.H2'
        rows[3][1]['agents'][0]['used'] = None
        result = obs.comparisons(rows, [])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['excludedRepeated'], 2)
        self.assertEqual(result[0]['arms']['candidate']['roots'], 1)
        self.assertEqual(result[0]['arms']['control']['roots'], 0)
        self.assertFalse(result[0]['readyForReview'])
        self.assertFalse(result[0]['applied'])

    def test_no_secrets_or_guessed_review_and_close_time(self):
        self.enable()
        opening, closed = self.records()
        self.write('experiments/begin.json', opening)
        self.cli('begin', 'experiments/begin.json')
        bad = deepcopy(closed)
        bad['agents'][0]['model'] = 'ghp_sensitive'
        self.write('experiments/close.json', bad)
        self.cli('close', 'experiments/close.json', expected=1)
        bad = dict(closed, researchSeconds=90, infraSeconds=20)
        self.write('experiments/close.json', bad)
        self.cli('close', 'experiments/close.json', expected=1)
        self.write('experiments/close.json', closed)
        self.cli('close', 'experiments/close.json')
        evidence = self.receipt(opening, closed, 'independent-verified')
        evidence['review']['reviewer'] = 1
        self.write('reports/event.json', evidence)
        self.event(expected=1)
        self.assertEqual(self.cli('status')['metrics']['outcomes']['independent-verified'], 0)
