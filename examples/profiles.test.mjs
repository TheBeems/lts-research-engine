// Documentation checks. No integrations are started and no profile is applied.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const { schemaVersion, profiles } = JSON.parse(readFileSync(new URL('../lts_research/templates/profiles.json', import.meta.url)));
const run = JSON.parse(readFileSync(new URL('run.json', import.meta.url)));
const teamIds = ['solo', 'balanced', 'advanced'];
const modes = ['quick', 'focused', 'persistent'];
const strategies = [
  'quick-wins', 'one-proof-away', 'counterexample', 'finite-certified', 'own-tree-close',
  'lemma-transfer', 'high-impact', 'reuse-close', 'balanced'
];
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

test('a personal copy preserves independent module, guide and output choices in JSON', () => {
  const source = profiles['deep-research'];
  const p = structuredClone(source);
  p.name = 'My number theory setup';
  p.providers = p.providers.filter(id => id !== 'hawktalk');
  p.roles.researcher.skills = p.roles.researcher.skills.filter(id => id !== 'template/arithmetic-tensor-geometry');
  p.storage = 'vault-read';
  p.learning = 'off';
  p.output = 'compact';
  const saved = JSON.parse(JSON.stringify(p));
  assert.deepEqual(saved, p);
  assert.deepEqual(choices(saved, 'scout', 'problem.search'), ['sqlite', 'snapshot']);
  saved.providers = saved.providers.filter(id => id !== 'sqlite');
  assert.deepEqual(choices(saved, 'scout', 'problem.search'), ['snapshot']);
  saved.routes['problem.search'] = [];
  assert.deepEqual(choices(saved, 'scout', 'problem.search'), []);
  assert.deepEqual(choices(source, 'scout', 'problem.search'), ['hawktalk', 'sqlite', 'snapshot']);
  assert.ok(source.roles.researcher.skills.includes('template/arithmetic-tensor-geometry'));
  assert.equal(source.storage, 'vault');
});

test('324 combinations keep module grants independent of team, mode and strategy', () => {
  const library = { ...profiles, personal: {
    name: 'Manual', network: false, storage: 'none', learning: 'off', output: 'compact',
    providers: [], routes: {}, roles: {}
  }};
  const records = [];
  for (const profileId of Object.keys(library)) {
    for (const researchMode of modes) {
      for (const searchStrategy of strategies) {
        for (const teamId of teamIds) records.push({ ...run, profileId, teamId, researchMode, searchStrategy });
      }
    }
  }
  const saved = JSON.parse(JSON.stringify({ library, records }));
  const expectedSearch = {
    'quick-research': ['researcher', ['sqlite', 'snapshot']],
    'deep-research': ['scout', ['hawktalk', 'sqlite', 'snapshot']],
    formalization: ['lead', ['sqlite', 'snapshot']],
    personal: ['scout', []]
  };
  assert.equal(new Set(saved.records.map(r => JSON.stringify(r))).size, 324);
  for (const { profileId, teamId, researchMode, searchStrategy } of saved.records) {
    const profile = saved.library[profileId];
    const [role, sources] = expectedSearch[profileId];
    assert.deepEqual(choices(profile, role, 'problem.search'), sources);
    assert.equal(leanState(profile, role, { allowed: true, ready: true }), 'off');
    assert.ok(!('teamId' in profile || 'researchMode' in profile || 'searchStrategy' in profile));
    assert.ok(teamIds.includes(teamId) && modes.includes(researchMode) && strategies.includes(searchStrategy));
  }
});

test('network denial retains local choices and cannot widen a role', () => {
  const p = { ...profiles['deep-research'], network: false };
  assert.deepEqual(choices(p, 'scout', 'atlas.list'), ['snapshot']);
  assert.deepEqual(choices(p, 'researcher', 'lemma.read'), []);
  assert.deepEqual(choices(p, 'reviewer', 'atlas.list'), []);
});

test('CLI previews can be selected independently of guidance and official evidence', () => {
  const p = structuredClone(profiles.formalization);
  p.providers.push('lts-cli');
  for (const op of operations['lts-cli']) {
    p.routes[op] = ['lts-cli'];
    assert.deepEqual(choices(p, 'lead', op), []);
    p.roles.lead.operations.push(op);
    assert.deepEqual(choices(p, 'lead', op), ['lts-cli']);
    assert.deepEqual(choices(p, 'formalizer', op), []);
  }
  assert.deepEqual(choices(p, 'lead', 'verification.read'), ['github-evidence']);
  assert.deepEqual(choices(p, 'formalizer', 'verification.read'), []);
  assert.ok(p.roles.formalizer.skills.includes('lean4/draft'));
  for (const profile of Object.values(profiles)) {
    assert.ok(Object.keys(profile.routes).every(op => !op.startsWith('lean.')));
  }
});

// Illustrate the decision table only. This check never probes or starts a backend.
function leanState(profile, role, { imported = false, allowed = false, ready = false } = {}) {
  const config = profile.localLean;
  if (!config || imported || config.enabled === false || config.enabled === undefined) return 'off';
  if (config.enabled !== true) throw new TypeError('Expected boolean localLean.enabled');
  if (!allowed || !profile.roles[role] || !config.roles.includes(role)) return 'blocked';
  if (!ready || !['lean-lsp-mcp', 'lean-tools-mcp'].includes(config.backend)) return 'unavailable';
  return 'available';
}

test('Lean needs an explicit local opt-in, permission, eligible role and available backend', () => {
  const permitted = { allowed: true, ready: true };
  for (const p of Object.values(profiles)) {
    for (const role of Object.keys(p.roles)) assert.equal(leanState(p, role, permitted), 'off');
  }
  const p = structuredClone(profiles.formalization);
  assert.equal(leanState({ ...p, localLean: undefined }, 'formalizer', permitted), 'off');
  p.localLean.enabled = 'true';
  assert.throws(() => leanState(p, 'formalizer', permitted), TypeError);
  p.localLean.enabled = true;
  assert.equal(leanState(p, 'formalizer', { ...permitted, imported: true }), 'off');
  assert.equal(leanState(p, 'formalizer', { ready: true }), 'blocked');
  assert.equal(leanState(p, 'reviewer', permitted), 'blocked');
  assert.equal(leanState(p, 'formalizer', { allowed: true }), 'unavailable');
  assert.equal(leanState(p, 'formalizer', permitted), 'available');
  assert.deepEqual(choices(p, 'formalizer', 'verification.read'), []);
  assert.deepEqual(choices(p, 'lead', 'verification.read'), ['github-evidence']);
  p.localLean.enabled = false;
  assert.equal(leanState(p, 'formalizer', permitted), 'off');
});
