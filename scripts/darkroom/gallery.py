"""Owner inspection gallery: one self-contained HTML file, no CDN, no framework, no network.

Decisions are stored in localStorage keyed by ``asset_id + ':' + sha256`` and can be exported or
imported as JSON. Nothing is pre-approved. If an approved asset's current sha256 differs from the
sha256 recorded with the approval, the card is flagged HASH_MISMATCH.
"""
from __future__ import annotations

import html
import json

DECISIONS = ("APPROVE", "REJECT", "REQUEST_REPLACEMENT", "APPROVE_DISPLAY_ONLY", "APPROVE_CALIBRATION_CANDIDATE")

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file: data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'">
<meta name="referrer" content="no-referrer">
<title>DARKROOM owner review - PRIVATE</title>
<style>
body{font:14px system-ui,sans-serif;margin:0;background:#f4f4f2;color:#222}
header{position:sticky;top:0;background:#222;color:#fff;padding:8px 12px;z-index:5}
header select,header input,header button{margin:2px 4px 2px 0;font-size:13px}
#counters span{margin-right:12px}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px;padding:10px}
.card{background:#fff;border:2px solid #ccc;border-radius:6px;padding:8px}
.card.sel{border-color:#06c}.card.APPROVE,.card.APPROVE_DISPLAY_ONLY,.card.APPROVE_CALIBRATION_CANDIDATE{background:#eefbe9}
.card.REJECT{background:#fde9e9}.card.REQUEST_REPLACEMENT{background:#fff6dc}
.card img{width:100%;height:190px;object-fit:contain;background:#ddd;cursor:zoom-in}
.meta{font-size:12px;line-height:1.35;word-break:break-all}.warn{color:#b00;font-weight:bold}
.unk{color:#888;font-style:italic}.acts button{font-size:11px;margin:2px}
#missing{padding:8px 12px;background:#fff3f3;border-bottom:3px solid #b00;font-size:13px}
#missing table{border-collapse:collapse;margin-top:4px}#missing td,#missing th{border:1px solid #ccc;padding:2px 5px;font-size:11px;text-align:center}
#missing .no{background:#d22;color:#fff;font-weight:bold}#missing .yes{background:#2a2;color:#fff}
#zoom{display:none;position:fixed;inset:0;background:#000d;z-index:9;overflow:auto}
#zoom img{display:block;margin:auto;max-width:none}#zoom .cap{color:#fff;padding:6px}
#cmp{display:none;position:fixed;inset:0;background:#111;z-index:8;color:#fff}
#cmp .pane{width:50%;height:92%;float:left;overflow:auto}#cmp img{max-width:100%}
</style></head><body>
<header>
<b>DARKROOM - PRIVATE INTERNAL REVIEW</b> (nothing is pre-approved; local files only; uniform-look candidates = white/transparent + orthogonal, listed first; no background was removed)<br>
<select id="f_make"></select><select id="f_model"></select><select id="f_gen"></select><select id="f_trim"></select>
<select id="f_view"></select><select id="f_bg"></select><select id="f_status"></select><input id="q" placeholder="search" size="18">
<button id="exp">Export decisions JSON</button><label>Import <input type="file" id="imp" accept=".json"></label>
<button id="cmpbtn">Compare selected (c)</button>
<div id="counters"></div>
<small>Keys: arrows = move, Enter/z = zoom, 1 APPROVE, 2 REJECT, 3 REQUEST_REPLACEMENT, 4 APPROVE_DISPLAY_ONLY, 5 APPROVE_CALIBRATION_CANDIDATE, x = toggle compare mark, Esc = close</small>
</header>
<div id="missing"></div>
<div id="grid"></div>
<div id="zoom"><div class="cap"></div><img alt=""></div>
<div id="cmp"><div class="pane" id="cmpA"></div><div class="pane" id="cmpB"></div></div>
<script id="data" type="application/json">__DATA__</script>
<script>
"use strict";
const D=JSON.parse(document.getElementById('data').textContent);
const A=D.assets, ACTS=__ACTS__, LS='darkroom.decisions.v1';
const VIEWS=['FRONT','FRONT_LEFT','LEFT','REAR_LEFT','REAR','REAR_RIGHT','RIGHT','FRONT_RIGHT'];
let dec=JSON.parse(localStorage.getItem(LS)||'{}'), cur=0, marks=[];
let viewTags=JSON.parse(localStorage.getItem(LS+'.views')||'{}');
const key=a=>a.asset_id+':'+a.sha256;
function save(){localStorage.setItem(LS,JSON.stringify(dec));}
function lookup(a){ // exact key first; then any approval for this asset with a different sha => mismatch
  if(dec[key(a)]) return {d:dec[key(a)],mismatch:false};
  for(const k in dec){ if(k.startsWith(a.asset_id+':') && dec[k].decision.startsWith('APPROVE')) return {d:dec[k],mismatch:true}; }
  return {d:null,mismatch:false};}
const U=v=>v==null||v===''?'<span class="unk">unknown</span>':esc(v);
function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function opts(id,label,vals){const s=document.getElementById(id);s.innerHTML='<option value="">'+label+': all</option>'+[...new Set(vals)].sort().map(v=>'<option>'+esc(v)+'</option>').join('');s.onchange=render;}
const val=(a,f)=>a[f]==null?'unknown':String(a[f]);
opts('f_make','manufacturer',A.map(a=>val(a,'manufacturer')));opts('f_model','model',A.map(a=>val(a,'model')));
opts('f_gen','generation',A.map(a=>val(a,'generation')));opts('f_trim','trim',A.map(a=>val(a,'trim')));
opts('f_view','view',A.map(a=>val(a,'view')));opts('f_bg','background',A.map(a=>val(a,'background_type')));opts('f_status','decision',['UNDECIDED','HASH_MISMATCH'].concat(ACTS));
document.getElementById('q').oninput=render;
function visible(){const g=id=>document.getElementById(id).value,q=document.getElementById('q').value.toLowerCase();
  return A.filter(a=>{const L=lookup(a),st=L.mismatch?'HASH_MISMATCH':(L.d?L.d.decision:'UNDECIDED');
    return (!g('f_make')||val(a,'manufacturer')==g('f_make'))&&(!g('f_model')||val(a,'model')==g('f_model'))&&
    (!g('f_gen')||val(a,'generation')==g('f_gen'))&&(!g('f_trim')||val(a,'trim')==g('f_trim'))&&
    (!g('f_view')||val(a,'view')==g('f_view'))&&(!g('f_bg')||val(a,'background_type')==g('f_bg'))&&(!g('f_status')||st==g('f_status'))&&
    (!q||JSON.stringify(a).toLowerCase().includes(q));});}
function fmt(n){return n>1048576?(n/1048576).toFixed(2)+' MB':(n/1024).toFixed(0)+' KB';}
function render(){const V=visible();if(cur>=V.length)cur=Math.max(0,V.length-1);
  const g=document.getElementById('grid');
  g.innerHTML=V.map((a,i)=>{const L=lookup(a),d=L.d;const cls=(d&&!L.mismatch?d.decision:'')+(i==cur?' sel':'');
   return '<div class="card '+cls+'" data-i="'+i+'"><img loading="lazy" src="'+esc(a.local_href)+'" alt="'+esc(a.asset_id)+'">'+
   '<div class="meta"><b>'+esc(a.asset_id)+'</b> '+(marks.includes(a.asset_id)?'[compare]':'')+'<br>'+
   U(a.manufacturer)+' / '+U(a.model)+' / gen '+U(a.generation)+' / trim '+U(a.trim)+'<br>view '+U(a.view)+
   ' ('+esc(a.view_source||'none')+', '+esc(a.view_straightness||'UNKNOWN')+') &middot; class '+esc(a.classification)+'<br>'+
   'background '+esc(a.background_type||'UNKNOWN')+(a.uniform_look_candidate?' <b>UNIFORM-LOOK CANDIDATE</b>':'')+
   ' &middot; bg-removal terms: '+esc(a.background_removal_terms||'UNKNOWN')+'<br>'+
   'native '+a.width+'x'+a.height+' &middot; '+fmt(a.bytes)+' &middot; '+esc(a.mime)+(a.width<2000&&a.height<2000?' <span class="warn">LIMITED_RESOLUTION</span>':'')+'<br>'+
   'sha256 '+esc(a.sha256.slice(0,16))+'&hellip; '+(a.duplicate_of?'<span class="warn">EXACT DUP of '+esc(a.duplicate_of)+'</span>':'')+
   (a.near_duplicates&&a.near_duplicates.length?' <span class="warn">near-dup: '+esc(a.near_duplicates.join(', '))+'</span>':'')+'<br>'+
   'pilot: '+esc(a.pilot_reason||'')+'<br>scope '+esc(a.scope)+' &middot; subs '+esc(a.submissions.join(','))+'<br>'+
   '<a href="'+esc(a.source_url)+'" target="_blank" rel="noopener noreferrer">source link</a>'+
   (L.mismatch?'<br><span class="warn">HASH_MISMATCH: approval recorded for sha '+esc(d.sha256.slice(0,16))+'</span>':'')+
   (d&&!L.mismatch?'<br><b>'+esc(d.decision)+'</b> '+esc(d.comment||'')+' <small>'+esc(d.at)+'</small>':'')+
   '</div><div class="acts">'+
   '<select data-v="1"><option value="">owner view tag: '+esc((viewTags[key(a)]||'none'))+'</option>'+VIEWS.map(v=>'<option>'+v+'</option>').join('')+'</select><br>'+
   ACTS.map((x,k)=>'<button data-a="'+x+'">'+(k+1)+' '+x+'</button>').join('')+'</div></div>';}).join('');
  g.querySelectorAll('select[data-v]').forEach(s=>{s.onclick=e=>e.stopPropagation();s.onchange=e=>{
    const a=visible()[+s.closest('.card').dataset.i];if(s.value){viewTags[key(a)]=s.value;}else{delete viewTags[key(a)];}
    localStorage.setItem(LS+'.views',JSON.stringify(viewTags));render();};});
  g.querySelectorAll('.card').forEach(c=>{const i=+c.dataset.i;c.querySelector('img').onclick=()=>{cur=i;zoom();};
    c.onclick=e=>{if(e.target.dataset.a){cur=i;act(e.target.dataset.a);}else{cur=i;render();}};});
  counters(V);missing();}
function counters(V){const c={UNDECIDED:0,HASH_MISMATCH:0};ACTS.forEach(x=>c[x]=0);
  A.forEach(a=>{const L=lookup(a);c[L.mismatch?'HASH_MISMATCH':(L.d?L.d.decision:'UNDECIDED')]++;});
  document.getElementById('counters').innerHTML='<span>shown '+V.length+'/'+A.length+'</span>'+Object.entries(c).map(([k,v])=>'<span>'+k+': '+v+'</span>').join('');}
function grid(title,m){return '<b>'+title+'</b><table><tr><th>family</th>'+VIEWS.map(v=>'<th>'+v+'</th>').join('')+'<th>missing</th></tr>'+
  Object.entries(m).map(([k,v])=>'<tr><td style="text-align:left">'+esc(k)+'</td>'+VIEWS.map(x=>v.includes(x)?'<td class="no">MISSING</td>':'<td class="yes">ok</td>').join('')+'<td><b>'+v.length+'/8</b></td></tr>').join('')+'</table>';}
function missing(){document.getElementById('missing').innerHTML='<div style="font-size:15px;color:#b00"><b>MISSING VIEWS</b> - pilot '+D.pilot_filled+'/'+D.pilot_total+
  ' slots candidate-filled (none approved). Downloads without a known view count as missing.</div>'+grid('FIRST LIGHT pilot (identity-evidenced only)',D.missing_views)+
  (Object.keys(D.family_missing).length?grid('All downloaded families',D.family_missing):'');}
function act(x){const V=visible(),a=V[cur];if(!a)return;const c=prompt(x+' '+a.asset_id+' - optional comment:','');if(c===null)return;
  dec[key(a)]={asset_id:a.asset_id,sha256:a.sha256,decision:x,comment:c,at:new Date().toISOString()};save();render();}
function zoom(){const a=visible()[cur];if(!a)return;const z=document.getElementById('zoom');z.querySelector('img').src=a.local_href;
  z.querySelector('.cap').textContent=a.asset_id+' - native '+a.width+'x'+a.height+' (100%, scroll to pan; Esc closes)';z.style.display='block';}
function compare(){const sel=A.filter(a=>marks.includes(a.asset_id));if(sel.length!=2){alert('Mark exactly two assets with x');return;}
  ['cmpA','cmpB'].forEach((id,i)=>document.getElementById(id).innerHTML='<div>'+esc(sel[i].asset_id)+' '+sel[i].width+'x'+sel[i].height+'</div><img src="'+esc(sel[i].local_href)+'">');
  document.getElementById('cmp').style.display='block';}
document.getElementById('cmpbtn').onclick=compare;
document.getElementById('zoom').onclick=()=>document.getElementById('zoom').style.display='none';
document.getElementById('cmp').onclick=()=>document.getElementById('cmp').style.display='none';
document.getElementById('exp').onclick=()=>{const b=new Blob([JSON.stringify({schema:'darkroom-owner-decisions-v1',exported:new Date().toISOString(),decisions:dec,view_tags:viewTags},null,1)],{type:'application/json'});
  const l=document.createElement('a');l.href=URL.createObjectURL(b);l.download='OWNER_DECISIONS.json';l.click();};
document.getElementById('imp').onchange=e=>{const f=e.target.files[0];if(!f)return;f.text().then(t=>{const j=JSON.parse(t);
  for(const [k,v] of Object.entries(j.decisions||{})){if(v&&ACTS.includes(v.decision)&&k==v.asset_id+':'+v.sha256)dec[k]=v;}
  for(const [k,v] of Object.entries(j.view_tags||{})){if(VIEWS.includes(v))viewTags[k]=v;}
  localStorage.setItem(LS+'.views',JSON.stringify(viewTags));save();render();});};
document.onkeydown=e=>{if(e.target.tagName=='INPUT')return;const n=visible().length,cols=Math.max(1,Math.floor(document.getElementById('grid').clientWidth/310));
  if(e.key=='Escape'){document.getElementById('zoom').style.display='none';document.getElementById('cmp').style.display='none';return;}
  if(e.key=='ArrowRight')cur=Math.min(n-1,cur+1);else if(e.key=='ArrowLeft')cur=Math.max(0,cur-1);
  else if(e.key=='ArrowDown')cur=Math.min(n-1,cur+cols);else if(e.key=='ArrowUp')cur=Math.max(0,cur-cols);
  else if(e.key=='Enter'||e.key=='z'){zoom();return;}else if(e.key=='c'){compare();return;}
  else if(e.key=='x'){const a=visible()[cur];if(a){marks=marks.includes(a.asset_id)?marks.filter(m=>m!=a.asset_id):marks.concat(a.asset_id).slice(-2);}}
  else if('12345'.includes(e.key)&&e.key.length==1){act(ACTS[+e.key-1]);return;}else return;
  e.preventDefault();render();const s=document.querySelector('.card.sel');if(s)s.scrollIntoView({block:'nearest'});};
render();
</script></body></html>
"""


def build_gallery(assets: list[dict], missing_views: dict, pilot_filled: int, pilot_total: int,
                  family_missing: dict | None = None) -> str:
    for a in assets:
        if a.get("decision") or a.get("approved"):
            raise ValueError("gallery input must not carry pre-approved decisions")
    data = {"assets": assets, "missing_views": missing_views, "pilot_filled": pilot_filled, "pilot_total": pilot_total,
            "family_missing": family_missing or {}}
    blob = json.dumps(data, ensure_ascii=True).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", blob).replace("__ACTS__", json.dumps(list(DECISIONS)))


__all__ = ["build_gallery", "DECISIONS", "html"]
