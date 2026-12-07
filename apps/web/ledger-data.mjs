import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { projectLedger } from "./src/lib/ledger-browse.mjs";

export const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = async (relative, root = ROOT) => JSON.parse(await readFile(path.join(root, relative), "utf8"));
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
  const v = typeof value === "number" ? positive(value) : clean(value);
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
    auditFields: [],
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
      ] : [])),
    auditFields: [],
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
      ] : [])),
    auditFields: [],
  };
}
export function candidateRow(record, filename) {
  if (privateRecord(record) || restricted(record) || record.approval?.owner_approved_for_approximate_catalog_preparation_only !== true) return null;
  const i = record.identity ?? {}, p = record.price ?? {}, raw = record.raw_staging_record ?? {};
  if (!clean(i.make) || !clean(i.model)) return null;
  return {id: "candidate:" + filename, make: safeMake(i.make), name: combine(i.make,i.model,clean(i.variant)), category: "Approximate candidate", status: "Research only — approximate, not a quotation",
    fields: details(field("Model year",i.model_year),field("Powertrain",i.powertrain),field("Market",raw.market),field("Drivetrain",i.drivetrain),field("WLTP range",positive(raw.wltp_range_km),"km"),field("Usable battery",positive(raw.battery_capacity_usable_kwh),"kWh"),field("Gross battery",positive(raw.battery_capacity_gross_kwh),"kWh"),field("Recorded indicative price",positive(p.price_value),clean(p.currency) ?? ""),field("Price basis",p.price_basis),field("Price date",p.price_source_date)),
    auditFields: [],
  };
}

export function consolidatedRow(cfg) {
  const s = cfg.specs ?? {};
  const gen = clean(cfg.generation);
  const variant = clean(cfg.variant);
  const includeGen = gen && variant && !variant.toLowerCase().includes(gen.toLowerCase());
  const name = combine(cfg.make, cfg.model, includeGen ? `(${gen})` : null, variant);

  // Clean summary pills for the collapsed row header
  const batVal = positive(s.battery_usable_kwh) ?? positive(s.battery_gross_kwh) ?? positive(s.battery_unspecified_kwh);
  const pwrVal = positive(s.electric_peak_power_kw) ?? positive(s.system_power_kw) ?? positive(s.combustion_power_kw) ?? positive(s.electric_continuous_power_kw);
  const firstPrice = (cfg.market_observations ?? [])[0];
  const summaryBits = [
    clean(cfg.powertrain),
    batVal ? `${batVal} kWh` : null,
    pwrVal ? `${pwrVal} kW` : null,
    positive(s.wltp_range_km) ? `${positive(s.wltp_range_km)} km WLTP` : null,
    firstPrice ? `${firstPrice.market ?? "EU"} €${Number(firstPrice.price_value).toLocaleString("en-US")}` : null,
    `${cfg.completeness_score ?? 0}% field coverage`,
  ].filter(Boolean);
  if (cfg.identity_status === "UNRESOLVED_OBSERVATION") summaryBits.push("unresolved identity");
  if (cfg.conflicts?.length) summaryBits.push(`${cfg.conflicts.length} conflict${cfg.conflicts.length === 1 ? "" : "s"}`);
  if (cfg.quarantine_notices?.length) summaryBits.push("safeguard");

  const marketFields = (cfg.market_observations ?? []).map(m => {
    const bits = [
      `€${Number(m.price_value).toLocaleString("en-US")}`,
      clean(m.price_basis)?.replace(/_/g, " "),
      clean(m.price_date),
    ].filter(Boolean).join(" · ");
    return [`Price (${m.market ?? "EU"})`, bits];
  });

  const IDENT_LABELS = {
    AT_NATCODE: "AT Natcode",
    DE_HSN_TSN: "DE HSN/TSN",
    EU_TYPE_APPROVAL_TVV: "EU Type Approval",
  };
  const PUBLIC_EXPORT_RIGHTS_ALLOWLIST = new Set([
    "CC BY 4.0",
    "CC BY 4.0 (EEA type-approval microdata)",
    "CC0 1.0",
    "DL_DE_BY_2_0",
    "DL_DE_BY_2_0_OR_PUBLIC_REGISTER",
    "ASTRA_OPEN_DATA_SWISS",
    "PUBLIC_SECONDARY_DIRECTORY",
  ]);
  const ownerInternal = Boolean(cfg._ownerInternal);
  const visibleIdentifiers = (cfg.identifiers ?? []).filter(ident => {
    if (ownerInternal) return true;
    const rights = clean(ident?.rights_status);
    return ident?.public_export_allowed === true && rights !== null && PUBLIC_EXPORT_RIGHTS_ALLOWLIST.has(rights);
  });
  const identifierFields = visibleIdentifiers.map(ident => [
    IDENT_LABELS[ident.system] ?? ident.system,
    `${ident.raw_code} (${ident.match_status} · ${ident.rights_status})`,
  ]);
  const identifierCodes = [...new Set(
    visibleIdentifiers
      .map(ident => clean(ident.raw_code)?.toLocaleLowerCase())
      .filter(Boolean)
  )];

  const auditFields = details(
    field("Sources", `${cfg.provenance.length} (${cfg.provenance.join(", ")})`),
    ...(cfg.conflicts ?? []).map(c => [
      `Conflict (${c.field})`,
      `Kept ${c.kept_value} (${c.kept_source}) vs ${c.conflicting_value} (${c.conflicting_source})`,
    ]),
    ...(cfg.quarantine_notices ?? []).map(q => [
      "Safeguard notice",
      `${q.reason} (${q.source_id})`,
    ]),
    field("Evidence flags", cfg.evidence_flags?.length ? cfg.evidence_flags.join(", ") : null)
  );

  return {
    id: cfg.config_id,
    make: safeMake(cfg.make),
    name,
    category: cfg.identity_status === "UNRESOLVED_OBSERVATION" ? "Unresolved observation" : "Vehicle configuration",
    completeness: cfg.completeness_score ?? 0,
    status: summaryBits.join(" · "),
    identifierCodes,
    fields: details(
      field("Generation", cfg.generation),
      field("Model year", cfg.model_year),
      field("Powertrain", cfg.powertrain),
      field("Drivetrain", cfg.drivetrain),
      field("Body style", cfg.body_style),
      field("Continuous electric power (30 min)", positive(s.electric_continuous_power_kw), "kW"),
      field("Peak electric power", positive(s.electric_peak_power_kw), "kW"),
      field("System power", positive(s.system_power_kw), "kW"),
      field("Combustion power", positive(s.combustion_power_kw), "kW"),
      field("Usable battery", positive(s.battery_usable_kwh), "kWh"),
      field("Gross battery", positive(s.battery_gross_kwh), "kWh"),
      field("Battery (basis unspecified)", positive(s.battery_unspecified_kwh), "kWh"),
      field("WLTP electricity consumption", positive(s.wltp_consumption_kwh_100km), "kWh/100 km"),
      field("Measured electricity consumption", positive(s.measured_consumption_kwh_100km), "kWh/100 km"),
      field("WLTP fuel consumption", positive(s.wltp_consumption_l_100km), "l/100 km"),
      field("WLTP range", positive(s.wltp_range_km), "km"),
      field("Measured range", positive(s.measured_range_km), "km"),
      field("AT own weight (Eigengewicht)", positive(s.at_own_weight_kg), "kg"),
      field("Curb weight (EU / reported)", positive(s.curb_weight_kg), "kg"),
      field("Maximum permissible mass", positive(s.gross_vehicle_weight_kg), "kg"),
      ...marketFields,
      ...identifierFields
    ),
    auditFields,
  };
}

