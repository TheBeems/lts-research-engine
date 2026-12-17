/** Offline only. Input is a private learning export. Never modifies settings. */
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {recommend} from './policy.mjs';

const hash = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const retain = reason => ({status:'retain', reason, changeLivePolicy:false});

function totals(rows, arm, objective) {
  const members = rows.filter(r=>r.arm===arm);
  const wins = members.filter(r=>r.verdict==='official-'+objective && r.independent===true &&
    (objective!=='reduction' || r.liveEdge===true)).length;
  const sum = name => members.every(r=>Number.isFinite(r[name]) && r[name]>=0)
    ? members.reduce((n,r)=>n+r[name],0) : null;
  const tokens=sum('tokens'), allowance=sum('allowance');
  const repeats=members.length-new Set(members.map(r=>r.repeat)).size;
  return {assigned:members.length,wins,tokens,allowance,repeats,
    perToken:tokens>0?wins/tokens:null,perPoint:allowance>0?wins/allowance:null};
}

export function evaluate({study,rows,liveChanges,provenance}) {
  if (liveChanges!==false || provenance!=='private-replay') return retain('invalid boundary');
  const {baseline,candidate,cutoff,split,policyVersion,objective}=study;
  if (!Number.isSafeInteger(split) || !Number.isSafeInteger(cutoff) || split>=cutoff ||
      !baseline || !candidate || !policyVersion || !study.experiment || !study.family)
    return retain('unfrozen study');
  const seen=new Map(), constructions=new Set(), roots=new Set(), receipts=new Set();
  const indexed=new Map();
  for (const r of rows) {
    if (r.seen>cutoff) continue;
    if (r.family!==study.family || r.experiment!==study.experiment || r.objective!==objective) continue;
    if (!Number.isFinite(r.allowance) || r.allowance<=0) return retain('missing allowance');
    if (r.policyVersion!==policyVersion || ![baseline,candidate].includes(r.arm) ||
        !r.eligible?.includes(baseline) || !r.eligible.includes(candidate) ||
        !r.comparison?.versions?.[baseline] || !r.comparison.versions[candidate] ||
        !r.cohort || !r.construction || !r.repeat) return retain('incomparable alternatives');
    if (seen.has(r.id)) {
      if (seen.get(r.id)!==JSON.stringify(r)) return retain('conflicting data');
      continue;
    }
    seen.set(r.id, JSON.stringify(r));
    if (constructions.has(r.construction) || roots.has(r.root)) return retain('shared construction or root');
    if (r.receipt && receipts.has(r.receipt)) return retain('duplicate evidence');
    if (r.receipt) receipts.add(r.receipt);
    constructions.add(r.construction);
    roots.add(r.root);
    if (!indexed.has(r.cohort)) indexed.set(r.cohort,[]);
    indexed.get(r.cohort).push(r);
  }
  if (indexed.size!==1) return retain(indexed.size?'cohort drift':'no eligible observations');
  const [cohort,group]=indexed.entries().next().value;
  const before=group.filter(r=>r.seen<=split), later=group.filter(r=>r.seen>split);
  const training=recommend(before,{...study,cutoff:split});
  const validation=recommend(later,study);
  const heldOut={baseline:totals(later,baseline,objective),candidate:totals(later,candidate,objective)};
  const result={cohort,training,validation,heldOut,changeLivePolicy:false,mode:'observe'};
  const a=heldOut.baseline,b=heldOut.candidate;
  if (!training.arm || !validation.arm || a.perPoint===null || b.perPoint===null ||
      a.perToken===null || b.perToken===null || b.perToken<=a.perToken || b.perPoint<=a.perPoint)
    return {...result,...retain(training.reason??validation.reason??'missing cost or regression')};
  const version=group[0].comparison.versions[candidate];
  const proposal={v:1,policyVersion,skill:candidate,version,scope:cohort,
    hypothesis:'Test the candidate guide on this obstruction before retrying the baseline.',
    regressionCases:later.map(r=>r.id),counterexamples:later.filter(r=>r.arm===candidate &&
      r.verdict==='no-progress').map(r=>r.id),rollback:{skill:baseline,version:group[0].comparison.versions[baseline]}};
  return {...result,status:'prospective review only',proposal,reference:hash(proposal)};
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  try {
    let input='';
    process.stdin.setEncoding('utf8');
    for await (const chunk of process.stdin) input+=chunk;
    console.log(JSON.stringify(evaluate(JSON.parse(input))));
  } catch {
    console.error('Invalid private study. Retain the frozen baseline.');
    process.exitCode=1;
  }
}
