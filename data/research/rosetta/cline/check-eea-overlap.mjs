import fs from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const XLSX = require("xlsx");

const base = "C:/Users/Architekt/Documents/GitHub/Projects/_worktrees/carautopsy/rosetta-cline/docs/data-sources/sample/";
const files = ["eea_at_120.tsv", "eea_at_2017_sample.tsv", "eea_at_2018_wltp_sample.tsv"];
const idSets = {};
for (const f of files) {
  const wb = XLSX.readFile(base + f, { raw: true });
  const rows = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]], { defval: "" });
  idSets[f] = new Set(rows.map((r) => String(r.ID)));
  const years = [...new Set(rows.map((r) => String(r.It ?? "").slice(0, 4)))].filter((y) => /^\d{4}$/.test(y));
  console.log(f, "rows:", rows.length, "unique IDs:", idSets[f].size, "It-year values:", years.slice(0, 6).join(","));
}
const a = [...idSets["eea_at_120.tsv"]].filter((id) => idSets["eea_at_2018_wltp_sample.tsv"].has(id));
const b = [...idSets["eea_at_2018_wltp_sample.tsv"]].filter((id) => idSets["eea_at_2017_sample.tsv"].has(id));
const c = [...idSets["eea_at_120.tsv"]].filter((id) => idSets["eea_at_2017_sample.tsv"].has(id));
console.log("overlap 120∩2018wltp:", a.length, "| 2018wltp∩2017:", b.length, "| 120∩2017:", c.length);
