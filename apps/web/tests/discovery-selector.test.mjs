import test from "node:test";
import assert from "node:assert/strict";
import { buildDiscoverySelectorIndex, getEngineOptions, groupCommercialVersions, suppressMissingBodyShadows, getDiscoveryYearOptions, getHistoricalDiscoveryOptions, commercialVersionLabel } from "../vehicle-selector.mjs";

const ledger = ["Long Range AWD","Long Range RWD","Performance","Standard Range RWD"].map((name,i)=>({
  id:"ledger-model3-"+i,make:"Tesla",model:"Model 3",name:"Tesla Model 3 "+name,modelYear:2024,yearGroups:{2024:"possible"},generation:"Highland",bodyStyle:"sedan",powertrain:"bev",tcoReady:true,price:59990,fields:[]
}));
const engine = [{variant_id:"engine-rwd",make:"Tesla",model:"Model 3",variant_name:"RWD",generation:"Highland",body_style:"sedan",model_year_from:2026,year_groups:{2026:"possible"},powertrain:"bev",accepted:false,offers:[]}];

test("all ledger Model 3 variants remain discoverable in addition to the engine catalogue",()=>{
  const rows=buildDiscoverySelectorIndex(ledger,engine);
  assert.equal(rows.length,5);
  const options=getEngineOptions(rows,"Tesla","Model 3","2024","Sedan (Highland)","new");
  for(const record of ledger) assert.ok(options.some(r=>r.id===record.id),record.id);
  assert.ok(getEngineOptions(rows,"Tesla","Model 3","2026","Sedan (Highland)","new").every(r=>!r.id.startsWith("ledger-")));
  for(const row of rows.filter(r=>!r.canonical)){
    assert.equal(row.tcoReady,false);
    assert.deepEqual(row.markets,[]);
    assert.equal(row.priceLabel,null);
    assert.ok(!/ledger record|MY 2024/.test(row.engineLabel));
  }
  assert.equal(rows.find(r=>r.id==="engine-rwd").tcoReady,false);
});
test("engine outage preserves discovery without permitting calculation",()=>{
  const rows=buildDiscoverySelectorIndex(ledger,[]);
  assert.equal(rows.length,4);
  assert.ok(rows.every(r=>!r.canonical&&!r.tcoReady&&!r.markets.length));
});
test("same display name cannot authorize a different ledger identity",()=>{
  const rows=buildDiscoverySelectorIndex(ledger,[{...engine[0],variant_id:"accepted-rwd",variant_name:"Standard Range RWD",accepted:true,offers:[{country:"AT",currency:"EUR",list_price_minor:3999000}]}]);
  assert.equal(rows.find(r=>r.id==="ledger-model3-3").tcoReady,false);
  assert.deepEqual(rows.find(r=>r.id==="accepted-rwd").markets,["AT"]);
});

test("commercial groups retain exact candidates without guessing identity",()=>{
 const groups=groupCommercialVersions([{id:"a",engineLabel:"Long Range"},{id:"b",engineLabel:"Long Range"}]);
 assert.equal(groups.length,1); assert.equal(groups[0].records.length,2);
});

test("missing body shadow does not create an extra Model Y body type",()=>{
  const base={make:"Tesla",model:"Model Y",generation:"Juniper",powertrain:"bev",engineLabel:"Standard Range RWD"};
  const complete={...base,id:"documented",bodyStyleKey:"suv",canonical:false,tcoReady:false};
  const shadow={...base,id:"shadow",bodyStyleKey:null,canonical:false,tcoReady:false};
  const rows=[complete,shadow];
  assert.deepEqual(suppressMissingBodyShadows(rows),[complete]);
  assert.equal(rows.length,2);
});
test("distinct versions and canonical records are not removed as missing-body shadows",()=>{
  const base={make:"Tesla",model:"Model Y",generation:"Juniper",powertrain:"bev",engineLabel:"Standard Range RWD"};
  const documented={...base,id:"suv",bodyStyleKey:"suv"};
  const unique={...base,id:"unique",engineLabel:"Long Range AWD",bodyStyleKey:null};
  const accepted={...base,id:"accepted",bodyStyleKey:null,canonical:true,tcoReady:true};
  const historical={...base,id:"historical",generation:"Pre-Juniper",bodyStyleKey:null};
  const rows=[documented,unique,accepted,historical];
  assert.deepEqual(suppressMissingBodyShadows(rows),rows);
});

test("used generation gap years are discoverable without fabricating exact configurations",()=>{
 const rows=[2021,2024].map(y=>({id:"y"+y,make:"Tesla",model:"Model Y",generation:"Pre-Juniper",bodyStyleKey:"suv",engineLabel:"Long Range AWD",productionFrom:y,productionTo:null,yearGroups:{[y]:"possible"},yearEvidenceOnly:true,offerYears:[],saleStatus:"DISCONTINUED",engineId:"engine"+y,tcoReady:true,canonical:true,markets:["AT"]}));
 assert.deepEqual(getDiscoveryYearOptions(rows,"Tesla","Model Y","used"),{years:[2024,2021],hasUnspecified:false,possibleYears:[2024,2021],modelYears:[]});
 for (const year of ["2022","2023"]) {
   assert.deepEqual(getEngineOptions(rows,"Tesla","Model Y",year,"__ALL__","used"),[]);
   const discovery=getHistoricalDiscoveryOptions(rows,"Tesla","Model Y",year,"used");
   assert.ok(discovery.length>0);
   assert.deepEqual([...new Set(discovery.map(r=>r.generation))],["Pre-Juniper"]);
   assert.deepEqual([...new Set(discovery.map(r=>r.bodyStyleKey))],["suv"]);
   assert.ok(discovery.every(r=>r.discoveryOnly&&!r.tcoReady&&!r.canonical&&!r.engineId&&!r.ledgerId&&!r.markets.length));
 }
 assert.deepEqual(getHistoricalDiscoveryOptions(rows,"Tesla","Model Y","2020","used"),[]);
});

test("drivetrain aliases group without merging distinct trims or technical records",()=>{
 const labels=["Hinterradantrieb","RWD","Rear-wheel drive","Long Range Hinterradantrieb","Long Range RWD","Standard Range RWD","Allradantrieb","AWD","Frontantrieb","FWD"];
 const groups=groupCommercialVersions(labels.map((engineLabel,i)=>({id:String(i),engineLabel})));
 assert.deepEqual(groups.map(g=>g.label).sort(),["AWD","FWD","Long Range RWD","RWD","Standard Range RWD"].sort());
 assert.equal(groups.find(g=>g.label==="RWD").records.length,3);
 assert.equal(commercialVersionLabel("Long Range Heckantrieb"),"Long Range RWD");
 assert.equal(groups.reduce((sum,g)=>sum+g.records.length,0),labels.length);
});
