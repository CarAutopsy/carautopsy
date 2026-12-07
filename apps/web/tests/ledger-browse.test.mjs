import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { projectLedger, filterLedger } from "../src/lib/ledger-browse.mjs";

test("actual ledger: public families are visible, held families withheld, planned distinct", async () => {
  const data = JSON.parse(await readFile(new URL("../../../data/research/first100/first100_family_ledger_20261205_v3.json", import.meta.url), "utf8"));
  const rows = projectLedger(data);
  assert.equal(rows.length, 150);
  assert.equal(rows.filter(row => row.status === "researched").length, 142);
  assert.equal(rows.filter(row => row.status === "planned").length, 8);
  assert.equal(new Set(rows.map(row => row.id)).size, rows.length);
  assert.deepEqual(filterLedger(rows, "", "Tesla").map(row => row.name), ["Tesla Model 3", "Tesla Model Y"]);
  assert.ok(filterLedger(rows, "", "BYD").some(row => row.name === "BYD Atto 3"));
  assert.ok(!rows.some(row => row.name === "VW ID.Buzz" || row.name === "Citroen e-C3"));
  for (const row of rows) assert.deepEqual(Object.keys(row).sort(), ["id","make","name","status"]);
  assert.throws(() => projectLedger({...data, families: [...data.families, data.families[0]]}));
});
