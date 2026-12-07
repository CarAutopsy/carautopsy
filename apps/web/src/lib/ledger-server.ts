import { readFile } from "node:fs/promises";
import path from "node:path";
import { projectLedger } from "./ledger-browse.mjs";

export async function readLedgerFamilies() {
  const source = path.resolve(process.cwd(), "..", "..", "data/research/first100/first100_family_ledger_20261205_v3.json");
  return projectLedger(JSON.parse(await readFile(source, "utf8")));
}
