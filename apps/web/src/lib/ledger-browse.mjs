// Identity-only projection. Never return source objects, technical values or private notes.
/** @typedef {{id:string, name:string, make:string, status:"researched"|"planned"}} LedgerFamily */
/** @param {any} input @returns {LedgerFamily[]} */
export function projectLedger(input) {
  if (!input || input.ledger_id !== "first100_family_ledger_20261205_v3" || !Array.isArray(input.families)) throw new Error("Invalid vehicle inventory");
  /** @type {LedgerFamily[]} */
  const rows = [];
  const seen = new Set();
  for (const row of input.families) {
    if (!row || typeof row.canonical_family !== "string" || !row.canonical_family.trim() || !Array.isArray(row.privacy_scope) || !Array.isArray(row.sources) || !["researched","unattempted"].includes(row.status)) throw new Error("Invalid vehicle family");
    const name = row.canonical_family.trim();
    const id = name.normalize("NFC").toLowerCase();
    if (seen.has(id)) throw new Error("Duplicate vehicle family");
    seen.add(id);
    if (!row.privacy_scope.includes("PUBLIC_ONLY")) continue;
    const sources = row.sources.filter(source => source?.scope === "PUBLIC_ONLY");
    if (row.status === "researched" && !sources.some(source => ["obs","listing_only","enrichment"].includes(source.kind))) continue;
    if (row.status === "unattempted" && (row.privacy_scope.length !== 1 || !sources.length)) continue;
    // The ledger records a full family label, not separate manufacturer/model fields.
    // These three compact MG names are exceptions to the first-token convention.
    const first = name.split(/\s+/)[0];
    const make = first === "VW" ? "Volkswagen" : /^(MG4|MGS5|MG3)$/.test(first) ? "MG" : first;
    rows.push({ id, name, make, status: row.status === "researched" ? "researched" : "planned" });
  }
  return rows.sort((a,b) => a.make.localeCompare(b.make) || a.name.localeCompare(b.name));
}

/** @param {LedgerFamily[]} rows @param {string} query @param {string} make @returns {LedgerFamily[]} */
export function filterLedger(rows, query, make) {
  const q = query.trim().toLowerCase();
  return rows.filter(row => (!make || row.make === make) && (!q || `${row.make} ${row.name}`.toLowerCase().includes(q)));
}
