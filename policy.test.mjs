import assert from 'node:assert/strict';
import {recommend} from './policy.mjs';
const study={family:'unbounded-labels',experiment:'synthetic1',objective:'reduction',baseline:'A',
  candidate:'B',cutoff:100,policyVersion:'frozen-v1',tokenCap:10000,secondsCap:600};
function mock(a,b){
  return ['A','B'].flatMap((arm,g)=>Array.from({length:24},(_,j)=>{
    const id=arm+j,ok=j<[a,b][g];
    return {...study,id,root:'test-root-'+id,arm,seen:j,randomized:true,
      verdict:ok?'official-reduction':'no-progress',receipt:ok?'fixture-'+id:null,
      tokens:8500,seconds:510,liveEdge:true,independent:true,violation:false};
  }));
}
const good=mock(3,19);
const replaceFirst=(patch)=>[{...good[0],...patch},...good.slice(1)];
const out={};
function check(name,rows,expected,config=study){
  const r=recommend(rows,config);
  assert.equal(r.reason??r.status,expected);
  assert.equal(r.changeLivePolicy,false);
  out[name]=r;
}
const keep='insufficient balanced evidence';
const suggest='suggest for prospective validation';
const archive=[{target:'example',status:'unknown'}];
check('unlabelled retrospective records',archive,keep);
check('no history',[],keep);
check('too little history',good.filter(x=>x.seen<5),keep);
check('overlap',mock(12,13),'uncertain improvement');
check('stronger candidate',good,suggest);
check('reversed outcomes',mock(19,3),'uncertain improvement');
check('new family',good,keep,{...study,family:'packing'});
check('root credit is separate',good,keep,{...study,objective:'root'});
check('future data hidden',good,keep,{...study,cutoff:4});
check('receipt replay',[...good,...good],suggest);
assert.deepEqual(out['receipt replay'],out['stronger candidate']);
check('overlapping roots',replaceFirst({root:good[1].root}),'overlapping roots');
check('same proof twice',replaceFirst({receipt:good[1].receipt}),'duplicate evidence');
check('pending',replaceFirst({verdict:'pending'}),'incomplete outcome or cost');
check('unknown cost',replaceFirst({tokens:null}),'incomplete outcome or cost');
check('more expensive',replaceFirst({tokens:100}),'extra resource use');
check('off route',replaceFirst({liveEdge:false}),'inactive edge');
check('budget exceeded',replaceFirst({tokens:10001}),'guard failed');
check('missing official record',replaceFirst({receipt:null}),'missing evidence');
check('nonrandom sample',replaceFirst({randomized:false}),'incomparable');
check('safety violation',replaceFirst({violation:true}),'guard failed');

console.log('Passed',Object.keys(out).length,'shadow policy tests. No live changes.');

