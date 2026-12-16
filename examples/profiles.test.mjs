// Documentation checks. No integrations are started and no profile is applied.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const { schemaVersion, profiles } = JSON.parse(readFileSync(new URL('profiles.json', import.meta.url)));
const operations = {
  snapshot: ['problem.search', 'atlas.list'],
  hawktalk: ['problem.search'],
  'wiki-mcp': ['problem.brief', 'problem.failures', 'lemma.search', 'lemma.read', 'atlas.target'],
  'wiki-http': ['atlas.list', 'lemma.search', 'lemma.read'],
  'lts-cli': ['preview.frontier', 'preview.search'],
  'github-evidence': ['verification.read']
};
const local = new Set(['snapshot', 'hawktalk']);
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
  assert.equal(schemaVersion, 1);
  assert.deepEqual(Object.keys(profiles).sort(), ['cli-preview', 'offline', 'research', 'wiki-only']);
  for (const [name, profile] of Object.entries(profiles)) {
    assert.equal(typeof profile.network, 'boolean');
    assert.ok(['none', 'vault-read', 'vault'].includes(profile.storage));
    assert.ok(['off', 'observe', 'advise'].includes(profile.learning));
    if (profile.learning !== 'off') assert.equal(profile.storage, 'vault');
    assert.ok(['compact', 'full', 'native'].includes(profile.output));
    assert.equal(new Set(profile.providers).size, profile.providers.length);
    for (const id of profile.providers) assert.ok(Object.hasOwn(operations, id), id);
    for (const [op, ids] of Object.entries(profile.routes)) {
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

test('removing Hawktalktech leaves the documented local snapshot alternative', () => {
  const p = structuredClone(profiles.research);
  assert.deepEqual(choices(p, 'scout', 'problem.search'), ['hawktalk', 'snapshot']);
  p.providers = p.providers.filter(id => id !== 'hawktalk');
  assert.deepEqual(choices(p, 'scout', 'problem.search'), ['snapshot']);
  p.routes['problem.search'] = [];
  assert.deepEqual(choices(p, 'scout', 'problem.search'), []);
});

test('network denial retains local choices and cannot widen a role', () => {
  const p = { ...profiles.research, network: false };
  assert.deepEqual(choices(p, 'scout', 'atlas.list'), ['snapshot']);
  assert.deepEqual(choices(p, 'researcher', 'lemma.read'), []);
  assert.deepEqual(choices(p, 'reviewer', 'atlas.list'), []);
  assert.equal(profiles.offline.network, false);
  assert.deepEqual(profiles.offline.providers, ['snapshot']);
});

test('preview, guidance and official evidence stay separate', () => {
  const p = profiles.research;
  assert.deepEqual(choices(p, 'lead', 'verification.read'), ['github-evidence']);
  assert.deepEqual(choices(p, 'formalizer', 'verification.read'), []);
  assert.ok(p.roles.formalizer.skills.includes('lean4/draft'));
  assert.ok(Object.keys(profiles['cli-preview'].routes).every(op => op.startsWith('preview.')));
  for (const profile of Object.values(profiles)) {
    assert.ok(Object.keys(profile.routes).every(op => !op.startsWith('lean.')));
  }
});