function gapRow(gap) {
  const rankLabel = gap.target_rank != null ? `Rank #${gap.target_rank}` : "Unranked";
  return {
    id: `gap:${gap.canonical_family}`,
    make: safeMake(gap.make),
    name: gap.canonical_family,
    category: "Research gap (family only)",
    completeness: 0,
    status: `${rankLabel} · No concrete configuration yet`,
    identifierCodes: [],
    fields: details(
      field("Ledger status", gap.ledger_status),
      field("Cited sources", String(gap.source_count ?? 0)),
      field("Missing mandatory fields", gap.missing_mandatory_fields?.length ? gap.missing_mandatory_fields.join(", ") : null)
    ),
    auditFields: [],
  };
}

export async function loadInventory(root = ROOT) {
  const inv = await read("data/inventory/consolidated_vehicle_inventory.json", root);
  if (!Array.isArray(inv.configurations) || !Array.isArray(inv.family_gaps)) {
    throw Error("Invalid consolidated vehicle inventory");
  }
  const ownerInternal = inv.scope === "RESEARCH_CONSOLIDATED_OWNER_INTERNAL";
  const configs = inv.configurations.map(cfg => consolidatedRow({ ...cfg, _ownerInternal: ownerInternal }));
  const gaps = inv.family_gaps.map(gapRow);
  const rows = [...configs, ...gaps];
  if (new Set(rows.map(row => row.id)).size !== rows.length) throw Error("Duplicate consolidated row ID");
  rows.sort((a, b) => a.make.localeCompare(b.make) || a.category.localeCompare(b.category) || (b.completeness - a.completeness) || a.name.localeCompare(b.name));
  return {
    rows,
    summary: inv.summary,
    safeguards: inv.safeguards,
    counts: {
      unique_configurations: inv.summary.unique_configurations,
      distinct_manufacturers: inv.summary.distinct_manufacturers,
      configs_with_price: inv.summary.configs_with_price,
      configs_with_power: inv.summary.configs_with_power,
      configs_with_battery: inv.summary.configs_with_battery,
      configs_with_at_own_weight: inv.summary.configs_with_at_own_weight,
      family_gaps: inv.summary.first100_families_without_configs,
      motor_atlas_correction_applications: inv.summary.motor_atlas_correction_applications,
      average_completeness_score: inv.summary.average_completeness_score,
      nexus_eligible_issues: inv.summary.nexus_eligible_issues,
      sqlite_table_counts: inv.summary.sqlite_table_counts,
    },
  };
}

const IDENTIFIER_FIELD_SET = new Set(["AT Natcode", "DE HSN/TSN", "EU Type Approval"]);
const IDENTIFIER_CODE_TOKEN_RE = /^(?:\d{5,6}|\d{1,4}\/[a-z0-9]{1,4}|e\d+\*[^\s]+)$/i;

export function filterRows(rows, query = "", make = "", category = "") {
  const tokens = query.toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
  return rows.filter(row => {
    if ((make && row.make !== make) || (category && row.category !== category)) return false;
    if (!tokens.length) return true;
    const codes = row.identifierCodes ?? [];
    const freeText = `${row.name} ${row.make} ${row.status} ${row.fields.filter(pair => !IDENTIFIER_FIELD_SET.has(pair[0])).map(pair => pair[1]).join(" ")}`.toLocaleLowerCase();
    return tokens.every(token => {
      if (IDENTIFIER_CODE_TOKEN_RE.test(token)) {
        return codes.includes(token);
      }
      return codes.includes(token) || freeText.includes(token);
    });
  });
}
