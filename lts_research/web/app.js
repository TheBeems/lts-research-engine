import {label, sources, text as t} from './labels.js';

import {$,esc,icon,option,select,toggle,button,list,clone,setMember,notify,api,run,title,row} from './shared.js';
import {editTeam,roster,teamPreview} from './teams.js';
import {show} from './views.js';

let boot, record, draft, dirty=false, screen='profiles', tab='sources', role='researcher', page=0, previewId=0;
function setTheme(dark) {
  document.documentElement.dataset.theme=dark?'dark':'light';
  $('theme').innerHTML=icon(dark?'sun':'moon')+(dark?'Light mode':'Dark mode');
}
setTheme(localStorage.theme?localStorage.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches);
$('theme').onclick=()=>{setTheme(document.documentElement.dataset.theme!=='dark');localStorage.theme=document.documentElement.dataset.theme};
const navItems = {dashboard:'Dashboard',research:'Research',vault:'Vault',insights:'Insights',profiles:t.profiles,teams:'Teams'};
function kind(){return screen==='teams'?'team':'profile'}
const editors=['profiles','teams'];
function nav() {
  $('nav').innerHTML=Object.entries(navItems).map(([k,v])=>
    `<button data-nav="${k}" ${k===screen?'aria-current="page"':''}>${icon(k)}${v}</button>`).join('');
}
function safeLeave() {return !dirty||confirm('Discard unsaved changes?')}
window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=true}};
const tabs = ['sources','order','roles','prefs','lean'];
function renderProfile() {
  const fixed=!record.id||record.template;
  const team=screen==='teams';
  const items=boot[screen];
  $('view').innerHTML=title(navItems[screen],team?'Set the roster, reasoning and concurrency for a research run.':'Choose what each research role can use.',
    button('new','New '+kind(),'add') + (fixed?'':button('copy','Save as'))+
    button(fixed?'copy':'save',fixed?'Save as':'Save changes','save','primary'))+
    `<div class="picker"><label>Editing<select aria-label="${label(kind())}" id="pick">
      ${record.id?'':option('','New '+kind(),'')}${list(items,record.id)}</select></label>
      <span class="badge" id="badge"></span><span class="grow"></span>
      ${button('revert','Reset edits','','link')}</div>
    <div class="columns"><section class="panel"><div class="tabs" ${team?'hidden':''}>${tabs.map(id=>`<button class="${id===tab?'active':''}" data-tab="${id}">${t[id]}</button>`).join('')}</div>
    <div id="body"></div></section><aside class="panel" id="access"></aside></div>`;
  profileBody(); preview();
}
function profileBody() {
  if(screen==='teams') { $('body').innerHTML=roster(draft,boot);return; }
  const p=draft;
  let html='';
  if (tab==='sources') {
    for(const [name,ids] of [['Local sources',['snapshot','sqlite','hawktalk']],['Online sources',['wiki-mcp','wiki-http','github-evidence','lts-cli']]]) {
      html+=`<div class="section">${name}${name==='Online sources'?toggle('pref','network',p.network,'Allow network access'):''}</div>`;
      html+=ids.map(id=>row(label(id),sources[id],toggle('source',id,p.providers.includes(id)),id)).join('');
    }
    html+='<p class="hint">Allow network access with the Online sources switch. Each source also needs a route and a role grant.</p>';
  }
  if(tab==='order') {
    const ops=[...new Set(Object.values(boot.providers).flat())];
    html='<p class="hint">First eligible source wins. Add or remove routes separately from source access.</p>';
    for(const op of ops) {
      const current=p.routes[op]||[];
      const available=Object.keys(boot.providers).filter(id=>boot.providers[id].includes(op)&&!current.includes(id));
      html+=`<div class="section">${label(op)}</div>`;
      html+=current.map((id,i)=>row((i+1)+'. '+label(id),p.providers.includes(id)?'':'Source disabled',
        `<div class="actions">${['up','down','remove'].map(dir=>`<button data-move="${dir}" data-op="${op}" data-id="${id}"
        aria-label="${label(dir)} ${label(id)} for ${label(op)}" ${(dir==='up'&&!i)||(dir==='down'&&i===current.length-1)?'disabled':''}>${dir==='remove'?'Remove':icon(dir)}</button>`).join('')}</div>`)).join('');
      if(available.length) html+=`<div class="row"><select data-route="${op}" aria-label="Add source for ${label(op)}"><option value="">Add source…</option>${available.map(v=>option(v,label(v),null)).join('')}</select></div>`;
    }
  }
  if(tab==='roles') {
    html=`<div class="section">Role<select aria-label="Edit role" id="role">${boot.roles.map(v=>option(v,label(v),role)).join('')}</select></div>`;
    const grants=p.roles[role];
    html+=row('Enable '+label(role),'Removing a role clears its grants.',toggle('role',role,!!grants,'Enable '+label(role)));
    if(grants) for(const [group,ids] of [['operations',[...new Set(Object.values(boot.providers).flat())]],['skills',boot.skills]]) {
      html+=`<div class="section">${label(group)}</div>`;
      html+=ids.map(id=>row(label(id),id,toggle(group,id,grants[group].includes(id)))).join('');
    }
  }
  if(tab==='prefs') {
    html=`<div class="fields">${select('storage',['none','vault-read','vault'],p.storage)}
      ${select('learning',p.storage==='vault'?['off','observe','evolve']:['off'],p.learning)}
      ${select('output',['compact','adaptive','full','native'],p.output)}</div>
      <p class="hint">Off stops observation. Observe keeps a private daily journal and gives advice on request. Evolve also tests changes on future tasks and rolls back regressions. Learning requires writable history.</p>
      <div class="section">Performance</div>`+Object.entries(p.performance).map(([id,on])=>row(label(id),'',toggle('performance',id,on))).join('');
  }
  if(tab==='lean') {
    const lean=p.localLean;
    html=row('Request local Lean','Off by default. The CLI backend requires separate explicit setup.',toggle('lean','enabled',lean.enabled,'Request local Lean'),'lock')+
      `<div class="fields">${select('backend',['lean-lsp-mcp','lean-tools-mcp','lean-cli'],lean.backend)}</div>
      <div class="section">Requested roles</div>`+Object.keys(p.roles).map(id=>row(label(id),'',toggle('leanRole',id,lean.roles.includes(id)))).join('')+
      '<p class="hint">Enable at least one role and select it here before saving a request. Only official upstream results can verify a proof.</p>';
  }
  $('body').innerHTML=html;
}
function badge() {
  $('badge').textContent=dirty?'Unsaved edits':record.template?'Template':record.id?'Revision '+record.revision:'New';
  $('view').querySelector('[data-do="revert"]').disabled=!dirty;
}
async function preview() {
  badge();
  const id=++previewId;
  delete $('access').dataset.ready;
  $('access').textContent='Checking permissions…';
  try {
    const p=await api('preview',{kind:kind(),settings:draft,source:boot.selected.profileDigest});
    if(id!==previewId||!$('access')) return;
    if(screen==='teams') {
      const current=boot.profiles.find(p=>p.id===boot.selected.profileId);
      $('access').innerHTML=teamPreview(p,current.name);
      $('access').dataset.ready=record.id;
      return;
    }
    const reachable=new Set(Object.values(p.roles).flatMap(r=>Object.values(r.operations)).flatMap(o=>[o.primary,...o.fallbacks]).filter(Boolean));
    const selected=draft.providers;
    const list=selected.map(k=>[k,p.providers[k]==='eligible'&&!reachable.has(k)?'No route':t[p.providers[k]]]);
    $('access').innerHTML=`<h2>${t.access}</h2><p>Preview of your current settings</p>
      <div class="metric"><b>${reachable.size}</b> of ${selected.length} selected sources eligible</div>
      ${list.map(([id,status])=>`<div class="stat"><span>${label(id)}</span><strong class="${status===t.eligible?'ok':'warn'}">${status}</strong></div>`).join('')}
      <hr><div class="stat">History<strong>${label(p.storage)}</strong></div>
      <div class="stat">Local Lean<strong class="${p.localLean.enabled?'warn':''}">${p.localLean.enabled?'Setup required':'Off'}</strong></div>
      <details><summary>Role permissions</summary>${Object.entries(p.roles).map(([k,r])=>`<h3>${label(k)}</h3>
      ${Object.entries(r.operations).map(([op,o])=>`<small>${label(op)} · ${o.primary?label(o.primary):t[o.status]}</small>`).join('')}
      <small>${r.skills.length} approved guides</small>`).join('')||'No roles selected'}</details>
      <p class="foot">${icon('lock')} No provider has been started or probed.</p>`;
    $('access').dataset.ready=record.id;
  } catch(e) { if(id===previewId&&$('access')) $('access').textContent=e.message; }
}
function edit(input) {
  if(screen==='teams') {
    editTeam(input,draft,boot);
    dirty=true;profileBody();preview();
    const d=input.dataset;
    const updated=d.worker ? document.querySelector('[data-worker="'+d.worker+'"][data-param="'+d.param+'"]')
      :document.querySelector('[data-group="'+d.group+'"]'+(d.id?'[data-id="'+d.id+'"]':''));
    updated?.focus({preventScroll:true});
    return;
  }
  const {group,id,field,route}=input.dataset, on=input.checked, v=input.value;
  const p=draft;
  if(group==='source') p.providers=setMember(p.providers,id,on);
  else if(group==='pref') p[id]=on;
  else if(group==='performance') p.performance[id]=on;
  else if(group==='role') {
    if(on) p.roles[id]={operations:[],skills:[]};
    else {delete p.roles[id];p.localLean.roles=setMember(p.localLean.roles,id,false)}
  }
  else if(group==='lean') p.localLean.enabled=on;
  else if(group==='leanRole') p.localLean.roles=setMember(p.localLean.roles,id,on);
  else if(group==='skills'||group==='operations') p.roles[role][group]=setMember(p.roles[role][group],id,on);
  else if(field==='backend') p.localLean.backend=v;
  else if(field){p[field]=v; if(field==='storage'&&v!=='vault')p.learning='off'}
  else if(route&&v) (p.routes[route]??=[]).push(v);
  else return;
  dirty=true;
  if(field==='storage'||group==='role'||route) profileBody();
  preview();
}
function move({op,id,move}) {
  const order=draft.routes[op], i=order.indexOf(id);
  order.splice(i,1);
  if(move!=='remove') order.splice(i+(move==='up'?-1:1),0,id);
  dirty=true;profileBody();preview();
}
function setProfile(item) {
  record={...item,template:boot[screen].find(i=>i.id===item.id)?.template};
  draft=clone(item.settings);dirty=false;renderProfile();
}
async function load(id) {
  const ticket=++page;
  $('view').inert=true;
  try {
    const item=id?await api('load',{kind:kind(),id}):{id:'',settings:screen==='teams'?boot.solo:boot.blank};
    if(ticket===page) setProfile(item);
  } catch(e) {
    if(ticket===page && $('pick')) $('pick').value=record.id;
    throw e;
  } finally {
    if(ticket===page) $('view').inert=false;
  }
}
async function save(name) {
  const data={kind:kind(),settings:{...draft,name:name||draft.name}};
  if(name!==undefined&&!name.trim()) throw Error("Enter a name.");
  if(!name) Object.assign(data,{id:record.id,revision:record.revision});
  else if(record.source) data.source=record.source;
  const before=JSON.stringify(draft);
  const ticket=++page;
  const result=await api('save',data);
  // The committed revision is authoritative even when a refresh would fail.
  // Navigation fetches a fresh list. Never mutate another screen's state.
  if(ticket===page) {
    const item={id:result.id,revision:result.revision,name:result.settings.name,template:false};
    const items=boot[screen], index=items.findIndex(i=>i.id===result.id);
    if(index===-1) items.push(item);
    else items[index]=item;
  }
  if(ticket!==page || before!==JSON.stringify(draft)) {
    if(record?.id===result.id) record=result;
    notify('Earlier edits saved. More changes are pending.');
    return;
  }
  setProfile(result);
  notify('Saved '+result.settings.name);
}
function copy() {
  $('modalTitle').textContent='Save '+kind()+' as';
  $('modalError').textContent='';
  $('name').value=record.id?draft.name+' copy':'';
  $('modal').showModal();$('name').select();
}
$('cancel').onclick=()=>$('modal').close();
$('form').onsubmit=async e=>{
  e.preventDefault();
  const submit=$('form').querySelector('[type=submit]');
  if(submit.disabled)return;
  submit.disabled=true;
  try {await save($('name').value);$('modal').close()}
  catch(err){$('modalError').textContent=err.message}
  finally {submit.disabled=false}
};
$('view').onchange=e=>run(async()=>{
  if(!editors.includes(screen))return;
  const el=e.target;
  if(el.id==='pick') {if(safeLeave()) await load(el.value); else el.value=record.id}
  else if(el.id==='role') {role=el.value;profileBody()}
  else edit(el);
});
$('view').onclick=e=>run(async()=>{
  if(!editors.includes(screen))return;
  const el=e.target.closest('button');
  if(!el)return;
  const d=el.dataset;
  if(d.tab){tab=d.tab;renderProfile()}
  if(d.move)move(d);
  if(d.do==='copy')copy();
  if(d.do==='save')await save();
  if(d.do==='new'&&safeLeave()){tab='sources';await load('')}
  if(d.do==='revert')setProfile(record);
});
async function navigate(name,options={}) {
  if(!safeLeave())return;
  const ticket=++page;
  ++previewId;
  $('view').inert=true;
  $('view').replaceChildren();
  dirty=false;
  try {
    const next=await api('boot');
    if(ticket!==page)return;
    boot=next;screen=name;nav();
    document.title=navItems[name]+' · LTS Research Engine';
    window.scrollTo(0,0);
    if(editors.includes(screen)) {
      tab='sources';
      await load(boot.selected[kind()+'Id']);
    } else {
      const root=document.createElement('div');
      $('view').append(root);
      await show(root,screen,boot,navigate,options);
    }
  } finally {if(ticket===page)$('view').inert=false}
}
$('nav').onclick=e=>{
  const target=e.target.closest('button');
  if(target)run(()=>navigate(target.dataset.nav));
};
run(()=>navigate('dashboard'));
