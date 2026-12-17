import test from 'node:test';
import assert from 'node:assert/strict';
import {evaluate} from './shadow.mjs';

const study={family:'finite',experiment:'trial',objective:'reduction',baseline:'A',candidate:'B',
  split:50,cutoff:100,policyVersion:'frozen-v1',tokenCap:10000,secondsCap:600};
function sample(first=4,second=19) {
  const rows=Array.from({length:96},(_,i)=>{
    const arm=i%2?'B':'A', ok=Math.floor(i%48/2)<(arm==='A'?first:second);
    return {...study,id:'id'+i,root:'r'+i,construction:'c'+i,arm,cohort:'one',repeat:'m'+i,
      eligible:['A','B'],comparison:{versions:{A:'v1',B:'v2'}},seen:i+1+(i>=48?2:0),randomized:true,
      verdict:ok?'official-reduction':'no-progress',receipt:ok?'proof'+i:null,allowance:1,
      tokens:8500,seconds:510,liveEdge:true,independent:true,violation:false};
  });
  return {study,rows,liveChanges:false,provenance:'private-replay'};
}

test('strong replay only proposes a versioned review with rollback',()=>{
  const input=sample(), previous=structuredClone(input);
  const out=evaluate(input);
  assert.deepEqual(input,previous);
  assert.equal(out.status,'prospective review only');
  assert.equal(out.changeLivePolicy,false);
  assert.equal(out.proposal.regressionCases.length,48);
  assert.equal(out.proposal.counterexamples.length,5);
  assert.equal(out.heldOut.candidate.tokens,24*8500);
  assert.equal(out.proposal.rollback.skill,'A');
  assert.deepEqual(evaluate({...input,rows:[...input.rows,...input.rows]}),out);
  assert.deepEqual(evaluate({...input,rows:[...input.rows,{seen:101}]}),out);
});

test('withhold on leakage, harm, drift, missing costs, revocation and delayed outcomes',()=>{
  for(const patch of [{root:'r1'},{construction:'c1'},{tokens:null},{receipt:'proof1'},
    {verdict:'pending'},{independent:false},{cohort:'new-model'},{policyVersion:'new'},
    {eligible:['A']},{liveEdge:false},{randomized:false},{violation:true}]) {
    const input=sample();
    Object.assign(input.rows[48],patch);
    assert.equal(evaluate(input).status,'retain',JSON.stringify(patch));
  }
  for(const input of [sample(19,3),sample(10,11),{...sample(),rows:sample().rows.slice(0,49)}])
    assert.equal(evaluate(input).status,'retain');
  const cheaper=sample(18,2);
  for(const r of cheaper.rows) if(r.arm==='B') r.tokens=10;
  assert.equal(evaluate(cheaper).status,'retain');
  const lost=sample();
  lost.rows[49].allowance=null;
  assert.equal(evaluate(lost).status,'retain');
});
