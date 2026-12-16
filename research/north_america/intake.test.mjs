import test from 'node:test';
import assert from 'node:assert/strict';
import {build,regions} from './intake.mjs';
const us={kind:'rank',market:'US',family:'example-alpha',year:2025,units:20,metric:'sales',powertrain:'BEV',retrieved:'2026-10-10',url:'https://example.org/rank',sha256:'a'.repeat(64),locator:'p4'};
const ca={...us,market:'CA',metric:'registrations'};
const offer={...us,kind:'offer',region:'CA-ON',market:'CA',trim:'Base RWD',model_year:2026,status:'OFFICIAL_NEW',msrp:'50000.00',basis:'BASE_BEFORE_TAX_AND_INCENTIVES',currency:'CAD',effective:'2026-11'};
test('64 distinct jurisdictions, empty by default',()=>{
 assert.equal(new Set(regions).size,64);
 assert.equal(regions.filter(x=>x.startsWith('CA-')).length,13);
 assert.equal(build([]).coverage.length,64);
 assert.deepEqual(build([us]).roster,[]);
});
test('dedupe and no jurisdiction leakage',()=>{
 const v=build([us,ca,offer]);
 assert.equal(v.roster.length,1);
 assert.equal(v.coverage.filter(r=>r.missing_families.length===1).length,63);
 assert.deepEqual(v,build([offer,ca,us]));
});
test('100 shared slots, national ties deterministic',()=>{
 const ranked=Array.from({length:120},(_,i)=>({...us,family:'x-'+i}));
 const v=build([...ranked,ca]);
 assert.equal(v.roster.length,100);
 assert.equal(v.roster[1].CA,1);
 assert.deepEqual(v,build([ca,...ranked.reverse()]));
});
for(const [name,change] of Object.entries({currency:{currency:'USD'},precision:{msrp:'10.123'},region:{region:'US-CA'},powertrain:{powertrain:'PHEV'},date:{effective:'2026-02-29'},hash:{sha256:null},cohort:{family:'other-car'},fixture:{test_only:true},identity:{ca_id:'ca.fake'}})){
 test('reject '+name,()=>assert.throws(()=>build([us,ca,{...offer,...change}])));
}
test('duplicate controls',()=>{
 assert.throws(()=>build([us,ca,us]));
 assert.throws(()=>build([us,ca,offer,offer]));
});
