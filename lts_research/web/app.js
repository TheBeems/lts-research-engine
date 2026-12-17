import {label, sources, text as t} from './labels.js';

const $ = id => document.getElementById(id);
const esc = value => String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const glyphs = {
  profiles:'M4 7h16M4 17h16M9 4v6m6 4v6', add:'M12 5v14M5 12h14', save:'M5 4h12l3 3v13H4V4h1M8 4v6h8V4M8 20v-6h8v6',
  sun:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
  moon:'M20 15a9 9 0 0 1-11-11 9 9 0 1 0 11 11Z',
  snapshot:'M5 4h14v16H5zM8 8h8M8 12h5M8 16h6',
  sqlite:'M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0',
  hawktalk:'M4 12h3l3-7 4 14 3-7h3', 'wiki-mcp':'M3 5q5-2 9 1 4-3 9-1v14q-5-2-9 1-4-3-9-1ZM12 6v14',
  'wiki-http':'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM3 12h18M12 3q8 9 0 18-8-9 0-18',
  'github-evidence':'M12 3l8 3v5q0 7-8 10-8-3-8-10V6ZM8 12l3 3 5-6',
  'lts-cli':'M3 5h18v14H3zM6 9l3 3-3 3m6 0h5', up:'M6 15l6-6 6 6', down:'M6 9l6 6 6-6',
  lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3',
  check:'M5 12l4 4L19 6', arrow:'M4 12h16m-6-6 6 6-6 6',
};
const icon = name => `<svg class="icon" aria-hidden="true" viewBox="0 0 24 24"><path d="${glyphs[name] || glyphs.profiles}"/></svg>`;
const option = (id,name,current) => `<option value="${esc(id)}" ${id===current?'selected':''}>${esc(name)}</option>`;
const select = (name,values,current) => `<label class="field">${esc(label(name))}<select data-field="${esc(name)}">
  ${values.map(v=>option(v,label(v),current)).join('')}</select></label>`;
const toggle = (group,id,checked,name=label(id),disabled=false) =>
  `<input type="checkbox" role="switch" data-group="${group}" data-id="${esc(id)}" aria-label="${esc(name)}"
    ${checked?'checked':''} ${disabled?'disabled':''}>`;
