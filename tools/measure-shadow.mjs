/** Optional Node 24 policy measurement, synthetic data only. */
import assert from 'node:assert/strict';
import {evaluate} from '../shadow.mjs';
const study={family:'finite',experiment:'fixed',objective:'reduction',baseline:'A',candidate:'B',
  split:5000,cutoff:10000,policyVersion:'frozen-v1',tokenCap:6000,secondsCap:900};
const rows=Array.from({length:10000},(_,i)=>{
  const arm=i%2?'B':'A', win=i%20<(arm==='A'?4:12);
  return {...study,id:'id'+i,root:'r'+i,construction:'c'+i,arm,cohort:'one',repeat:'m'+i,
    eligible:['A','B'],comparison:{versions:{A:'v1',B:'v2'}},seen:i+1,randomized:true,
    verdict:win?'official-reduction':'no-progress',receipt:win?'proof'+i:null,allowance:1,
    tokens:4000,seconds:510,liveEdge:true,independent:true,violation:false};
});
const request={study,rows,liveChanges:false,provenance:'private-replay'};
function sample(fn,n) {
  function run(){
    const t=process.hrtime.bigint();
    fn();
    return Number(process.hrtime.bigint()-t);
  }
  if(n>=100) for(let j=0;j<5;j++) run();
  const values=Array.from({length:n},run).sort((a,b)=>a-b);
  return {n,median_ns:(values[n/2-1]+values[n/2])/2,p95_ns:values[Math.ceil(.95*n)-1],
          max_ns:values.at(-1)};
}
const index=new Map();
const replay=sample(()=>{
  const result=evaluate(request);
  assert.equal(result.status,'prospective review only');
  index.set(result.cohort,result);
},20);
const indexed=sample(()=>{
  const {reference,status,changeLivePolicy}=index.get('one');
  assert.equal(changeLivePolicy,false);
  JSON.stringify({status,reference});
},100);
const {heldOut,status}=index.get('one');
// Later families are never used by the policy above. Include every failed trial and repeated test.
const families=['partition','geometry','sequence','order','graph'].map((family,f)=>{
  const trials=Array.from({length:40},(_,i)=>{
    const arm=i%2?'B':'A', win=i%10<(arm==='A'?4:[2,4,6,6,2][f]);
    return {...rows[i],family,arm,seen:6000+i,tokens:arm==='A'?4500:4000,
      repeat:'m'+(i<4?i%2:i),verdict:win?'official-reduction':'no-progress',
      receipt:win?'later-'+family+i:null};
  });
  const result=evaluate({...request,study:{...study,family},rows:trials});
  assert.equal(result.status,'retain');
  return {family,status:result.status,reason:result.reason,...result.heldOut};
});
console.log(JSON.stringify({version:process.version,replay,indexed,status,heldOut,families},null,2));
assert.ok(replay.p95_ns<3e9 && indexed.p95_ns<5e7);
