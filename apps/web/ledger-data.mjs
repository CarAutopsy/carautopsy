import { readFile, readdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { projectLedger } from "./src/lib/ledger-browse.mjs";

export const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = async (relative, root = ROOT) => JSON.parse(await readFile(path.join(root, relative), "utf8"));
const names = async (relative, root = ROOT) => (await readdir(path.join(root, relative))).sort();
const clean = value => typeof value === "string" && value.trim() ? value.trim() : null;
const number = value => typeof value === "number" && Number.isFinite(value) ? value : null;
const positive = value => number(value) !== null && value > 0 ? value : null;
const scaled = (value, divisor) => positive(value) === null ? null : value / divisor;
const combine = (...parts) => parts.filter(Boolean).join(" ");
const safeMake = make => {
  const name = clean(make);
  if (!name) return "Unidentified";
  const aliases = { vw: "Volkswagen", volkswagen: "Volkswagen", skoda: "Skoda", "škoda": "Skoda", xpeng: "XPeng", cupra: "Cupra", citroen: "Citroen", "citroën": "Citroen", "mercedes-benz": "Mercedes-Benz", "mercedes": "Mercedes-Benz", smart: "smart" };
  return aliases[name.toLowerCase()] ?? name;
};
const field = (label, value, unit = "") => {
  const v = typeof value === "number" ? number(value) : clean(value);
  return v === null ? null : [label, unit ? `${v} ${unit}` : String(v)];
};
const details = (...rows) => rows.filter(Boolean);
const restricted = record => Boolean(record?.extensions?.quarantine) || record?.restricted === true || /retract|quarantin|held/i.test(String(record?.status ?? ""));
const privateRecord = record => /LOCAL_ONLY/i.test(String(record?.privacy_scope ?? record?.scope ?? ""));
const knownRetracted = identity => /^(skoda|škoda)$/i.test(String(identity?.make)) && /enyaq|elroq/i.test(String(identity?.model)) && /85\s*x|\bRS\b/i.test(combine(identity?.variant_name, identity?.variant, identity?.trim, identity?.powertrain_name));

export function ledgerRows(input) {
  return projectLedger(input).map(row => ({
    id: "family:" + row.id, make: safeMake(row.make), name: row.name, category: "Family ledger",
    status: row.status === "researched" ? "Researched family" : "Pending research",
    fields: [["Record level", "Model family; no exact trim implied"]],
  }));
}
export function canonicalRow(record, filename) {
  if (privateRecord(record)) return null;
  const i = record.identity ?? {};
  const make = clean(i.make), model = clean(i.model);
  const title = combine(make, model, clean(i.variant_name ?? i.variant));
  const held = restricted(record) || knownRetracted(i);
  const p = record.performance ?? {}, e = record.energy ?? {}, d = record.dimensions ?? {};
  const offer = Array.isArray(record.offers) ? record.offers[0] ?? {} : {};
  const hasIdentity = Boolean(make && model);
  return {
    id: "catalog:" + filename, make: safeMake(make), name: hasIdentity ? title : combine(make, "— incomplete identity") || "Unidentified vehicle",
    category: "Catalogue record", status: held ? "Restricted — specifications withheld" : hasIdentity ? "Stored configuration — not a verified offer" : "Incomplete identity",
    fields: details(field("Generation", i.generation), field("Trim", i.trim), field("Model year", i.model_year_from), field("Powertrain", i.powertrain), field("Body style", i.body_style), field("Vehicle class", i.vehicle_class),
      ...(!held && hasIdentity ? [
        field("Continuous electric power", scaled(p.electric_motor_continuous_power_w, 1000), "kW"),
        field("Peak electric power", scaled(p.electric_motor_peak_power_w, 1000), "kW"),
        field("Combustion engine power", scaled(p.combustion_engine_power_w, 1000), "kW"),
        field("Power (basis unspecified)", scaled(p.power_w, 1000), "kW"),
        field("Usable battery", scaled(e.battery_usable_wh, 1000), "kWh"),
        field("Gross battery", scaled(e.battery_gross_wh, 1000), "kWh"),
        field("WLTP consumption", scaled(e.consumption_wh_km?.wltp_combined, 10), "kWh/100 km"),
        field("Measured consumption", scaled(e.consumption_wh_km?.real_world, 10), "kWh/100 km"),
        field("WLTP range", scaled(e.range_m?.wltp, 1000), "km"),
        field("Recorded own weight", positive(d.own_weight_kg), "kg"),
        field("Curb mass", positive(d.curb_mass_kg), "kg"),
        field("Maximum permissible mass", positive(d.max_permissible_mass_kg), "kg"),
        field("Recorded gross price", scaled(offer.list_price_minor, 100), clean(offer.currency) ?? ""),
        field("Price date", offer.price_date ?? offer.price_as_of), field("Market", offer.market ?? offer.country)
      ] : []))
  };
}
export function atlasRow(record, batch, index) {
  if (privateRecord(record) || restricted(record)) return null;
  const i = record.identity ?? {}, p = record.powertrain ?? {}, w = record.wltp ?? {}, m = record.mass_measurements ?? {}, price = record.pricing ?? {};
  if (!clean(i.make) || !clean(i.model)) return null;
  const hold = knownRetracted(i);
  const title = combine(i.make, i.model, clean(i.trim), clean(i.powertrain_name));
  return {
    id: "atlas:" + batch + ":" + String(record.record_id ?? index) + ":" + index,
    make: safeMake(i.make), name: title, category: "Research observation",
    status: hold ? "Original research — potentially retracted specifications withheld" : "Original unverified research — review corrections may apply",
    fields: details(field("Generation", i.generation), field("Trim", i.trim), field("Model year", i.model_year), field("Market", i.market), field("Order code", i.order_code), field("Powertrain", i.powertrain_name), field("Fuel", p.fuel),
      ...(!hold ? [
        field("System power (reported)", positive(p.system_power_kW), "kW"), field("Combustion power (reported)", positive(p.combustion_engine?.power_kW), "kW"),
        field("Electric power (reported; basis not inferred)", positive(p.electric_motor?.power_kW), "kW"),
        field("Peak electric power (reported)", positive(p.electric_motor?.peak_power_kW ?? p.electric_motor?.peak_power_kw), "kW"),
        field("Usable battery (reported)", positive(p.battery_usable_kwh), "kWh"), field("Gross battery (reported)", positive(p.battery_gross_kwh), "kWh"),
        field("Battery capacity (basis unspecified)", positive(p.battery_kWh), "kWh"),
        field("WLTP electricity consumption", positive(w.consumption_combined_kwh_100km), "kWh/100 km"),
        field("WLTP fuel consumption", positive(w.consumption_combined_l_100km), "l/100 km"),
        field("WLTP range (reported)", positive(w.range_km), "km"),
        field("Curb weight (reported basis)", positive(m.curb_weight_kg), "kg"), field("Mass definition", m.curb_weight_definition),
        field("Gross vehicle weight (reported)", positive(m.gross_vehicle_weight_kg), "kg"),
        field("Observed price (not a current offer)", positive(price.value_eur), clean(price.currency) ?? ""),
        field("Price basis", price.price_type), field("Price date", price.price_date), field("VAT basis", price.vat_status),
        field("Transmission", p.transmission), field("Drivetrain", p.drivetrain)
      ] : []))
  };
}
export function candidateRow(record, filename) {
  if (privateRecord(record) || restricted(record) || record.approval?.owner_approved_for_approximate_catalog_preparation_only !== true) return null;
  const i = record.identity ?? {}, p = record.price ?? {}, raw = record.raw_staging_record ?? {};
  if (!clean(i.make) || !clean(i.model)) return null;
  return {id: "candidate:" + filename, make: safeMake(i.make), name: combine(i.make,i.model,clean(i.variant)), category: "Approximate candidate", status: "Research only — approximate, not a quotation",
    fields: details(field("Model year",i.model_year),field("Powertrain",i.powertrain),field("Market",raw.market),field("Drivetrain",i.drivetrain),field("WLTP range",positive(raw.wltp_range_km),"km"),field("Usable battery",positive(raw.battery_capacity_usable_kwh),"kWh"),field("Gross battery",positive(raw.battery_capacity_gross_kwh),"kWh"),field("Recorded indicative price",positive(p.price_value),clean(p.currency) ?? ""),field("Price basis",p.price_basis),field("Price date",p.price_source_date))};
}
export function digestRows(input) {
  return (input.family_fold_in ?? []).filter(row => row.proposed_action === "ADD_FAMILY" && Array.isArray(row.privacy_scope) && row.privacy_scope.length === 1 && row.privacy_scope[0] === "PUBLIC_ONLY" && Array.isArray(row.sources) && row.sources.length && row.sources.every(s => s.scope === "PUBLIC_ONLY" && s.nexus_issue !== 216) && clean(row.canonical_family)).map((row, index) => {
    const name = row.canonical_family;
    const make = name.startsWith("Lynk & Co ") ? "Lynk & Co" : name.split(/\s+/)[0];
    return {id:"digest:"+index+":"+name,make:safeMake(make),name,category:"Additional family lead",status:"Research proposal — not an accepted configuration",fields:[["Record level","Family proposal; no exact trim implied"]]};
  });
}
export async function loadInventory(root = ROOT) {
  const ledger = await read("data/research/first100/first100_family_ledger_20261205_v3.json", root);
  const digest = await read("data/research/first100/intake_digest_209_219_20261205.json", root);
  const atlasNames = (await names("data/research", root)).filter(name => /^motor_atlas_mistral_b\d{3}_2026120[34]\.json$/.test(name));
  const canonicalNames = (await names("catalog/variants", root)).filter(name => name.endsWith(".json"));
  const candidateDir = "catalog/candidates/owner-approved-approximate-2026-11-22";
  const candidateNames = (await names(candidateDir, root)).filter(name => /^\d{3}-.*\.json$/.test(name));
  const linked = await read("data/research/first100/public_nexus_vehicle_observations_20261207.json", root);
  if(linked.scope!=="PUBLIC_ONLY" || linked.status!=="RESEARCH_ONLY" || !Array.isArray(linked.rows)) throw Error("Invalid linked research");
  const allowedIssues = new Set(linked.sources.filter(source=>source.scope==="PUBLIC_ONLY"&&source.digest_check==="MATCHED_FENCE_TO_EOF_MINUS_FINAL_BYTE").map(source=>source.issue));
  const nexusRows = linked.rows.map(row=>{
    if(!allowedIssues.has(row.source_issue)||typeof row.id!=="string"||typeof row.make!=="string"||typeof row.name!=="string"||row.category!=="Linked research observation"||typeof row.status!=="string"||!Array.isArray(row.fields)||!row.fields.every(pair=>Array.isArray(pair)&&pair.length===2&&pair.every(v=>typeof v==="string"))) throw Error("Invalid public observation row");
    return {id:"nexus:"+row.id,make:safeMake(row.make),name:row.name,category:row.category,status:row.status,fields:row.fields};
  });
  const families = ledgerRows(ledger);
  const leads = digestRows(digest);
  const atlas = (await Promise.all(atlasNames.map(async filename => (await read("data/research/"+filename, root)).map((row,index)=>atlasRow(row,filename,index))))).flat().filter(Boolean);
  const canonical = (await Promise.all(canonicalNames.map(async filename => canonicalRow(await read("catalog/variants/"+filename,root),filename)))).filter(Boolean);
  const candidates = (await Promise.all(candidateNames.map(async filename => candidateRow(await read(candidateDir+"/"+filename,root),filename)))).filter(Boolean);
  const rows = [...families,...leads,...atlas,...canonical,...candidates,...nexusRows];
  if (new Set(rows.map(row=>row.id)).size !== rows.length) throw Error("Duplicate source row ID");
  rows.sort((a,b)=>a.make.localeCompare(b.make)||a.name.localeCompare(b.name)||a.category.localeCompare(b.category));
  return {rows, counts:{families:families.length,leads:leads.length,atlas:atlas.length,canonical:canonical.length,candidates:candidates.length,linked:nexusRows.length}, batches:atlasNames.length};
}
export function filterRows(rows, query="", make="", category="") {
  const tokens=query.toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
  return rows.filter(row=>(!make||row.make===make)&&(!category||row.category===category)&&tokens.every(token=>`${row.name} ${row.make} ${row.fields.map(pair=>pair[1]).join(" ")}`.toLocaleLowerCase().includes(token)));
}
