import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { compare, summarize, family } from '../scripts/europe_iii_coverage.mjs';
const read = file => JSON.parse(readFileSync(new URL('../data/inventory/research_europe_iii/'+file+'.json',import.meta.url)));
const car = {config_id:'a',make:'Škoda',model:'Enyaq',powertrain:'BEV',model_year:2026,drivetrain:'AWD'};
const row = {id:'1',make:'Skoda',model:'Enyaq AWD (MY25-27)',status:'current'};
test('absence, family, powertrain and conflicting qualifiers stay separate',()=>{
  const result = overrides=>compare([{...car,...overrides}],[row])[0].result;
  assert.equal(result({make:'Kia'}),'absent_make');
  assert.equal(result({model:'Elroq'}),'review_family');
  for(const powertrain of [null,'PHEV','ICE']) assert.equal(result({powertrain}),'review_powertrain');
  assert.equal(result({model_year:2024}),'qualifier_conflict');
  assert.equal(result({drivetrain:'RWD'}),'qualifier_conflict');
  assert.equal(result({}),'review_variant');
  assert.equal(result({model_year:null,drivetrain:null}),'review_variant');
});
test('aliases and distinct families',()=>{
  assert.equal(family('Renault','R4 E-Tech'),family('Renault','Renault 4 E-Tech'));
  for(const [m,x,y] of [['Tesla','Model X','Model Y'],['BYD','Seal U','Seal'],['Hyundai','IONIQ 5','IONIQ 6'],['Volkswagen','ID. Polo','ID.3'],['MG','MG4 Urban','MG4']])
    assert.notEqual(family(m,x),family(m,y));
});
test('different IDs survive repeated titles, invalid input fails',()=>{
  assert.throws(()=>compare([car],[row,row]));
  assert.throws(()=>compare([car],[{...row,status:'unknown'}]));
  const a=summarize(compare([car],[row,{...row,id:'2'},{...row,id:'3',status:'past'}]));
  assert.equal(a.current_groups[0].listing_count,2);
  assert.equal(a.totals.past.review_variant,1);
});
test('all snapshot partitions balance',()=>{
  const {totals,current_groups:g}=read('coverage');
  const sum=o=>Object.values(o).reduce((a,b)=>a+b,0);
  assert.deepEqual(['current','future','past'].map(k=>sum(totals[k])),[677,5,890]);
  assert.equal(new Set(g.map(r=>r.make)).size,66);
  assert.equal(new Set(g.filter(r=>r.reviews.absent_make).map(r=>r.make)).size,17);
  for(const r of g) assert.equal(sum(r.reviews),r.listing_count);
  for(const [k,n] of Object.entries(totals.current))
    assert.equal(g.reduce((a,r)=>a+(r.reviews[k]||0),0),n);
});
test('observations remain research only with market separation',()=>{
  const a=read('observations');
  assert.equal(a.status,'RESEARCH_ONLY_HOLD');
  assert.equal(a.publish,false);
  assert.equal(a.verified_tco,false);
  assert.equal(new Set(a.DE.map(x=>x.adac_id)).size,a.DE.length);
  for(const x of [...a.DE,...a.AT]){
    assert.equal(x.at_own_weight_kg,null);
    assert.equal(x.price_effective_date,null);
    assert.ok(!x.config_id && !x.tco_status);
    assert.ok(new URL(x.source).protocol==='https:');
  }
  for(const x of a.DE){
    assert.equal(x.market,'DE');
    assert.equal(x.fuel,'Strom');
    assert.ok(x.source.endsWith('/'+x.adac_id+'/') && new URL(x.source).hostname==='www.adac.de');
    assert.ok(x.de_eur_price>0 && !x.at_eur_price && x.consumption_kwh_100km>0);
    assert.ok(x.peak_kw>=x.electric_continuous_power_kw && x.electric_continuous_power_kw>0);
    assert.ok(x.gross_vehicle_weight_kg>x.eu_unladen_kg && x.eu_unladen_kg>0);
    assert.ok(x.net_kwh>0 || x.gross_kwh>0);
    assert.ok(x.hsn_tsn.length && x.hsn_tsn.every(k=>/^\d{4}\/[A-Z0-9]{3}$/.test(k)));
  }
  for(const x of a.AT) assert.ok(x.market==='AT' && !x.de_eur_price && x.at_eur_price>0 && x.basis);
  assert.deepEqual(a.AT.filter(x=>x.model.startsWith('Subaru')).map(x=>x.at_eur_price),[38400,44400,49400,49900,52900]);
});
