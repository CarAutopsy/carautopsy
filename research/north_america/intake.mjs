import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const countries = ['US','CA'];
const codes = {
  US: 'AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC',
  CA: 'AB BC MB NB NL NS NT NU ON PE QC SK YT'
};
export const regions = countries.flatMap(m => codes[m].split(' ').map(c => m+'-'+c));
function check(ok,msg) { if(!ok) throw Error(msg); }
function present(x) { return typeof x==='string' && x.trim()===x && x.length>0; }
function validMonth(x) { return typeof x==='string' && /^20\d\d-(0[1-9]|1[012])$/.test(x); }
function validDay(x) {
  return typeof x==='string' && /^20\d\d-\d\d-\d\d$/.test(x) &&
    Number.isFinite(Date.parse(x)) && new Date(x).toISOString().slice(0,10)===x;
}
export function build(rows, year=2025) {
  check(Number.isInteger(year)&&year>=2020,'ranking year');
  const ranks={US:[],CA:[]}, offers=[],seen=new Set(),claims=new Set();
  for(const [i,r] of rows.entries()){
    const fail=msg=>'record '+(i+1)+' '+msg;
    check(r && countries.includes(r.market) && r.powertrain==='BEV',fail('market or powertrain'));
    check(present(r.family)&&/^[a-z0-9]+(?:-[a-z0-9]+)+$/.test(r.family),fail('family slug'));
    check(present(r.url)&&URL.canParse(r.url)&&new URL(r.url).protocol==='https:'&&
      present(r.locator)&&validDay(r.retrieved)&&/^[a-f0-9]{64}$/.test(r.sha256),fail('source'));
    check(r.test_only===undefined && !('ca_id' in r),fail('fixture or canonical ID'));
    if(r.kind==='rank'){
      check(r.year===year && Number.isSafeInteger(r.units)&&r.units>0 &&
        ['sales','registrations'].includes(r.metric),fail('annual units'));
      check(!seen.has(r.market+r.family),fail('duplicate national family'));
      seen.add(r.market+r.family);
      ranks[r.market].push(r);
    }else{
      check(r.kind==='offer' && regions.includes(r.region)&&r.region.startsWith(r.market+'-'),fail('region'));
      check(present(r.trim)&&Number.isInteger(r.model_year)&&r.model_year>=2025,fail('trim or model year'));
      check(['OFFICIAL_NEW','UNCONFIRMED','DISCONTINUED','IMPORT_ONLY'].includes(r.status),fail('status'));
      check(r.currency===(r.market==='US'?'USD':'CAD'),fail('currency'));
      check(validMonth(r.effective)||validDay(r.effective),fail('effective date'));
      check(r.msrp===null || (r.status==='OFFICIAL_NEW' && typeof r.msrp==='string' &&
        /^[1-9]\d*\.\d{2}$/.test(r.msrp) && r.basis==='BASE_BEFORE_TAX_AND_INCENTIVES'),fail('MSRP'));
      const id=JSON.stringify([r.region,r.family,r.model_year,r.trim,r.effective]);
      check(!claims.has(id),fail('duplicate or conflicting offer'));
      claims.add(id);offers.push(r);
    }
  }
  for(const list of Object.values(ranks)){
    check(new Set(list.map(r=>r.metric)).size<=1,'mixed ranking metrics');
    list.sort((a,b)=>b.units-a.units || (a.family<b.family?-1:1));
  }
  const selection=new Set();
  // Never let one market fill all slots before the other list arrives.
  if(ranks.US.length && ranks.CA.length){
    for(let i=0;i<Math.max(ranks.US.length,ranks.CA.length);i++){
      for(const m of countries) if(ranks[m][i]&&selection.size<100) selection.add(ranks[m][i].family);
    }
  }
  for(const o of offers)check(selection.has(o.family),'outside shared cohort: '+o.family);
  const families=[...selection];
  const coverage=regions.map(region=>{
    const local=offers.filter(o=>o.region===region);
    const missing=families.filter(f=>!local.some(o=>o.family===f));
    return {region,region_evidence_rows:local.length,missing_families:missing};
  });
  return {year,stage:'RESEARCH_ONLY',national_rows:{US:ranks.US.length,CA:ranks.CA.length},
    roster:families.map(family=>({family,...Object.fromEntries(countries.map(m=>[m,ranks[m].findIndex(x=>x.family===family)+1||null]))})),
    coverage,offers:offers.sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b),'en'))};
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  const rows=process.argv[2]?readFileSync(process.argv[2],'utf8').split(/\r?\n/).filter(s=>s.trim()).map(s=>JSON.parse(s)):[];
  console.log(JSON.stringify(build(rows,Number(process.argv[3]||2025)),null,2));
}
