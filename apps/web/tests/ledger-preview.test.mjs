import assert from "node:assert/strict";
import { test } from "node:test";
import { loadInventory, filterRows, canonicalRow, atlasRow } from "../ledger-data.mjs";
test("actual inventory reads the 15 atlas batches and the ledger",async()=>{
 const data=await loadInventory();
 assert.equal(data.batches,15);
 assert.equal(data.counts.atlas,542);
 assert.equal(data.counts.families,150);
 assert.equal(data.counts.canonical,124);
 assert.equal(data.counts.linked,29);
 const linked=filterRows(data.rows,"","Tesla","Linked research observation");
 assert.ok(linked.some(row=>row.name==="Tesla Model 3 Performance"));
 assert.ok(linked.some(row=>row.name==="Tesla Model 3 LR AWD"));
 assert.ok(linked.some(row=>row.name.includes("Maximum Range RWD")));
 assert.ok(data.rows.some(row=>row.name==="BYD Atto 3"));
 assert.ok(filterRows(data.rows,"","Tesla").some(row=>row.name==="Tesla Model Y"));
 assert.ok(!data.rows.some(row=>row.category==="Family ledger"&&["VW ID.Buzz","Citroen e-C3"].includes(row.name)));
 assert.equal(new Set(data.rows.map(row=>row.id)).size,data.rows.length);
});
test("restricted canonical values are withheld and null measurements are absent",()=>{
 const record={identity:{make:"Tesla",model:"Model 3"},extensions:{quarantine:{}},energy:{battery_usable_wh:60000000}};
 assert.ok(!canonicalRow(record,"x").fields.some(([name])=>name.includes("battery")));
 const row=atlasRow({identity:{make:"Test",model:"Car"},powertrain:{battery_kWh:null}},"batch",0);
 assert.ok(!row.fields.some(([name])=>name.includes("Battery")));
});
