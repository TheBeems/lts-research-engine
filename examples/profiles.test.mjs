// Documentation checks. No integrations are started and no profile is applied.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const { schemaVersion, profiles } = JSON.parse(readFileSync(new URL('../lts_research/templates/profiles.json', import.meta.url)));
const run = JSON.parse(readFileSync(new URL('run.json', import.meta.url)));
const operations = {
  sqlite: ['problem.search'],
  snapshot: ['problem.search', 'atlas.list'],
  hawktalk: ['problem.search'],
  'wiki-mcp': ['problem.brief', 'problem.failures', 'lemma.search', 'lemma.read', 'atlas.target'],
  'wiki-http': ['atlas.list', 'lemma.search', 'lemma.read'],
  'lts-cli': ['preview.frontier', 'preview.search'],
  'github-evidence': ['verification.read']
};
const local = new Set(['snapshot', 'sqlite', 'hawktalk']);
const guides = new Set([
  'template/research-triage', 'template/mathematical-research',
  'template/earlier-together-inside', 'template/arithmetic-tensor-geometry',
  'template/finite-certificates', 'template/proof-architecture',
  'template/lean-formalization', 'template/research-progress', 'lean4/draft', 'lean4/review'
]);

// Model only the static intersection described in docs/modules.md.
function choices(profile, role, operation) {
  if (!profile.roles[role]?.operations.includes(operation)) return [];
  return (profile.routes[operation] ?? []).filter(id =>
    profile.providers.includes(id) && (profile.network || local.has(id)));
}

test('the design examples use the documented interface', () => {
  assert.equal(schemaVersion, 2);
  assert.deepEqual(Object.fromEntries(Object.entries(profiles).map(([id, p]) => [id, p.name])), {
    'quick-research': 'Quick research', 'deep-research': 'Deep research', formalization: 'Formalization'
  });
  for (const [name, profile] of Object.entries(profiles)) {
    assert.ok(!('teamId' in profile || 'researchMode' in profile || 'searchStrategy' in profile));
    assert.equal(profile.localLean.enabled, false);
    assert.equal(profile.localLean.backend, 'lean-lsp-mcp');
    for (const role of profile.localLean.roles) assert.ok(Object.hasOwn(profile.roles, role));
    assert.equal(typeof profile.network, 'boolean');
    assert.ok(['none', 'vault-read', 'vault'].includes(profile.storage));
    assert.ok(['off', 'observe', 'advise'].includes(profile.learning));
    if (profile.learning !== 'off') assert.equal(profile.storage, 'vault');
    assert.ok(['compact', 'full', 'adaptive', 'native'].includes(profile.output));
    assert.equal(new Set(profile.providers).size, profile.providers.length);
    for (const id of profile.providers) assert.ok(Object.hasOwn(operations, id), id);
    for (const [op, ids] of Object.entries(profile.routes)) {
      assert.ok(!op.startsWith('lean.'));
      assert.equal(new Set(ids).size, ids.length);
      for (const id of ids) assert.ok(operations[id]?.includes(op), name + ' ' + id + ' ' + op);
      assert.ok(Object.values(profile.roles).some(role => role.operations.includes(op)), op);
    }
    for (const [role, grants] of Object.entries(profile.roles)) {
      for (const op of grants.operations) assert.ok(choices(profile, role, op).length, op);
      for (const skill of grants.skills) assert.ok(guides.has(skill), skill);
    }
  }
});

test('the run example uses independent choices and a valid template', () => {
  assert.deepEqual(run, {
    schemaVersion: 2, profileId: 'quick-research', teamId: 'balanced',
    researchMode: 'focused', searchStrategy: 'one-proof-away'
  });
  assert.equal(profiles[run.profileId].name, 'Quick research');
});