const button = (action,name,svg='',cls='') => `<button data-do="${action}" class="${cls}">${svg?icon(svg):''}${esc(name)}</button>`;
const list = (items,id) => items.map(i=>option(i.id,i.name,id)).join('');
const clone = structuredClone;
const setMember = (array,id,on) => on ? [...new Set([...array,id])] : array.filter(x=>x!==id);
const key = location.hash.slice(1) || sessionStorage.getItem('access');
if (key) sessionStorage.setItem('access',key);
history.replaceState(null,'',location.pathname);
let boot, record, draft, dirty=false, screen='profiles', tab='sources', role='researcher', page=0, previewId=0;
let noticeTimer;
function notify(msg,error=false) {
  clearTimeout(noticeTimer);
  $('notice').textContent=msg;
  $('notice').className=error?'error':'';
  $('notice').hidden=false;
  noticeTimer=setTimeout(()=>$('notice').hidden=true,5500);
}
async function api(action,data={}) {
  const res=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','X-Session':key||''},
    body:JSON.stringify({action,data})});
  if (res.status===403) throw Error('Open the private workspace link printed by the running engine.');
  const result=await res.json();
  if (!res.ok) throw Error(result.error||'Unable to complete this operation.');
  return result;
}
const run = fn=>Promise.resolve().then(fn).catch(err=>notify(err.message,true));
function setTheme(dark) {
  document.documentElement.dataset.theme=dark?'dark':'light';
  $('theme').innerHTML=icon(dark?'sun':'moon')+(dark?'Light mode':'Dark mode');
}
setTheme(localStorage.theme?localStorage.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches);
$('theme').onclick=()=>{setTheme(document.documentElement.dataset.theme!=='dark');localStorage.theme=document.documentElement.dataset.theme};
const navItems = {profiles:t.profiles};
function nav() {
  $('nav').innerHTML=Object.entries(navItems).map(([k,v])=>
    `<button data-nav="${k}" ${k===screen?'aria-current="page"':''}>${icon(k)}${v}</button>`).join('');
}
function safeLeave() {return !dirty||confirm('Discard unsaved changes?')}
window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=true}};
function title(name,sub,actions='') {
  return `<header><div><h1>${esc(name)}</h1><p>${esc(sub)}</p></div><div class="actions">${actions}</div></header>`;
}
function row(name,sub,control,svg='') {
  return `<div class="row">${svg?`<span class="tile">${icon(svg)}</span>`:''}<div class="grow"><strong>${esc(name)}</strong>
    ${sub?`<small>${esc(sub)}</small>`:''}</div>${control}</div>`;
}
const tabs = ['sources','order','roles','prefs','lean'];
function renderProfile() {
  const fixed=!record.id||record.template;
  $('view').innerHTML=title(t.profiles,'Choose what each research role can use.',
    button('new','New profile','add') + (fixed?'':button('copy','Save as'))+
    button(fixed?'copy':'save',fixed?'Save as':'Save changes','save','primary'))+
    `<div class="picker"><label>Editing<select aria-label="Profile" id="pick">
      ${record.id?'':option('','Blank profile','')}${list(boot.profiles,record.id)}</select></label>
      <span class="badge" id="badge"></span><span class="grow"></span>
      ${button('revert','Reset edits','','link')}</div>
    <div class="columns"><section class="panel"><div class="tabs">${tabs.map(id=>`<button class="${id===tab?'active':''}" data-tab="${id}">${t[id]}</button>`).join('')}</div>
    <div id="body"></div></section><aside class="panel" id="access"></aside></div>`;
  profileBody(); preview();
}
function profileBody() {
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
      ${select('learning',p.storage==='vault'?['off','observe','advise']:['off'],p.learning)}
      ${select('output',['compact','adaptive','full','native'],p.output)}</div>
      <p class="hint">Observation requires writable history. Choosing read-only or disabled history stops learning.</p>
      <div class="section">Performance</div>`+Object.entries(p.performance).map(([id,on])=>row(label(id),'',toggle('performance',id,on))).join('');
  }
  if(tab==='lean') {
    const lean=p.localLean;
    html=row('Request local Lean','This static build blocks local execution.',toggle('lean','enabled',lean.enabled,'Request local Lean'),'lock')+
      `<div class="fields">${select('backend',['lean-lsp-mcp','lean-tools-mcp'],lean.backend)}</div>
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
    const p=await api('preview',{kind:'profile',settings:draft});
    if(id!==previewId||!$('access')) return;
    const reachable=new Set(Object.values(p.roles).flatMap(r=>Object.values(r.operations)).flatMap(o=>[o.primary,...o.fallbacks]).filter(Boolean));
    const selected=draft.providers;
    const list=selected.map(k=>[k,p.providers[k]==='eligible'&&!reachable.has(k)?'No route':t[p.providers[k]]]);
    $('access').innerHTML=`<h2>${t.access}</h2><p>Preview of your current settings</p>
      <div class="metric"><b>${reachable.size}</b> of ${selected.length} selected sources eligible</div>
      ${list.map(([id,status])=>`<div class="stat"><span>${label(id)}</span><strong class="${status===t.eligible?'ok':'warn'}">${status}</strong></div>`).join('')}
      <hr><div class="stat">History<strong>${label(p.storage)}</strong></div>
      <div class="stat">Local Lean<strong class="${p.localLean.enabled?'warn':''}">${p.localLean.enabled?'Blocked by policy':'Off'}</strong></div>
      <details><summary>Role permissions</summary>${Object.entries(p.roles).map(([k,r])=>`<h3>${label(k)}</h3>
      ${Object.entries(r.operations).map(([op,o])=>`<small>${label(op)} · ${o.primary?label(o.primary):t[o.status]}</small>`).join('')}
      <small>${r.skills.length} approved guides</small>`).join('')||'No roles selected'}</details>
      <p class="foot">${icon('lock')} No provider has been started or probed.</p>`;
    $('access').dataset.ready=record.id;
  } catch(e) { if(id===previewId&&$('access')) $('access').textContent=e.message; }
}
function edit(input) {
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
  record={...item,template:boot.profiles.find(i=>i.id===item.id)?.template};
  draft=clone(item.settings);dirty=false;renderProfile();
}
async function load(id) {
  const ticket=++page;
  $('view').inert=true;
  try {
    const item=id?await api('load',{kind:'profile',id}):{id:'',settings:boot.blank};
    if(ticket===page) setProfile(item);
  } catch(e) {
    if(ticket===page && $('pick')) $('pick').value=record.id;
    throw e;
  } finally {
    if(ticket===page) $('view').inert=false;
  }
}
async function save(name) {
  const data={kind:'profile',settings:{...draft,name:name||draft.name}};
  if(name!==undefined&&!name.trim()) throw Error("Enter a name.");
  if(!name) Object.assign(data,{id:record.id,revision:record.revision});
  else if(record.source) data.source=record.source;
  const before=JSON.stringify(draft);
  const ticket=++page;
  const result=await api('save',data);
  boot=await api('boot');
  if(ticket!==page || before!==JSON.stringify(draft)) {
    if(record.id===result.id) record=result;
    notify('Earlier edits saved. More changes are pending.');
    return;
  }
  setProfile(result);
  notify('Saved '+result.settings.name);
}
function copy() {
  $('modalTitle').textContent='Save profile as';
  $('modalError').textContent='';
  $('name').value=record.id?draft.name+' copy':'';
  $('modal').showModal();$('name').select();
}
$('cancel').onclick=()=>$('modal').close();
$('form').onsubmit=async e=>{
  e.preventDefault();
  try {await save($('name').value);$('modal').close()}
  catch(err){$('modalError').textContent=err.message}
};
$('view').onchange=e=>run(async()=>{
  const el=e.target;
  if(el.id==='pick') {if(safeLeave()) await load(el.value); else el.value=record.id}
  else if(el.id==='role') {role=el.value;profileBody()}
  else edit(el);
});
$('view').onclick=e=>run(async()=>{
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
run(async()=>{
  boot=await api('boot');
  nav();await load(boot.selected.profileId);
});
