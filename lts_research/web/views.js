import {label} from './labels.js';
import {esc,icon,button,list,notify,api,run,title} from './shared.js';

const badge = value=>`<span class="badge">${esc(value)}</span>`;
const note = message=>`<p class="hint">${esc(message)}</p>`;
const stat = (name,value)=>`<div class="stat"><span>${esc(name)}</span><strong>${esc(value??'Unknown')}</strong></div>`;
const card = (name,body,action='')=>`<section class="panel"><div class="cap"><h2>${esc(name)}</h2>${action}</div>${body}</section>`;
const slab = html=>`<div class="pad">${html}</div>`;
const number = n=> n==null?'—':Number(n).toLocaleString('en');
const stamp = (name,value,detail,svg)=>`<div class="panel stamp"><div class="stat"><span>${esc(name)}</span>${icon(svg)}</div>
  <b>${esc(value)}</b><small>${esc(detail)}</small></div>`;
const selectName = (list,key)=>list.find(i=>i.id===key)?.name||'Unavailable';
const runNames = boot=>[selectName(boot.profiles,boot.selected.profileId),selectName(boot.teams,boot.selected.teamId)];
const mode = s=>label(s.researchMode)+' · '+label(s.searchStrategy);
const wire = (action,data,boot)=>api(action,{...data,digest:boot.selected.digest});
function historyRows(items) {
  return items.map(r=>`<button class="entry" data-attempt="${esc(r.attempt)}">
    <span class="tile">${icon('vault')}</span><span class="grow"><strong>${esc(r.mechanism)}</strong>
    <small>${esc(r.target)} · ${esc(label(r.role))}</small></span>${badge(r.remaining+' open')}${icon('arrow')}</button>`).join('');
}
function targetRows(items,selected) {
  return items.map(r=>`<button class="entry ${selected===r.id?'selected':''}" data-target="${esc(r.id)}">
    <span class="grow"><strong>${esc(r.id)}</strong><small>${esc(r.declaration)}</small></span>
    ${badge(label(r.progress))}${icon('arrow')}</button>`).join('');
}
function setup(boot) {
  const [profile,team]=runNames(boot), s=boot.selected;
  return card('Run settings',slab(stat('Profile',profile)+stat('Team',team)+stat('Mode',label(s.researchMode))+
    stat('Strategy',label(s.searchStrategy))+stat('Agent limit',s.team.effectiveLimit)+
    stat('Local Lean',s.permissions.localLean.enabled?'Setup required':'Off')),button('research','Edit','','link'));
}
function diagram(info) {
  // Use only known ancestry, never infer an implication from distance.
  const path=[...info.ancestors,info.id];
  return `<div class="lineage" aria-label="Path to target">${path.map((id,i)=>
    `<span title="${esc(id)}">${esc(i?id.split('/').pop():id)}</span>`).join(icon('arrow'))}</div>`;
}
function dashboard(boot,data) {
  const cat=data.catalogue, s=boot.selected, first=data.first;
  const source=cat?cat.sample?'Synthetic demo':'Pinned snapshot':'No snapshot';
  const recent=data.recent||[];
  const sub=cat?source+' · '+cat.revision:'Local research workspace';
  const heading=title('Dashboard',sub,button('research','Open research','research','primary'));
  const hero=first?`<section class="focus panel">
    <div><span class="eyebrow">First ranked target</span><h2>${esc(first.id)}</h2>
    <p>${esc(first.declaration)} · ${esc(mode(s))}</p>
    ${diagram(first)}
    <button class="go" data-target="${esc(first.id)}">Inspect target ${icon('arrow')}</button></div>
    <svg class="orb" aria-hidden="true" viewBox="0 0 300 210">
      <g transform="translate(158,105) rotate(-17)">
       ${Array.from({length:12},(_,i)=>`<ellipse rx="108" ry="43" transform="rotate(${i*15})"/>`).join('')}
       <circle r="75"/><circle r="107"/><path d="M-94 -54L65 -27 52 93 -94 -54 0 0 52 93M0 0 65 -27"/>
       <g class="stars"><circle cx="-94" cy="-54" r="5"/><circle cx="65" cy="-27" r="5"/><circle cx="52" cy="93" r="5"/><circle r="6"/></g>
      </g></svg>
    </section>`:card('Target selection',note(data.catalogueIssue||'No eligible targets. Check the strategy and required sources.'));
  const stats=`<div class="stamps">${stamp('Eligible targets',number(cat?.eligible),cat?'Across '+number(cat.total)+' paths':source,'research')}
    ${stamp('Saved attempts',number(data.attempts),data.historyIssue||'Read-only history','vault')}
    ${stamp('Team capacity',s.team.effectiveLimit,'Including the lead · simulated','teams')}</div>`;
  const queue=card('Shortlist',cat?.rows.length?targetRows(cat.rows):note(cat?.missing.length?'Missing '+cat.missing.join(', '):'No matches.'),badge(source));
  const history=card('Recent attempts',recent.length?historyRows(recent):note(data.historyIssue||'No attempts recorded.'),button('vault','View Vault','','link'));
  return heading+stats+`<div class="dash"><div class="stack">${hero}${queue}</div><div class="stack">${setup(boot)}${history}</div></div>`;
}
function picker(name,caption,items,selected) {
  return `<label class="field">${caption}<select name="${name}">${list(items,selected)}</select></label>`;
}
function researchForm(boot) {
  const s=boot.selected;
  const choices=values=>values.map(id=>({id,name:label(id)}));
  return title('Research','Select a setup, inspect a statement and simulate a bounded plan.',badge('Offline simulation'))+
    card('Run settings',`<div id="choices" class="fields">
    ${picker('profileId','Profile',boot.profiles,s.profileId)}
    ${picker('teamId','Team',boot.teams,s.teamId)}
    ${picker('researchMode','Research mode',choices(boot.modes),s.researchMode)}
    ${picker('searchStrategy','Search strategy',choices(boot.strategies),s.searchStrategy)}
    </div><div id="runPreview" class="row"></div>`,button('apply','Apply settings','save','primary'))+
    '<div class="dash research"><div id="targets" class="stack"></div><div id="detail" class="stack"></div></div>';
}
function runPreview(s) {
  const gaps=s.missingInputs.length?'Missing '+s.missingInputs.join(', '):s.team.effectiveLimit+' available slots for simulation';
  return `<span class="grow">${esc(gaps)}<small>History · ${esc(label(s.permissions.storage))} / Local Lean · ${s.permissions.localLean.enabled?'Setup required':'Off'}</small></span>
    ${badge(s.team.workers.proof_reviewer?.moduleRole==='reviewer'&&s.team.workers.proof_reviewer.status==='eligible'?'Review simulated':'Review pending')}`;
}
function details(item,budget) {
  return card('Exact target',slab(`<h3>${esc(item.id)}</h3>${diagram(item)}<pre>${esc(item.statement)}</pre>
    <p>${esc(item.definitions)}</p><hr>
    ${stat('Revision',item.revision)}${stat('Siblings on path',item.siblingCount)}
    ${stat('Dependencies',item.dependencies.length)}
    <details><summary>Evidence and digest</summary><small>${esc(item.evidence)}</small><code>${esc(item.pin)}</code></details>`),badge(label(item.progress)))+
    card('Session budget',`<div class="fields"><label class="field">Total tokens<input id="tokens" type="number" min="1" step="1" value="${budget.tokens}"></label>
    <label class="field">Time in seconds<input id="seconds" type="number" min="1" step="1" value="${budget.seconds}"></label></div>
    <div class="row">${button('simulate','Simulate plan','research','primary')}<small>No agents will start.</small></div>`)+
    '<div id="result"></div>';
}
function plan(result) {
  return card('Simulated plan',slab(stat('Estimated seconds',result.elapsed)+stat('Illustrative token cost',number(result.ledger.tokens))+
    stat('Peak agents',result.peakAgents)+stat('Independent review','Pending')+
    `<hr>${result.actions.map(item=>stat(label(item.role)+' · '+label(item.task),item.start+'–'+item.end+' s')).join('')}`),badge('Simulation'));
}
async function researchScreen(root,boot,options) {
  root.innerHTML=researchForm(boot);
  const el=id=>root.querySelector('#'+id);
  const read=data=>wire('research',data,boot);
  let picked=null,pin,preview,serial=0;
  let budget={tokens:6000,seconds:900};
  const choices=()=>Object.fromEntries([...el('choices').querySelectorAll('select')].map(e=>[e.name,e.value]));
  async function setup() {
    const n=++serial;
    el('targets').replaceChildren();el('detail').replaceChildren();
    root.querySelector('[data-do="apply"]').disabled=true;
    preview=null;
    const s=await api('run',{choices:choices()});
    if(n!==serial)return;
    preview=s;
    el('runPreview').innerHTML=runPreview(s);
    root.querySelector('[data-do="apply"]').disabled=false;
    if(s.digest!==boot.selected.digest||boot.selected.resetNeeded) el('targets').innerHTML=note('Apply these settings to refresh the shortlist.');
    else await search('',options.target);
  }
  async function search(query,target) {
    const n=++serial;
    el('detail').replaceChildren();
    try {
      const cat=await read({action:'search',query,expected:target?options.pin:null});
      if(n!==serial)return;
      pin=cat.pin;
      const key=target||cat.rows[0]?.id;
      el('targets').innerHTML=card('Find a target',
        `<form id="query" class="row"><input class="grow" aria-label="Find target" value="${esc(query)}" maxlength="256" placeholder="Path, declaration or text">
        <button type="submit">Search</button></form>`+
        (cat.rows.length?targetRows(cat.rows,key):note(cat.missing.length?'Missing '+cat.missing.join(', '):'No eligible targets found.'))+
        note('Up to 30 matches · '+cat.revision),badge(cat.sample?'Demo':'Pinned'));
      if(key)await inspect(key);
    } catch(e) {if(n===serial)el('targets').innerHTML=card('Source unavailable',note(e.message))}
  }
  async function inspect(target) {
    const n=++serial;
    picked=null;
    el('detail').replaceChildren();
    const item=await read({action:'target',target,pin});
    if(n!==serial)return;
    picked=target;
    root.querySelectorAll('[data-target]').forEach(b=>b.classList.toggle('selected',b.dataset.target===target));
    el('detail').innerHTML=details(item,budget);
  }
  root.onchange=e=>{if(e.target.closest('#choices'))run(setup)};
  root.oninput=e=>{
    if(['tokens','seconds'].includes(e.target.id)){
      budget[e.target.id]=e.target.valueAsNumber;
      el('result').replaceChildren();
      ++serial;
    }
  };
  root.onsubmit=e=>{e.preventDefault();run(()=>search(el('query').querySelector('input').value))};
  root.onclick=e=>run(async()=>{
    const b=e.target.closest('button');
    if(!b)return;
    if(b.dataset.target)await inspect(b.dataset.target);
    if(b.dataset.do==='apply'&&preview) {
      root.inert=true;
      try {
        boot.selected=await api('select',{choices:choices(),digest:preview.digest});
        options.target=null;
        notify('Run settings saved');
        await setup();
      } finally {root.inert=false}
    }
    if(b.dataset.do==='simulate'&&picked) {
      if(!Object.values(budget).every(v=>Number.isSafeInteger(v)&&v>0))throw Error('Use positive whole numbers for both limits.');
      const n=++serial;
      const result=await read({action:'simulate',target:picked,pin,...budget});
      if(n===serial){
        el('result').innerHTML=plan(result);
        el('result').scrollIntoView({block:'nearest'});
      }
    }
  });
  await setup();
}
function attachment(boot) {
  return boot.selected.permissions.storage==='none'?'History is disabled for this profile.':
    !boot.attached.vault?'Start the editor with --vault DIRECTORY to inspect a local archive.':'';
}
function recordDetails(data) {
  const r=data.summary, f=data.facts;
  return card('Attempt details',slab(`<h3>${esc(r.target)}</h3><p>${esc(r.mechanism)}</p>
    ${stat('Reported level',r.level)}${stat('Worker',data.actor.worker)}${stat('Revision',r.revision)}
    ${stat('Input tokens',data.usage.input)}${stat('Output tokens',data.usage.output)}
    ${['scope','falsifier','observedBreak','survives','nextTest','evidence'].map(k=>`<h3>${esc(label(k.replace(/([A-Z])/g,' $1').toLowerCase()))}</h3><p>${esc(f[k])}</p>`).join('')}
    <details><summary>Recorded assumptions and artifact</summary><p>${esc(data.assumptions)}</p><code>${esc(data.artifact)}</code></details>
    <hr><label class="field">Current assumptions<input id="assumptions" placeholder="Enter independently"></label>
    <div class="actions spaced">${button('resume','Verify and resume','check','primary')}</div>
    <div id="resume"></div>`),badge('Read only'));
}
async function vaultScreen(root,boot,options) {
  root.innerHTML=title('Vault','Read private history and verify an exact checkpoint.',badge('Read only'));
  if(attachment(boot)){root.innerHTML+=card('Private history',note(attachment(boot)));return}
  root.innerHTML+='<div class="dash research"><div id="history"></div><div id="attempt"></div></div>';
  const main=root.querySelector('#history'), side=root.querySelector('#attempt');
  const read=data=>wire('history',data,boot);
  let offset=0,phrase='',current,version=0;
  async function detail(attempt) {
    const v=++version;
    side.replaceChildren();
    const item=await read({attempt});
    if(v!==version)return;
    current=attempt;side.innerHTML=recordDetails(item);
  }
  async function browse(query,start,ref) {
    const v=++version;
    side.replaceChildren();
    const data=await read({offset:start,query});
    if(v!==version)return;
    offset=start;phrase=query;
    main.innerHTML=card('Research attempts',`<form class="row"><input aria-label="Search history" class="grow" maxlength="256"
      placeholder="Indexed phrase" value="${esc(query)}"><button type="submit">Search</button></form>`+
      (historyRows(data.rows)||note('No matching attempts.'))+`<div class="row">${start?button('prev','Previous'):''}
      ${data.more?button('next','Next'):''}<small>${query?'Top 100 indexed hits':'Newest first'}</small></div>`);
    side.replaceChildren();
    if(ref||data.rows.length)await detail(ref||data.rows[0].attempt);
  }
  root.oninput=e=>{
    if(e.target.id==='assumptions'){++version;side.querySelector('#resume').replaceChildren()}
  };
  root.onsubmit=e=>{e.preventDefault();run(()=>browse(main.querySelector('input').value,0))};
  root.onclick=e=>run(async()=>{
    const d=e.target.closest('button')?.dataset;
    if(d?.attempt)await detail(d.attempt);
    if(d?.do==='prev'||d?.do==='next')await browse(phrase,offset+(d.do==='prev'?-20:20));
    if(d?.do==='resume') {
      const v=++version, area=side.querySelector('#resume');
      area.replaceChildren();
      const result=await read({attempt:current,assumptions:side.querySelector('#assumptions').value});
      if(v===version)area.innerHTML=result.status==='matched'?
        '<h3>Verified checkpoint</h3>'+stat('First dependency',result.first||'None recorded')+note(result.nextTest):
        note('Revalidation required · '+result.changed.join(', '));
    }
  });
  await browse('',0,options.attempt);
}
function insights(boot,data) {
  const u=data.usage, ev=data.evidence;
  let html=title('Insights','Usage, method history and evidence for this workspace.',badge('Read only'));
  if(u){
    const bars=Object.entries(u.roles).map(([k,n])=>`<div>${stat(label(k),n)}<progress value="${n}" max="${u.sample}"></progress></div>`).join('');
    html+=`<div class="stamps">${stamp('Known worker tokens',number(u.tokens),u.known+' of '+u.sample+' records measured','insights')}
      ${stamp('Attempts sampled',u.sample,'Latest 1,000 at most','vault')}
      ${stamp('Observation records',u.observations,'No automatic changes','research')}</div>
      <div class="dash">${card('Attempts by role',slab(bars||'No attempts yet'))}
      ${card('Reported evidence',slab(Object.entries(u.levels).map(([k,n])=>stat(label(k),n)).join('')||'No attempts yet'))}</div>
      ${card('Most recorded methods',slab(u.methods.map(([k,n])=>stat(k,n)).join('')||'No methods recorded'))}`;
  } else html+=card('Private history',note(data.historyIssue||'No history available.'));
  html+=card('Verification replay',ev?slab(stat('Target',ev.scope.path)+stat('File verdict',ev.verdict)+stat('Root closure',ev.rootClosure)+
    ['independent','merge','attribution','points'].map(k=>stat(label(k),ev.state[k]?.value)).join('')+
    note('Local replay only. No official result is issued here.')):
    note('Attach --evidence FILE and use a profile with history and a lead verification grant.'));
  html+=note('Worker cost counts uncached input and output for complete records. Missing counters remain unknown. Counts do not establish which method works best.');
  return html;
}
export async function show(root,screen,boot,navigate,options) {
  if(boot.selected.resetNeeded&&screen!=='research'){
    root.innerHTML=title('Select a new setup','A saved selection is no longer available.',button('research','Research settings'));
    root.onclick=()=>run(()=>navigate('research'));return;
  }
  if(screen==='research')return researchScreen(root,boot,options);
  if(screen==='vault')return vaultScreen(root,boot,options);
  const data=await wire(screen,{},boot);
  root.innerHTML=screen==='dashboard'?dashboard(boot,data):insights(boot,data);
  root.onclick=e=>run(async()=>{
    const d=e.target.closest('button')?.dataset;
    if(d?.target)await navigate('research',{target:d.target,pin:data.catalogue.pin});
    else if(d?.attempt)await navigate('vault',{attempt:d.attempt});
    else if(d?.do)await navigate(d.do);
  });
}
