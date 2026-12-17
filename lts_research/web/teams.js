import {label} from './labels.js';
import {esc,icon,option,toggle,row,clone} from './shared.js';

export function roster(team,boot) {
  function worker(id,spec) {
    const lead=id==='lead';
    const module=lead?'Coordination':boot.workers[id]?label(boot.workers[id])+' permissions':'Scoped evidence only';
    const enabled=lead?'':toggle('specialist',id,!!spec,'Enable '+label(id));
    const name=label(id);
    return `<section class="worker">${row(name,module,enabled,lead?'teams':'profiles')}
      ${spec?`<div class="agentFields"><label class="field">Model<select aria-label="${name} model" data-worker="${id}" data-param="model">
      ${Object.keys(boot.models).map(m=>option(m,m,spec.model)).join('')}</select></label>
      <label class="field">Reasoning<select aria-label="${name} reasoning" data-worker="${id}" data-param="reasoningEffort">
      ${!spec.reasoningEffort?'<option value="">Choose level…</option>':''}${boot.models[spec.model].map(m=>option(m,label(m),spec.reasoningEffort)).join('')}</select></label>
      </div>${id==='strategist'?row('Allow opening plan','Exceptional targets only',toggle('opening',id,spec.allowOpeningPlan,'Allow opening plan')):''}`:''}
      </section>`;
  }
  const cap=Math.min(5,Object.keys(team.specialists).length+1);
  return row('Concurrent agents','Includes the lead and respects the host limit.',
    `<select aria-label="Concurrent agents" data-group="cap">${Array.from({length:cap},(_,i)=>option(i+1,String(i+1),team.maxActiveAgents)).join('')}</select>`)+
    '<div class="section">Lead</div>'+worker('lead',team.lead)+
    '<div class="section">On-demand specialists</div>'+Object.keys(boot.workers).map(id=>worker(id,team.specialists[id])).join('');
}
export function editTeam(el,team,boot) {
  const {id,group,worker,param}=el.dataset;
  if(group==='cap') team.maxActiveAgents=Number(el.value);
  if(group==='specialist') {
    if(el.checked) team.specialists[id]=clone(boot.baseTeam.specialists[id]);
    else delete team.specialists[id];
    team.maxActiveAgents=Math.min(team.maxActiveAgents,1+Object.keys(team.specialists).length);
  }
  if(group==='opening') team.specialists[id].allowOpeningPlan=el.checked;
  if(worker) {
    const spec=worker==='lead'?team.lead:team.specialists[worker];
    spec[param]=el.value;
    if(!boot.models[spec.model].includes(spec.reasoningEffort)) {
      // Require a deliberate choice when the old reasoning level is unsupported.
      spec.reasoningEffort='';
    }
  }
}
export function teamPreview(info,profile) {
  const team=Object.entries(info.workers);
  const review=info.workers.proof_reviewer;
  const canReview=review?.status==='eligible' && review.moduleRole==='reviewer';
  return `<h2>Effective team</h2><p>With ${esc(profile)}</p>
    <div class="metric"><b>${info.effectiveLimit}</b> of ${info.requested} requested slots</div>
    ${team.map(([id,w])=>{
      const active=w.status==='eligible';
      const desc=active ? w.moduleRole?label(w.moduleRole):id==='ci_reader'?'Evidence only':'No tools':label(w.status);
      return `<div class="stat"><span>${label(id)}</span><strong class="${active?'ok':'warn'}">${esc(desc)}</strong></div>`;
    }).join('')}
    <hr><div class="stat">Reviewer<strong>${canReview?'Available for simulation':'Pending'}</strong></div>
    <p class="foot">${icon('lock')}Host availability is unverified. Saving a team starts no workers.</p>`;
}
