// English names are independent of stored IDs. Keep fallbacks readable for new entries.
export const labels = {
  wiki_scout:'Wiki scout', search_engineer:'Search engineer', proof_reviewer:'Proof reviewer',
  lean_formalizer:'Lean formalizer', ci_reader:'CI reader', 'one-proof-away':'One Proof Away',
  'quick-wins':'Quick Wins', 'own-tree-close':'Own tree close', 'reuse-close':'Reuse close',
  snapshot: 'Pinned snapshots', sqlite: 'SQLite catalogue', hawktalk: 'Hawktalktech MCP',
  'wiki-mcp': 'LTS Wiki MCP', 'wiki-http': 'LTS Wiki HTTP', 'lts-cli': 'Left to Solve CLI',
  'github-evidence': 'GitHub evidence', 'problem.search': 'Search problems',
  'problem.brief': 'Read problem briefs', 'problem.failures': 'Review failed attempts',
  'atlas.list': 'Browse the atlas', 'atlas.target': 'Inspect a target',
  'lemma.search': 'Search lemmas', 'lemma.read': 'Read declarations',
  'verification.read': 'Check official evidence', 'preview.frontier': 'Preview the frontier',
  'preview.search': 'Preview search', 'vault-read': 'Read only', vault: 'Read and append',
  none: 'Disabled', observe: 'Observe', evolve: 'Evolve', cache: 'Cache local results',
  incrementalSync: 'Incremental index updates', shareReads: 'Share identical reads',
  onDemandSkills: 'Load guidance on demand', usageReport: 'Usage reports',
  'lean-cli': 'Isolated Lean CLI', 'lean-lsp-mcp': 'Lean LSP MCP (unavailable)', 'lean-tools-mcp': 'Lean Tools MCP (unavailable)',
  'lean4/draft': 'Lean 4 · Draft', 'lean4/review': 'Lean 4 · Review',
};
export const sources = {
  snapshot: 'Open exact statements and definitions from a saved revision.',
  sqlite: 'Search an offline index and expand selected records.',
  hawktalk: 'Search metadata from a separately prepared local database.',
  'wiki-mcp': 'Find previous attempts, lemmas and open branches.',
  'wiki-http': 'Read the public atlas and look up declarations.',
  'github-evidence': 'Check the upstream verdict for an exact file and commit.',
  'lts-cli': 'Preview search and frontier data with an installed client.',
};
export const text = {
  profiles: 'Profiles', sources: 'Sources', order: 'Provider order', roles: 'Roles & skills',
  prefs: 'Preferences', lean: 'Local Lean', access: 'Effective access',
  disabled: 'Disabled', denied: 'Blocked', eligible: 'Eligible', unavailable: 'Unavailable',
};
export function label(id) {
  return Object.hasOwn(labels,id) ? labels[id] : String(id).replace(/^template\//,'')
    .replace(/[-_]/g,' ').replace(/^./, c=>c.toUpperCase());
}
