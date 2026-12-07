import http from "node:http";
import { loadInventory, filterRows } from "./ledger-data.mjs";
const args=process.argv.slice(2);
const portIndex=args.findIndex(a=>a==="--port"||a==="-p");
const port=portIndex<0?3199:Number(args[portIndex+1]);
if(!Number.isInteger(port)||port<1||port>65535) throw Error("Invalid port");
const escape = input => String(input ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const option=(value,selected)=>`<option value="${escape(value)}"${value===selected?" selected":""}>${escape(value)}</option>`;
const css=`*{box-sizing:border-box}body{margin:0;background:#f4f7f6;color:#172623;font:15px/1.5 system-ui,sans-serif}header{background:#142323;color:#fff;padding:22px max(20px,calc((100vw - 1180px)/2));font-size:20px;font-weight:700}main{max-width:1180px;margin:auto;padding:28px 20px 60px}h1{font-size:clamp(28px,4vw,40px);margin:0 0 8px}p{margin:0 0 12px}.muted{color:#536762}.filters{display:grid;grid-template-columns:2fr 1fr 1fr auto;gap:12px;padding:18px;background:white;border:1px solid #d5e0dc;border-radius:12px;margin:20px 0}label{display:grid;gap:5px;font-weight:600;min-width:0}input,select,button{font:inherit;border:1px solid #b6cac3;border-radius:6px;padding:10px;min-width:0;width:100%;background:#fff;color:#172623}button{background:#48b395;cursor:pointer;font-weight:700;align-self:end}a{color:#246f5d}.make{margin:28px 0 8px;font-size:23px}details{background:#fff;border:1px solid #d5e0dc;border-radius:8px;margin:7px 0;overflow:hidden}summary{cursor:pointer;padding:12px 15px;display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:10px}summary::-webkit-details-marker{display:none}summary strong::before{content:"+ ";color:#287961}details[open] summary strong::before{content:"− "}summary span{font-size:13px;color:#536762}.details{border-top:1px solid #e0e9e5;padding:12px 16px;display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}dt{font-size:12px;color:#536762}dd{margin:0;font-weight:600;overflow-wrap:anywhere}.note{padding:10px 12px;border-left:3px solid #48b395;background:#e8f4ef}.result{margin:16px 0;font-weight:650}@media(max-width:700px){.filters{grid-template-columns:1fr}summary{grid-template-columns:1fr;gap:3px}.details{grid-template-columns:1fr 1fr}}`;
function page(data,url) {
  const q=url.searchParams.get("q")??"", make=url.searchParams.get("make")??"", category=url.searchParams.get("category")??"";
  const makes=[...new Set(data.rows.map(row=>row.make))].sort((a,b)=>a.localeCompare(b));
  const categories=[...new Set(data.rows.map(row=>row.category))].sort();
  const rows=filterRows(data.rows,q,make,category);
  const grouped=new Map();
  for(const row of rows){if(!grouped.has(row.make))grouped.set(row.make,[]);grouped.get(row.make).push(row);}
  const sections=[...grouped].map(([brand,items])=>`<section><h2 class="make">${escape(brand)} <small class="muted">(${items.length})</small></h2>${items.map(row=>`<details data-entry-id="${escape(row.id)}"${rows.length<=25?" open":""}><summary><strong>${escape(row.name)}</strong><span>${escape(row.category)} · ${escape(row.status)}</span></summary><dl class="details">${row.fields.length?row.fields.map(([label,value])=>`<div><dt>${escape(label)}</dt><dd>${escape(value)}</dd></div>`).join(""):"<div><dt>Specifications</dt><dd>Not available in this record</dd></div>"}</dl></details>`).join("")}</section>`).join("");
  const c=data.counts;
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>CarAutopsy — Vehicle inventory</title><style>${css}</style></head><body><header>CarAutopsy</header><main><h1>Vehicle inventory</h1><p class="muted">Search every available record from the checked-in research and vehicle files. Select any row to see its recorded details here.</p><p class="note">Private local research preview. Original research observations are unverified and may have later corrections. Repeated vehicles from different sources remain separate; these are not unique-car counts or current offers. Missing values are not invented.</p><form class="filters" action="/" method="get"><label>Search<input name="q" value="${escape(q)}" placeholder="Tesla, BYD, ID.3…"></label><label>Manufacturer<select name="make"><option value="">All manufacturers</option>${makes.map(x=>option(x,make)).join("")}</select></label><label>Record type<select name="category"><option value="">All record types</option>${categories.map(x=>option(x,category)).join("")}</select></label><button type="submit">Search</button></form><p><a href="/">Clear filters</a></p><p class="muted">${makes.length} manufacturer labels · ${c.families} family ledger rows · ${c.leads} additional family proposals · ${c.atlas} research observations · ${c.canonical} catalogue records · ${c.candidates} approximate candidates · ${c.linked} linked NEXUS observations</p><p class="result">${rows.length} matching source records</p>${sections||"<p>No matching records.</p>"}</main></body></html>`;
}
const server=http.createServer(async(req,res)=>{
  res.setHeader("Cache-Control","no-store");
  res.setHeader("X-Content-Type-Options","nosniff");
  res.setHeader("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'");
  if(req.method!=="GET"&&req.method!=="HEAD"){res.writeHead(405,{"Allow":"GET, HEAD"});res.end();return;}
  const url=new URL(req.url??"/","http://127.0.0.1");
  if(url.pathname==="/favicon.ico"){res.writeHead(204);res.end();return;}
  if(url.pathname!=="/"){res.writeHead(302,{Location:"/"});res.end();return;}
  res.setHeader("Content-Type","text/html; charset=utf-8");
  try{const data=await loadInventory();res.end(req.method==="HEAD"?"":page(data,url));}
  catch(error){console.error("Inventory load failed:",error);res.statusCode=503;res.end("<!doctype html><h1>Vehicle inventory could not be loaded</h1><p>Check the local terminal for the missing or invalid source file.</p>");}
});
server.on("error",error=>{console.error(error.message);process.exitCode=1;});
server.listen(port,"127.0.0.1",()=>console.log("CarAutopsy inventory: http://127.0.0.1:"+port+"/"));
