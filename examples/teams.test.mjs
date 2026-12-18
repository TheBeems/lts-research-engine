// Static examples only. No Codex session, adapter, tool or model is started.
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import test from 'node:test';

const file = path => new URL(path, import.meta.url);
const read = path => readFileSync(file(path), 'utf8').replaceAll('\r\n', '\n').trim();
const loadTeam = id => JSON.parse(read('../lts_research/templates/teams/' + id + '.json'));
const specialists = [
  'ci_reader', 'lean_formalizer', 'proof_reviewer', 'reducer',
  'search_engineer', 'strategist', 'wiki_scout'
];
const run = JSON.parse(read('run.json'));
const agents = '../lts_research/templates/codex/agents/';

test('new run selects Balanced and the Advanced example has exactly seven named specialists', () => {
  assert.equal(loadTeam(run.teamId).name, 'Balanced');
  assert.deepEqual(readdirSync(file(agents)).sort(), specialists.map(id => 'lts_' + id + '.toml'));
});

for (const [id, limit] of Object.entries({ solo: 1, balanced: 3, advanced: 5 })) {
  test(id + ' has an independent roster, correct lead and matching Codex concurrency', () => {
    const team = loadTeam(id);
    assert.deepEqual(Object.keys(team).sort(),
      ['id', 'lead', 'maxActiveAgents', 'name', 'schemaVersion', 'specialists']);
    assert.equal(team.id, id);
    assert.equal(team.schemaVersion, 1);
    assert.equal(team.maxActiveAgents, limit);
    assert.deepEqual(Object.keys(team.specialists).sort(), limit === 1 ? [] : specialists);
    assert.deepEqual(team.lead, {
      model: limit === 1 ? 'gpt-6.2-sol' : 'gpt-6.3-astra', reasoningEffort: 'high'
    });

    // Match the small literal fixtures without adding a TOML dependency to the Node suites.
    const dir = id === 'advanced' ? 'codex/.codex/' : 'codex/variants/' + id + '/';
    const settings = [
      'model = "' + team.lead.model + '"',
      'model_reasoning_effort = "' + team.lead.reasoningEffort + '"',
      'service_tier = "default"', '', '[agents]', 'enabled = ' + (limit > 1)
    ];
    if (limit > 1) settings.push(
      'max_concurrent_threads_per_session = ' + (limit - 1),
      'default_subagent_model = "gpt-6.2-sol"',
      'default_subagent_reasoning_effort = "medium"'
    );
    assert.deepEqual(read(dir + 'config.toml').split('\n'), settings);
  });
}

test('named agents pin the intended model and reasoning for each multi-agent team', () => {
  for (const id of ['balanced', 'advanced']) {
    const { specialists: roster } = loadTeam(id);
    assert.equal(roster.strategist.allowOpeningPlan, id === 'advanced');
    assert.equal(roster.proof_reviewer.reasoningEffort, id === 'balanced' ? 'high' : 'max');
    for (const role of specialists) {
      const dir = id === 'balanced' && role === 'proof_reviewer' ? 'codex/variants/balanced/' : agents;
      const name = 'lts_' + role;
      const content = read(dir + name + '.toml');
      const lines = content.split('\n');
      const worker = roster[role];
      assert.deepEqual(Object.keys(worker).sort(), role === 'strategist'
        ? ['allowOpeningPlan', 'model', 'reasoningEffort'] : ['model', 'reasoningEffort']);
      assert.equal(lines[0], 'name = "' + name + '"');
      assert.match(lines[1], /^description = "[^"]+"$/);
      assert.equal(lines[2], 'model = "' + worker.model + '"');
      assert.equal(lines[3], 'model_reasoning_effort = "' + worker.reasoningEffort + '"');
      assert.match(lines.slice(4).join('\n'), /^developer_instructions = """\n[^"]+\n"""$/);
      assert.match(content, /Never delegate/);
    }
  }
});
