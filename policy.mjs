/** A deliberately conservative shadow policy. No changes to routing, skills or evidence. */
import assert from 'node:assert/strict';


// One timed observation per root and experiment. Equal budgets, different roots.
// The caller must independently verify the study design. Synthetic tests only.
function wilson(n,k){
  if (!n) return [0,1];
  const z=1.96, p=k/n, w=1+z*z/n;
  const center=(p+z*z/(2*n))/w;
  const half=z*Math.sqrt((p*(1-p)+z*z/(4*n))/n)/w;
  return [Math.max(0,center-half),Math.min(1,center+half)];
}
export function recommend(rows,study){
  const {family,experiment,objective,baseline,candidate,cutoff,policyVersion,tokenCap,secondsCap}=study;
  assert.ok(['root','reduction'].includes(objective));
  assert.ok(candidate!==baseline && tokenCap>0 && secondsCap>0);
  const groups=new Map([[baseline,[]],[candidate,[]]]);
  const keep=(reason,metrics)=>({status:'retain',reason,metrics,changeLivePolicy:false});
  const observed=new Map();
  for(const x of rows){
    if (x.experiment!==experiment || x.family!==family || x.objective!==objective ||
        x.policyVersion!==policyVersion || !groups.has(x.arm) || x.seen>cutoff) continue;
    if (!x.id || !x.root || !Number.isSafeInteger(x.seen) || x.randomized!==true ||
        x.tokenCap!==tokenCap || x.secondsCap!==secondsCap) return keep('incomparable');
    if(observed.has(x.id)){
      if(JSON.stringify(observed.get(x.id))!==JSON.stringify(x))return keep('conflicting data');
      continue;
    }
    observed.set(x.id,x);
    if(!['official-root','official-reduction','no-progress'].includes(x.verdict) ||
       !Number.isFinite(x.tokens) || x.tokens<0 || !Number.isFinite(x.seconds) || x.seconds<0)
      return keep('incomplete outcome or cost');
    if (x.tokens>tokenCap || x.seconds>secondsCap || x.violation!==false) return keep('guard failed');
    if (x.verdict!=='no-progress' && (!x.receipt || x.independent!==true)) return keep('missing evidence');
    if (x.verdict==='official-reduction' && x.liveEdge!==true) return keep('inactive edge');
    groups.get(x.arm).push(x);
  }
  const obs=Array.from(observed.values());
  if(new Set(obs.map(x=>x.root)).size!==obs.length) return keep('overlapping roots');
  const receipts=obs.map(x=>x.receipt).filter(Boolean);
  if(new Set(receipts).size!==receipts.length)return keep('duplicate evidence');
  const metrics={};
  for (const [arm,arr] of groups){
    const n=arr.length, wins=arr.filter(x=>x.verdict==='official-'+objective).length;
    metrics[arm]={n,wins,interval:wilson(n,wins),tokens:arr.reduce((s,x)=>s+x.tokens,0),
      seconds:arr.reduce((s,x)=>s+x.seconds,0)};
  }
  const a=metrics[baseline], b=metrics[candidate];
  if(a.n<20 || b.n<20 || a.n!==b.n) return keep('insufficient balanced evidence',metrics);
  if(b.interval[0]<=a.interval[1])return keep('uncertain improvement',metrics);
  if(b.tokens>a.tokens || b.seconds>a.seconds) return keep('extra resource use',metrics);
  return {status:'suggest for prospective validation',arm:candidate,metrics,changeLivePolicy:false};
}

