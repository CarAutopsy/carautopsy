import http from 'node:http';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { readFileSync, existsSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { DatabaseSync } from 'node:sqlite';

// Reference families from the Tesla AT/DE support-table research in #344.
// A selected year is a customer assertion, NOT proof of trim applicability.
export const references = [
 ['Model 3','Pre-Highland',2017,2023,'RWD'],
 ['Model 3','Pre-Highland',2017,2023,'Long Range AWD'],
 ['Model 3','Pre-Highland',2018,2023,'Performance AWD'],
 ['Model 3','Pre-Highland',2017,2023,'Standard Range Plus'],
 ['Model 3','Highland',2023,2026,'RWD (standard)'],
 ['Model 3','Highland',2023,2026,'Premium RWD'],
 ['Model 3','Highland',2023,2026,'Premium Long Range RWD'],
 ['Model 3','Highland',2023,2026,'Premium Long Range AWD'],
 ['Model 3','Highland',2023,2026,'Performance AWD'],
 ['Model Y','Pre-Juniper',2020,2024,'RWD'],
 ['Model Y','Pre-Juniper',2020,2024,'Long Range RWD'],
 ['Model Y','Pre-Juniper',2020,2024,'Long Range AWD'],
 ['Model Y','Pre-Juniper',2020,2024,'Performance AWD'],
 ['Model Y','Juniper',2025,2026,'RWD (standard)'],
 ['Model Y','Juniper',2025,2026,'Long Range RWD'],
 ['Model Y','Juniper',2025,2026,'Premium RWD'],
 ['Model Y','Juniper',2025,2026,'Premium Long Range RWD'],
 ['Model Y','Juniper',2025,2026,'Premium Long Range AWD'],
 ['Model Y','Juniper',2025,2026,'Performance AWD'],
].map(([model,generation,from,to,version],i)=>({id:String(i),model,generation,from,to,version}));
// Bind the reviewed pilot to the actual tracked inventory snapshot. A different
// database must be reviewed/re-pinned; never fall back to arbitrary local data.
const snapshot = Object.freeze({db:"a834dec0959355d89c392a5a93389667a44ec679",inventory:"bfb8b12f40f46919001c73ee0aadda19c48f9dbb",pilot:"8bb39d2d5ac35078588004a14e4309e03f22bdf7"});
const gitBlobHash = bytes => createHash("sha1").update("blob "+bytes.length+"\0").update(bytes).digest("hex");
export const groupByReference = Object.freeze({
 "1":"tesla.model-3.pre-highland.lr_awd",
 "2":"tesla.model-3.pre-highland.performance",
 "3":"tesla.model-3.pre-highland.sr_plus",
 "4":"tesla.model-3.highland.base_rwd",
 "6":"tesla.model-3.highland.lr_rwd",
 "7":"tesla.model-3.highland.lr_awd",
 "8":"tesla.model-3.highland.performance",
 "9":"tesla.model-y.pre-juniper.base_rwd",
 "11":"tesla.model-y.pre-juniper.lr_awd",
 "12":"tesla.model-y.pre-juniper.performance",
 "13":"tesla.model-y.juniper.base_rwd",
 "16":"tesla.model-y.juniper.lr_rwd",
 "17":"tesla.model-y.juniper.lr_awd",
 "18":"tesla.model-y.juniper.performance"
});
const specColumns = ["electric_continuous_power_kw","electric_peak_power_kw","battery_usable_kwh","battery_gross_kwh","battery_unspecified_kwh","wltp_consumption_kwh_100km","measured_consumption_kwh_100km","wltp_range_km","measured_range_km","at_own_weight_kg","curb_weight_kg","gross_vehicle_weight_kg"];
export function readLedger() {
 const dir = new URL("../../data/inventory/", import.meta.url);
 const checked = (name, hash) => {
  let bytes = readFileSync(new URL(name,dir));
  // Windows Git checkouts may use CRLF for tracked JSON text.
  if(name.endsWith(".json")&&gitBlobHash(bytes)!==hash)bytes=Buffer.from(bytes.toString("utf8").replace(/\r\n/g,"\n"),"utf8");
  if (gitBlobHash(bytes)!==hash) throw Error("Inventory snapshot differs from the reviewed checkout.");
  return bytes;
 };
 const inventory = JSON.parse(checked("consolidated_vehicle_inventory.json",snapshot.inventory));
 const pilot = JSON.parse(checked("tesla_commercial_reconciliation_pilot.json",snapshot.pilot));
 if(inventory.nexus_scope!=="PUBLIC_ONLY"||inventory.safeguards?.local_only_excluded!==true||inventory.safeguards?.quarantined_specs_withheld!==true||pilot.scope!=="PUBLIC_ONLY"||pilot.source_inventory_git_blob!==snapshot.inventory)throw Error("Inventory scope is not the reviewed snapshot.");
 const dbPath=fileURLToPath(new URL("carautopsy.db",dir));
 if(existsSync(dbPath+"-wal")||existsSync(dbPath+"-journal"))throw Error("Inventory has active journal; read-only snapshot required.");
 checked("carautopsy.db",snapshot.db);
 const db=new DatabaseSync(dbPath,{readOnly:true});
 try {
  db.exec("PRAGMA query_only=ON");
  const rows=db.prepare("SELECT config_id,make,model,generation,variant,model_year,drivetrain,body_style,identity_status,source_count,conflict_count,quarantine_count,"+specColumns.join(",")+" FROM configurations WHERE make=? AND model IN (?,?) ORDER BY config_id").all("Tesla","Model 3","Model Y");
  const sourceRows=inventory.configurations.filter(x=>x.make==="Tesla"&&["Model 3","Model Y"].includes(x.model));
  const sources=new Map(sourceRows.map(x=>[x.config_id,x]));
  const groups=pilot.commercial_groups.map(g=>({id:g.commercial_group_id,model:g.model,generation:g.generation,label:g.commercial_label,members:g.members.map(m=>m.config_id)}));
  const unresolved=pilot.unresolved_observations.map(r=>r.config_id);
  const mapped=[...groups.flatMap(g=>g.members),...unresolved];
  const ids=rows.map(r=>r.config_id);
  if(rows.length!==pilot.source_records||sourceRows.length!==rows.length||new Set(mapped).size!==mapped.length||mapped.length!==rows.length||mapped.some(id=>!ids.includes(id)))throw Error("Tesla pilot does not cover the exact SQLite record set.");
  const prices=db.prepare("SELECT market,price_value,currency,price_basis,price_date,vat_status FROM market_observations WHERE config_id=? ORDER BY market,price_date,price_value");
  const conflicts=db.prepare("SELECT field_name,kept_value,conflicting_value FROM conflicts WHERE config_id=? ORDER BY field_name,id");
  const records=rows.map(row=>{
   const source=sources.get(row.config_id);
   if(!source||["model","generation","variant","model_year","identity_status"].some(k=>(source[k]??null)!==(row[k]??null))||specColumns.some(k=>(source.specs[k]??null)!==(row[k]??null)))throw Error("SQLite and JSON inventory disagree.");
   return {...row,prices:prices.all(row.config_id),conflicts:conflicts.all(row.config_id)};
  });
  const run=db.prepare("SELECT run_id,generated_at FROM ingestion_runs ORDER BY run_id DESC LIMIT 1").get();
  const total=db.prepare("SELECT COUNT(*) AS count FROM configurations").get().count;
  if(total!==inventory.summary.unique_configurations)throw Error("Inventory count mismatch.");
  return {total,teslaCount:records.length,groups,unresolved,records,run:run??null,snapshot:snapshot.db};
 }finally{db.close();}
}
const fields=[['gross_price_eur','Gross purchase price incl. mandatory fees (€)',1,1000000,.01],['own_weight_kg','Registered own weight (kg)',1,3500,1],['maximum_mass_kg','Maximum permissible mass (kg)',1,3500,1],['continuous_power_kw','Registered continuous power (kW)',1,1000,.1],['consumption_kwh_100km','Electricity consumption (kWh/100 km)',.1,100,.1],['annual_km','Annual distance (km)',1,1000000,1],['years','Ownership duration (years)',1,20,1],['electricity_tariff','Electricity price (€/kWh)',0,10,.01],['resale','Expected resale value (€)',0,1000000,.01],['fees','Additional acquisition fees (€)',0,1000000,.01]];
const iso=v=>typeof v==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(v)&&!Number.isNaN(Date.parse(v))&&new Date(v).toISOString().slice(0,10)===v;
export function buildRequest(v){
 if(!['AT','DE'].includes(v.country)||!['new','used'].includes(v.condition)||!['Model 3','Model Y'].includes(v.model))throw Error('Choose a country, vehicle and acquisition type.');
 const year=Number(v.year), ref=references.find(r=>r.id===v.reference&&r.model===v.model&&year>=r.from&&year<=r.to);
 if(!Number.isInteger(year)||!ref)throw Error('Choose a vehicle year and reference version.');
 if(v.confirm!==true)throw Error('Confirm that the inputs are your own scenario assumptions.');
 if(!iso(v.registration_date)||!iso(v.ownership_start)||v.registration_date>v.ownership_start)throw Error('Enter valid dates; ownership cannot begin before first registration.');
 if(Number(v.registration_date.slice(0,4))<year)throw Error('First registration cannot precede the selected production year.');
 const n={};for(const [k,label,min,max] of fields){const x=v[k];if(typeof x!=='number'||!Number.isFinite(x)||x<min||x>max)throw Error('Enter a valid '+label+'.');n[k]=x;}
 if(!Number.isInteger(n.years)||!Number.isInteger(n.annual_km)||n.own_weight_kg>n.maximum_mass_kg)throw Error('Check distance, duration and registered masses.');
 const {resale,fees,...inputs}=n;
 return {...inputs,country:v.country,registration_date:v.registration_date,ownership_start:v.ownership_start,identity:{make:'Tesla',model:ref.model,variant_name:ref.version},finance:{type:'cash',acquisition_basis:'gross',resale_cents:Math.round(resale*100),fees_cents:Math.round(fees*100)}};
}
export function validateResult(r,p){
 const t=r?.tco,f=r?.finance;
 if(r?.estimate!==true||t?.data_confidence!=='USER_ASSUMPTION'||t.variant_id!==null||t.first_registration_date!==p.registration_date||t.ownership_start!==p.ownership_start||t.model!==p.identity.model||t.variant_name!==p.identity.variant_name||t.inputs?.annual_km!==p.annual_km||t.inputs?.years!==p.years||f?.horizon_months!==p.years*12||!Number.isSafeInteger(f?.totals?.economic_cost_cents)||!Number.isFinite(t.total_5y_eur))throw Error('Engine returned an incompatible scenario receipt. No result displayed.');
 return r;
}
function browser(refs,fields,groupMap){
 const $=id=>document.getElementById(id), form=$('scenario'), fmt=new Intl.NumberFormat('en-AT',{style:'currency',currency:'EUR'}), euro=v=>typeof v==='number'&&Number.isFinite(v)?fmt.format(v):'Not available';
 let revision=0, controller, ledger=null, ledgerError=null, ledgerSelected=null;
 function options(el,items){el.replaceChildren();for(const [value,label] of items)el.add(new Option(label,value));el.disabled=false;}
 function yearOptions(){const model=$('model').value,prior=$('year').value;options($('year'),[['','Select year'],...Array.from({length:2026-(model==='Model 3'?2017:2020)+1},(_,i)=>[String(2026-i),String(2026-i)])]);if([...$('year').options].some(o=>o.value===prior))$('year').value=prior;versionOptions();}
 function versionOptions(){const y=Number($('year').value),rs=refs.filter(r=>r.model===$('model').value&&y>=r.from&&y<=r.to);const gens=new Set(rs.map(r=>r.generation));options($('reference'),[['','Select reference version'],...rs.map(r=>[r.id,r.version+(gens.size>1?' · '+r.generation:'')])]);$('reference').disabled=!rs.length;showIdentity();}
 function showIdentity(){const r=refs.find(r=>r.id===$('reference').value);$('vehicle-title').textContent=r?'Tesla '+r.model+' · '+$('year').value+' · '+r.version:'Choose your Tesla';$('generation').textContent=r?r.generation+' · '+(r.model==='Model 3'?'Sedan':'SUV'):'Generation and body type appear automatically.';renderLedger();}
 const specLabels=[['electric_continuous_power_kw','Recorded continuous power (kW)'],['electric_peak_power_kw','Peak power (kW)'],['battery_usable_kwh','Usable battery (kWh)'],['battery_gross_kwh','Gross battery (kWh)'],['battery_unspecified_kwh','Battery capacity — basis unknown (kWh)'],['wltp_consumption_kwh_100km','WLTP consumption (kWh/100 km)'],['measured_consumption_kwh_100km','Measured consumption (kWh/100 km)'],['wltp_range_km','WLTP range (km)'],['measured_range_km','Measured range (km)'],['at_own_weight_kg','Recorded Austrian own weight (kg)'],['curb_weight_kg','Recorded curb weight (kg)'],['gross_vehicle_weight_kg','Recorded maximum mass (kg)']];
 function renderLedger(){
  ledgerSelected=null;$('ledger-copy').disabled=true;$('ledger-detail').hidden=true;$('ledger-select').replaceChildren();$('ledger-select').disabled=true;
  if(!ledger){$('ledger-summary').textContent=ledgerError||'Loading the existing SQLite inventory…';$('ledger-note').textContent='';return;}
  $('ledger-summary').textContent=ledger.teslaCount+' Tesla records in '+ledger.groups.length+' reconciled groups · '+ledger.total.toLocaleString('en-AT')+' total inventory records · '+(ledger.run?.run_id||'snapshot')+' · '+ledger.unresolved.length+' unresolved Tesla observation(s).';
  const g=ledger.groups.find(g=>g.id===groupMap[$('reference').value]);
  if(!g){$('ledger-note').textContent=$('reference').value?'No reconciled ledger record for this reference family. Manual estimate remains available.':'Choose a reference version to inspect its actual ledger records.';return;}
  const year=Number($('year').value);
  const rs=ledger.records.filter(r=>g.members.includes(r.config_id)).sort((a,b)=>Number(b.model_year===year)-Number(a.model_year===year)||(b.model_year||0)-(a.model_year||0)||a.config_id.localeCompare(b.config_id));
  options($('ledger-select'),[['','Choose a recorded configuration'],...rs.map(r=>[r.config_id,(r.model_year||'Year unknown')+' · '+r.variant+' · '+(r.model_year===year?'recorded year matches':'reference only')])]);
  const exact=rs.filter(r=>r.model_year===year);$('ledger-note').textContent=exact.length?exact.length+' record(s) with this recorded model year. This does not establish exact production or registration identity.':'No exact recorded model year in this family. Other-year observations are shown for research only; no values are copied.';
  if(exact.length===1){$('ledger-select').value=exact[0].config_id;showLedgerRecord();}
 }
 function showLedgerRecord(){
  ledgerSelected=ledger?.records.find(r=>r.config_id===$('ledger-select').value)||null;
  const r=ledgerSelected;$('ledger-detail').hidden=!r;$('ledger-copy').disabled=true;if(!r)return;
  $('ledger-record-id').textContent=r.config_id;
  $('ledger-record-status').textContent=(r.model_year===Number($('year').value)?'Recorded year matches selection.':'Different or unknown recorded year — reference only.')+' '+r.identity_status+' · '+r.source_count+' sources · '+r.conflict_count+' conflicts · '+r.quarantine_count+' safeguards. Not a verified technical or financial identity.';
  const disputed=new Set(r.conflicts.map(c=>c.field_name));
  $('ledger-specs').replaceChildren(...specLabels.map(([k,label])=>item(label,r[k]==null?'Not recorded':String(r[k])+(disputed.has(k)?' — conflicting observations':''))));
  $('ledger-prices').replaceChildren(...r.prices.filter(p=>p.market===$('country').value).map(p=>item((p.price_basis||'basis unknown')+' · '+(p.price_date||'date unknown'),String(p.price_value)+' '+p.currency)));
  if(!$('ledger-prices').children.length)$('ledger-prices').append(item('Market price observations','Not recorded'));
  $('ledger-conflicts').replaceChildren(...r.conflicts.map(c=>item(c.field_name,String(c.kept_value??'unknown')+' vs '+String(c.conflicting_value??'unknown'))));
  $('ledger-copy').disabled=!(r.model_year===Number($('year').value)&&r.identity_status==='RESOLVED_CONFIGURATION'&&r.quarantine_count===0);
 }
 $('ledger-select').addEventListener('change',()=>{resetVehicle();showLedgerRecord();});
 $('ledger-copy').addEventListener('click',()=>{
  const r=ledgerSelected;if(!r||$('ledger-copy').disabled)return;
  const disputed=new Set(r.conflicts.map(c=>c.field_name));const links=[['continuous_power_kw','electric_continuous_power_kw'],['maximum_mass_kg','gross_vehicle_weight_kg'],['consumption_kwh_100km','wltp_consumption_kwh_100km']];
  if($('country').value==='AT')links.push(['own_weight_kg','at_own_weight_kg']);
  for(const [input,key] of links)if(!disputed.has(key)&&Number.isFinite(r[key])&&r[key]>0)$(input).value=r[key];
  $('confirm').checked=false;invalidate();$('status').textContent='Recorded non-conflicting fields copied as editable assumptions only. Check statutory values against registration documents; enter purchase price, dates, fees and resale manually.';
 });
 fetch('/ledger',{cache:'no-store'}).then(async r=>{if(!r.ok)throw Error('The reviewed local SQLite snapshot could not be opened. Start from PR #349 checkout.');ledger=await r.json();renderLedger();}).catch(e=>{ledgerError=e.message;renderLedger();});
 function invalidate(){revision++;controller?.abort();$('results').hidden=true;$('print').disabled=true;$('status').textContent='Ready when all scenario inputs are complete.';$('calculate').disabled=false;}
 function resetVehicle(){for(const k of ['gross_price_eur','own_weight_kg','maximum_mass_kg','continuous_power_kw','consumption_kwh_100km','registration_date','ownership_start','resale'])$(k).value='';$('confirm').checked=false;invalidate();}
 $('model').addEventListener('change',()=>{resetVehicle();yearOptions();});$('year').addEventListener('change',()=>{resetVehicle();versionOptions();});$('reference').addEventListener('change',()=>{resetVehicle();showIdentity();});$('country').addEventListener('change',()=>{resetVehicle();renderLedger();});$('condition').addEventListener('change',resetVehicle);
 form.addEventListener('input',invalidate);
 $('example').addEventListener('click',()=>{$('country').value='AT';$('condition').value='new';$('model').value='Model Y';yearOptions();$('year').value='2026';versionOptions();$('reference').value=refs.find(r=>r.model==='Model Y'&&r.generation==='Juniper'&&r.version==='RWD (standard)').id;showIdentity();const sample={gross_price_eur:41970,own_weight_kg:1906,maximum_mass_kg:2416,continuous_power_kw:110,consumption_kwh_100km:14,registration_date:'2027-01-01',ownership_start:'2027-01-01',annual_km:15000,years:5,electricity_tariff:.30,resale:18000,fees:0};for(const [k,v] of Object.entries(sample))$(k).value=v;$('confirm').checked=false;invalidate();$('status').textContent='Illustrative Model Y scenario loaded. Not verified vehicle specifications. Review and confirm before calculating.';});
 const item=(label,value)=>{const div=document.createElement('div'),a=document.createElement('span'),b=document.createElement('strong');a.textContent=label;b.textContent=value;div.append(a,b);return div;};
 form.addEventListener('submit',async e=>{e.preventDefault();invalidate();const rev=revision;controller=new AbortController();const payload={};for(const k of ['country','condition','model','year','reference','registration_date','ownership_start'])payload[k]=$(k).value;for(const [k] of fields)payload[k]=$(k).value===''?null:Number($(k).value);payload.confirm=$('confirm').checked;payload.ledger_record_id=ledgerSelected?.config_id??null;$('calculate').disabled=true;$('status').textContent='Calculating with the CarAutopsy engine...';try{const res=await fetch('/calculate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:controller.signal});const r=await res.json();if(!res.ok)throw Error(r.error||'Calculation failed.');if(rev!==revision)return;const t=r.tco,f=r.finance,total=f.totals.economic_cost_cents/100,years=payload.years;$('total').textContent=euro(total);$('monthly').textContent=euro(f.display?.monthlyEur);$('per-km').textContent=euro(f.display?.eurPerKm);$('period').textContent=years+' years · '+(f.display?.horizonKm?.toLocaleString('en-AT')??'Not available')+' km';$('costs').replaceChildren(...[['Operating costs',t.total_5y_eur],['Electricity',t.energy_5y_eur],['Motor tax',t.motor_tax_horizon_eur],['NoVA / acquisition tax',t.nova_eur],['Insurance',t.insurance_5y_eur],['Maintenance',t.maintenance_5y_eur],['Tyres',t.tyres_5y_eur],['Inspection',t.inspection_5y_eur],['Depreciation',typeof f.components?.depreciation==='number'?f.components.depreciation/100:null],['Additional fees',typeof f.components?.fees==='number'?f.components.fees/100:null]].map(([k,v])=>item(k,euro(v))));$('receipt').textContent='Engine '+String(r.engine_version||'unknown')+' · '+String(r.country_pack||'unknown')+' · pack status '+String(r.country_pack_status||'unknown')+' · USER_ASSUMPTION. Country-pack defaults used for costs not explicitly entered. '+(t.contains_unsourced?'Some operating defaults are unsourced.':'');$('input-receipt').replaceChildren(...[['Registration country',payload.country],['Acquisition',payload.condition],['Selected vehicle year',payload.year],['Ledger reference (not exact identity)',r.ledger_context?.config_id||'None'],['First registration',payload.registration_date],['Ownership start',payload.ownership_start],...fields.map(([k,label])=>[label,String(payload[k])])].map(([k,v])=>item(k,v)));$('results').hidden=false;$('print').disabled=false;$('status').textContent='Estimate completed. Not a verified catalogue calculation.';$('results').scrollIntoView({behavior:'smooth',block:'start'});}catch(err){if(rev===revision&&err.name!=='AbortError')$('status').textContent=err.message;}finally{if(rev===revision)$('calculate').disabled=false;}});
 $('print').addEventListener('click',()=>window.print());yearOptions();
}
export function page(){
 const inputs=fields.map(([id,label,min,max,step])=>`<label>${label}<input required id="${id}" type="number" min="${min}" max="${max}" step="${step}" ${id==='annual_km'?'value="15000"':id==='years'?'value="5"':id==='electricity_tariff'?'value="0.30"':id==='fees'?'value="0"':''}></label>`).join('');
 return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>CarAutopsy | Tesla ownership analysis</title><style>
 :root{font:15px/1.5 system-ui,sans-serif;color:#142332;background:#eef2f5;--teal:#007d78}*{box-sizing:border-box}body{margin:0}header{background:#112032;color:#fff;padding:19px max(5vw,20px);display:flex;justify-content:space-between;align-items:center;border-bottom:3px solid #1fb79e}header strong{font-size:23px;letter-spacing:-.7px}header span{font-size:13px;color:#c7e4e6}main{max-width:1180px;margin:32px auto;padding:0 20px}h1{font-size:clamp(28px,4vw,40px);margin:0 0 6px;letter-spacing:-1.3px}h2{font-size:20px;margin:0 0 12px}p{margin:0 0 14px;color:#506173}.panel{background:white;border:1px solid #d5dfe6;border-radius:12px;padding:24px;margin:18px 0;box-shadow:0 4px 16px #16324c09}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px}label{display:flex;flex-direction:column;gap:6px;font-size:13px;font-weight:650}select,input{font:inherit;color:#142332;border:1px solid #b6c4cd;border-radius:7px;background:white;padding:11px;width:100%;min-height:44px}select:focus,input:focus{outline:2px solid #00a49b;outline-offset:1px}button{background:var(--teal);color:white;border:0;border-radius:8px;padding:12px 18px;font:inherit;font-weight:650;cursor:pointer}button:disabled{opacity:.5;cursor:default}button.secondary{background:#e4efef;color:#075d59}button:hover:not(:disabled){filter:brightness(.94)}.bar{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}.notice{font-size:13px;background:#fff8e6;border-left:3px solid #c99129;padding:12px;color:#5e461d;margin:14px 0}.identity{margin-top:16px;border-top:1px solid #e1e9ed;padding-top:12px}.identity strong{font-size:21px}.muted{color:#607081;font-size:13px}.check{flex-direction:row;align-items:center;font-size:14px;margin:15px 0}.check input{width:18px;min-height:auto;accent-color:var(--teal)}.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}.kpi{background:#112c3d;color:#fff;padding:20px;border-radius:9px}.kpi span{display:block;color:#b9d5d7;font-size:13px}.kpi strong{display:block;font-size:clamp(23px,3vw,34px);letter-spacing:-.8px;margin-top:8px}.rows{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:0 25px;margin:15px 0}.rows div{display:flex;justify-content:space-between;gap:15px;padding:9px 0;border-bottom:1px solid #e2e8ec}.rows span{color:#506173}.rows strong{text-align:right}a{color:#007b75}footer{margin:20px 0 35px;color:#657481;font-size:12px}[hidden]{display:none!important}@media print{header{background:white;color:black;border-bottom:1px solid #bbb}header span,form,footer,button,.no-print{display:none!important}main{margin:0;padding:0}.panel{box-shadow:none}.kpi{background:white;color:black;border:1px solid #aaa}.kpi span{color:#333}body{background:white}h1{font-size:28px}.rows{grid-template-columns:1fr 1fr}.panel{break-inside:avoid}}
 </style></head><body><header><strong>CarAutopsy</strong><span>TESLA · OWNERSHIP ANALYSIS</span></header><main><h1>What will your Tesla really cost?</h1><p>Choose your vehicle, enter your scenario and calculate the complete cash ownership cost using the CarAutopsy engine.</p><form id="scenario"><section class="panel"><div class="bar"><h2>1. Vehicle</h2><button class="secondary" id="example" type="button">Load Model Y example</button></div><div class="grid"><label>Registration country<select id="country"><option value="AT">Austria (AT)</option><option value="DE">Germany (DE)</option></select></label><label>Acquisition condition<select id="condition"><option value="new">New vehicle</option><option value="used">Used vehicle</option></select></label><label>Model<select id="model"><option>Model 3</option><option>Model Y</option></select></label><label>Production year<select id="year" required></select></label><label>Commercial reference version<select id="reference" required></select></label></div><div class="identity"><strong id="vehicle-title">Choose your Tesla</strong><div class="muted" id="generation"></div></div><div class="notice">Reference names from the Tesla AT/DE research (9 Dec 2026). Years are selectable customer inputs; a version is not confirmed for every year or market. No current stock, price or exact technical identity is asserted. <a href="https://www.tesla.com/de_at/support/maximum-30-minute-power-values">Tesla reference table</a>.</div><section class="identity"><h2>Connected vehicle ledger</h2><p id="ledger-summary" class="muted">Loading the existing SQLite inventory…</p><p id="ledger-note" class="muted"></p><label>Recorded configuration<select id="ledger-select" disabled></select></label><div id="ledger-detail" hidden><p id="ledger-record-id" class="muted"></p><p id="ledger-record-status" class="notice"></p><div class="rows" id="ledger-specs"></div><h2>Recorded prices for selected country</h2><p class="muted">Historical observations, not a confirmed current all-in price. Mandatory fees and purchase terms must be entered separately.</p><div class="rows" id="ledger-prices"></div><h2>Recorded conflicts</h2><div class="rows" id="ledger-conflicts"></div><button type="button" class="secondary" id="ledger-copy" disabled>Use non-conflicting recorded inputs as assumptions</button></div></section></section><section class="panel"><h2>2. Financial & registration inputs</h2><p>Enter the actual purchase terms and values from your registration documents. No tax-critical specification is silently copied from another vehicle. Cash purchase, gross basis; financing and leasing are not supported in this preview.</p><div class="grid">${inputs}<label>First registration date<input id="registration_date" type="date" required></label><label>Ownership start date<input id="ownership_start" type="date" required></label></div><label class="check"><input id="confirm" type="checkbox" required>I confirm these are my scenario inputs, not verified catalogue data.</label><div class="bar"><button id="calculate" type="submit">Calculate ownership cost</button><span id="status" role="status" aria-live="polite" class="muted">Choose a vehicle and enter your assumptions.</span></div></section></form><section id="results" class="panel" hidden><div class="bar"><h2>3. Ownership cost estimate</h2><button id="print" class="secondary" disabled>Print estimate</button></div><p id="period"></p><div class="kpis"><div class="kpi"><span>Total economic cost</span><strong id="total"></strong></div><div class="kpi"><span>Per month</span><strong id="monthly"></strong></div><div class="kpi"><span>Per kilometre</span><strong id="per-km"></strong></div></div><div class="notice" id="receipt"></div><h2>Cost breakdown</h2><div class="rows" id="costs"></div><h2>Scenario inputs</h2><div class="rows" id="input-receipt"></div></section><footer>Local development preview · Scenario estimates only · No catalogue updates · No manufacturer offer or tax verification.</footer></main><script>(${browser.toString()})(${JSON.stringify(references)},${JSON.stringify(fields)},${JSON.stringify(groupByReference)});</script></body></html>`;
}
export function createServer(engine='http://127.0.0.1:8000'){
 const target=new URL(engine);if(target.protocol!=='http:'||!['127.0.0.1','localhost','[::1]'].includes(target.hostname))throw Error('Engine must be a loopback HTTP service.');
 return http.createServer(async(req,res)=>{res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'");const reply=(status,data)=>{res.writeHead(status,{'Content-Type':'application/json; charset=utf-8'});res.end(JSON.stringify(data));};
 if(req.method==='GET'&&req.url==='/'){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});return res.end(page());}if(req.method==='GET'&&req.url==='/ledger'){try{return reply(200,readLedger());}catch(e){console.error('Tesla ledger:',e.message);return reply(503,{error:'Reviewed inventory unavailable.'});}}if(req.method==='GET'&&req.url==='/favicon.ico'){res.writeHead(204);return res.end();}if(req.method!=='POST'||req.url!=='/calculate')return reply(404,{error:'Not found'});
 if(req.headers.origin&&req.headers.origin!==`http://${req.headers.host}`)return reply(403,{error:'Cross-origin request rejected.'});if(!String(req.headers['content-type']).startsWith('application/json'))return reply(415,{error:'JSON required.'});
 let payload,ledgerContext=null;try{let body='';for await(const chunk of req){body+=chunk;if(body.length>20000)return reply(413,{error:'Request too large.'});}const input=JSON.parse(body);payload=buildRequest(input);if(input.ledger_record_id){const ledger=readLedger(),group=ledger.groups.find(g=>g.id===groupByReference[input.reference]);const row=ledger.records.find(r=>r.config_id===input.ledger_record_id&&group?.members.includes(r.config_id));if(!row)throw Error('Invalid ledger reference.');ledgerContext={config_id:row.config_id,recorded_year:row.model_year,selected_year:Number(input.year),snapshot:ledger.snapshot,authority:'REFERENCE_ONLY'};}}catch(e){return reply(400,{error:e.message});}
 try{const r=await fetch(new URL('/estimate-bev',target),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(15000)});const result=await r.json();if(!r.ok){const detail=String(result?.error||'engine rejected the scenario').slice(0,300);return reply(422,{error:'Engine rejected the scenario: '+detail});}return reply(200,{...validateResult(result,payload),ledger_context:ledgerContext});}catch(e){return reply(502,{error:'Engine unavailable or incompatible response. Verify localhost:8000. No result has been calculated.'});}
 });
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){const port=Number(process.env.TESLA_PREVIEW_PORT||3001);createServer(process.env.CARAUTOPSY_ENGINE_URL||undefined).listen(port,'127.0.0.1',()=>console.log('Tesla ownership preview: http://127.0.0.1:'+port));}
