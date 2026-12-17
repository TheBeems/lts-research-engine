import {label} from './labels.js';

const $ = id => document.getElementById(id);
const esc = value => String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const glyphs = {
  dashboard:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  research:'M9 3h6m-5 0v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3M8 14h8',
  teams:'M12 9a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM2 21v-2a6 5 0 0 1 12 0v2M16 5a4 4 0 0 1 0 8m1 2q5 1 5 6',
  vault:'M3 5h18v4H3zM5 9v11h14V9M10 13h4',
  insights:'M4 20V9m6 11V4m6 16v-7m5 7H2',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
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
function title(name,sub,actions='') {
  return `<header><div><h1>${esc(name)}</h1><p>${esc(sub)}</p></div><div class="actions">${actions}</div></header>`;
}
function row(name,sub,control,svg='') {
  return `<div class="row">${svg?`<span class="tile">${icon(svg)}</span>`:''}<div class="grow"><strong>${esc(name)}</strong>
    ${sub?`<small>${esc(sub)}</small>`:''}</div>${control}</div>`;
}

export {$,esc,icon,option,select,toggle,button,list,clone,setMember,notify,api,run,title,row};
