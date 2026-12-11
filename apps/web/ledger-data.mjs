import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import { fileURLToPath } from "node:url";
import { projectLedger } from "./src/lib/ledger-browse.mjs";

export { SUPPORTED_TCO_MARKETS, requireMarket, scaleTcoScenarioByMileage, buildTcoComparison, parseFilterHash, parseTcoMarketHash, serializeFilterHash, scenarioKey, filterTcoScenariosByMarket } from "./tco-compare.mjs";

export const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = async (relative, root = ROOT) => JSON.parse(await readFile(path.join(root, relative), "utf8"));
const readOptional = async (relative, root = ROOT) => {
  const full = path.join(root, relative);
  return existsSync(full) ? JSON.parse(await readFile(full, "utf8")) : null;
};
const clean = value => typeof value === "string" && value.trim() ? value.trim() : null;
const number = value => typeof value === "number" && Number.isFinite(value) ? value : null;
const positive = value => number(value) !== null && value > 0 ? value : null;
const scaled = (value, divisor) => positive(value) === null ? null : value / divisor;
const combine = (...parts) => parts.filter(Boolean).join(" ");
const safeMake = make => {
  const name = clean(make);
  if (!name) return "Unidentified";
  const aliases = {
    vw: "Volkswagen", volkswagen: "Volkswagen", skoda: "Skoda", "škoda": "Skoda",
    xpeng: "XPeng", cupra: "Cupra", citroen: "Citroen", "citroën": "Citroen",
    "mercedes-benz": "Mercedes-Benz", mercedes: "Mercedes-Benz", smart: "smart",
    omoda: "OMODA", jaecoo: "JAECOO", exeed: "EXEED",
  };
  return aliases[name.toLowerCase()] ?? name;
};
const formatMoney = (value, currency) => {
  const num = Number(value).toLocaleString("en-US");
  const cur = clean(currency)?.toUpperCase();
  if (!cur || cur === "EUR") return `€${num}`;
  if (cur === "CNY" || cur === "RMB") return `CN¥${num}`;
  return `${cur} ${num}`;
};
const field = (label, value, unit = "") => {
  const v = typeof value === "number" ? positive(value) : clean(value);
  return v === null ? null : [label, unit ? `${v} ${unit}` : String(v)];
};
const details = (...rows) => rows.filter(Boolean);
export const PUBLIC_EXPORT_RIGHTS_ALLOWLIST = new Set([
  "CC BY 4.0",
  "CC BY 4.0 (EEA type-approval microdata)",
  "CC0 1.0",
  "DL_DE_BY_2_0",
]);

export function isPublicScenario(scenario) {
  return Boolean(
    scenario
    && typeof scenario === "object"
    && !Array.isArray(scenario)
    && scenario.visibility === "PUBLIC_ONLY"
  );
}

// Mirrors is_public_source_id in scripts/build_r_int_009_artifacts.py.
const PUBLIC_SOURCE_ID = /^(?:\d+(?::.*)?|NEXUS(?:[\s#-]+\d+).*|R-INT-0(?:08|10|12|13|14|15|16|17).*|ROSETTA-R-INT-\d+.*|R17:.*|CARAUTOPSY-PR32[23].*)$/i;
const RESTRICTED_SOURCE_TOKEN = /atlas|candidate|catalog|curated|eurotax|owner_internal|local_only|restricted/i;

export function isPublicSourceId(sourceId) {
  if (typeof sourceId !== "string") return false;
  const id = sourceId.trim();
  return PUBLIC_SOURCE_ID.test(id) && !RESTRICTED_SOURCE_TOKEN.test(id) && !/\b316\b/.test(id);
}

const publicDisclosure = scenario => Array.isArray(scenario.source_ids)
  ? { ...scenario, source_ids: scenario.source_ids.filter(isPublicSourceId) }
  : { ...scenario, source_ids: [] };

export function filterVisibleScenarios(scenarios, configIdSet = null, ownerInternal = false) {
  if (!Array.isArray(scenarios)) return [];
  const allowInternal = ownerInternal === true;
  const visible = scenarios.filter(s => {
    if (!s || typeof s !== "object" || Array.isArray(s)) return false;
    if (typeof s.config_id !== "string" || !s.config_id) return false;
    if (configIdSet instanceof Set && !configIdSet.has(s.config_id)) return false;
    return allowInternal || isPublicScenario(s);
  });
  return allowInternal ? visible : visible.map(publicDisclosure);
}

export function exportPublicScenarios(scenarios, configIdSet = null) {
  return filterVisibleScenarios(scenarios, configIdSet, false);
}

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

const classifySegmentFallback = cfg => {
  const mkSlug = clean(cfg.make_slug)?.toLowerCase() ?? "";
  const mos = cfg.market_observations ?? [];
  const mkts = new Set(mos.map(m => clean(m?.market)?.toUpperCase()).filter(Boolean));
  const euMkts = new Set(["AT", "DE", "EU", "NL", "FR", "IT", "ES", "NO", "SE", "CH"]);
  const hasEu = [...mkts].some(m => euMkts.has(m));
  if (mkSlug === "exeed" || (mkts.has("CN") && !hasEu && !(cfg.identifiers?.length))) {
    return "Non-European research";
  }
  const genLow = clean(cfg.generation)?.toLowerCase() ?? "";
  if (["pre-highland", "pre-juniper", "original", "facelift-2016", "historical", "2023-2024", "2025 historical"].some(k => genLow.includes(k))) {
    return "Historical research";
  }
  if (typeof cfg.model_year === "number" && cfg.model_year <= 2024 && !genLow.includes("highland")) {
    return "Historical research";
  }
  return "European commercial";
};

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
    firstPrice ? `${firstPrice.market ?? "EU"} ${formatMoney(firstPrice.price_value, firstPrice.currency)}` : null,
    `${cfg.completeness_score ?? 0}% field coverage`,
  ].filter(Boolean);
  if (cfg.identity_status === "UNRESOLVED_OBSERVATION") summaryBits.push("unresolved identity");
  if (cfg.conflicts?.length) summaryBits.push(`${cfg.conflicts.length} conflict${cfg.conflicts.length === 1 ? "" : "s"}`);
  if (cfg.quarantine_notices?.length) summaryBits.push("safeguard");

  const marketFields = (cfg.market_observations ?? []).map(m => {
    const bits = [
      formatMoney(m.price_value, m.currency),
      clean(m.price_basis)?.replace(/_/g, " "),
      clean(m.price_date),
    ].filter(Boolean).join(" · ");
    return [`Price (${m.market ?? "EU"})`, bits];
  });

  const IDENT_LABELS = {
    AT_NATCODE: "AT Natcode",
    DE_HSN_TSN: "DE HSN/TSN",
    DE_KBA_HHN_PARTIAL: "DE KBA Commercial Model (TSN only)",
    CH_TG: "CH Typengenehmigung",
    EU_TYPE_APPROVAL_TVV: "EU Type Approval",
  };
  const PUBLIC_EXPORT_RIGHTS_ALLOWLIST = new Set([
    "CC BY 4.0",
    "CC BY 4.0 (EEA type-approval microdata)",
    "CC0 1.0",
    "DL_DE_BY_2_0",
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

  // The public view names public source identifiers only, in the data itself.
  const mayName = id => ownerInternal || isPublicSourceId(id);
  const ref = id => (mayName(id) ? id : "source withheld");
  const namedSources = cfg.provenance.filter(mayName);
  const auditFields = details(
    field("Sources", `${cfg.provenance.length}${namedSources.length ? ` (${namedSources.join(", ")})` : ""}`),
    ...(cfg.conflicts ?? []).map(c => [
      `Conflict (${c.field})`,
      `Kept ${c.kept_value} (${ref(c.kept_source)}) vs ${c.conflicting_value} (${ref(c.conflicting_source)})`,
    ]),
    ...(cfg.quarantine_notices ?? []).map(q => [
      "Safeguard notice",
      `${q.reason} (${ref(q.source_id)})`,
    ]),
    field("Evidence flags", cfg.evidence_flags?.length ? cfg.evidence_flags.join(", ") : null)
  );

  const tcoEntry = cfg._tcoEntry ?? null;
  const tcoScenarios = Array.isArray(cfg._tcoScenarios) ? cfg._tcoScenarios : (cfg._tcoScenario ? [cfg._tcoScenario] : []);
  const tcoScenario = tcoScenarios[0] ?? null;
  const tcoNearReady = cfg._tcoNearReady ?? null;
  const segment = tcoEntry?.segment ?? classifySegmentFallback(cfg);
  const tcoTier = tcoEntry?.tier ?? (segment !== "European commercial" ? "NON_EU_OR_HISTORICAL_RESEARCH" : "PARTIAL_MISSING_STATUTORY_FIELDS");
  const tcoReady = Boolean(tcoEntry?.at_ready || tcoEntry?.de_ready);
  const scenarioMarkets = tcoScenarios.map(sc => sc.market).join("/");
  const tcoFields = details(
    field("Market segment", segment),
    field("TCO readiness", tcoScenarios.length ? `${tcoTier} (Scenario #${scenarioMarkets} Verified)` : tcoTier),
    tcoNearReady
      ? ["Near TCO-ready blocker", `${tcoNearReady.market}: missing ${tcoNearReady.missing_count} field(s) (${tcoNearReady.missing_fields.join(", ")})`]
      : null,
    tcoEntry?.missing_at_fields?.length && segment === "European commercial" && !tcoEntry.at_ready
      ? ["Missing AT statutory inputs", tcoEntry.missing_at_fields.join(", ")]
      : null,
    tcoEntry?.missing_de_fields?.length && segment === "European commercial" && !tcoEntry.de_ready
      ? ["Missing DE statutory inputs", tcoEntry.missing_de_fields.join(", ")]
      : null,
    ...tcoScenarios.map(sc => [
      `5-Year EV Operating + Tax (${sc.market}, excl. dep./fin.)`,
      `€${Number(sc.total_5y_eur).toLocaleString("en-US")} total · €${Number(sc.monthly_eur).toLocaleString("en-US")}/mo operating+tax · Tax €${Number(sc.motor_tax_horizon_eur).toLocaleString("en-US")} · Energy €${Number(sc.energy_5y_eur).toLocaleString("en-US")} (${sc.consumption_basis}) · Pack ${sc.country_pack}`,
    ])
  );

  return {
    id: cfg.config_id,
    variant: variant ?? null,
    modelYear: cfg.model_year ?? null,
    modelYearTo: cfg.production_to ?? null,
    generation: gen ?? null,
    bodyStyle: clean(cfg.body_style) ?? null,
    identityStatus: cfg.identity_status ?? null,
    // Exact-record scenario inputs for the recovered single-car handoff (PR #340).
    // Only observations attached to this configuration are exposed; nothing is
    // borrowed from another model, year, variant or market.
    estimateInputs: {
      powertrain: cfg.powertrain,
      prices: (cfg.market_observations ?? []).filter(o => o.currency === "EUR" && ["uvp_gross", "oem_list_price_brutto_eur", "historical_list_price"].includes(o.price_basis) && positive(o.price_value)).map(o => ({ market: o.market ?? o.country, price: o.price_value, date: o.price_date })),
      consumption: positive(s.measured_consumption_kwh_100km) ?? positive(s.wltp_consumption_kwh_100km) ?? null,
      continuousPower: positive(s.electric_continuous_power_kw) ?? null,
      ownWeight: positive(s.at_own_weight_kg) ?? null,
      curbWeight: positive(s.curb_weight_kg) ?? null,
      maxMass: positive(s.gross_vehicle_weight_kg) ?? null,
    },
    make: safeMake(cfg.make),
    model: clean(cfg.model) ?? "Other",
    name,
    category: cfg.identity_status === "UNRESOLVED_OBSERVATION" ? "Unresolved observation" : "Vehicle configuration",
    powertrain: clean(cfg.powertrain) ?? "",
    segment,
    tcoTier,
    tcoReady,
    tcoScenario,
    tcoScenarios,
    tcoNearReady,
    completeness: cfg.completeness_score ?? 0,
    price: firstPrice ? positive(firstPrice.price_value) : null,
    power: pwrVal ?? null,
    status: [summaryBits.join(" · "), segment !== "European commercial" ? segment : null].filter(Boolean).join(" · "),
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
      ...tcoFields,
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
    model: gap.canonical_family,
    name: gap.canonical_family,
    category: "Research gap (family only)",
    powertrain: "",
    segment: "Research gap (family only)",
    tcoTier: "GAP_UNPOPULATED",
    tcoReady: false,
    tcoScenario: null,
    tcoScenarios: [],
    tcoNearReady: null,
    completeness: 0,
    price: null,
    power: null,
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

export async function loadInventory(root = ROOT, options = {}) {
  const inv = await read("data/inventory/consolidated_vehicle_inventory.json", root);
  if (!Array.isArray(inv.configurations) || !Array.isArray(inv.family_gaps)) {
    throw Error("Invalid consolidated vehicle inventory");
  }
  const tcoMatrix = await readOptional("data/inventory/tco_readiness_matrix.json", root);
  const expandedScenariosDoc = await readOptional("data/inventory/ev_tco_scenarios_expanded.json", root);
  const fallbackScenariosDoc = expandedScenariosDoc ? null : await readOptional("data/inventory/ev_tco_scenarios_10.json", root);
  const tcoScenariosDoc = expandedScenariosDoc ?? fallbackScenariosDoc;
  const tcoScenarioSource = expandedScenariosDoc ? "expanded" : (fallbackScenariosDoc ? "fallback_10" : "none");
  const nearReadyDoc = await readOptional("data/inventory/tco_near_ready_queue.json", root);

  const ownerInternal = inv.scope === "RESEARCH_CONSOLIDATED_OWNER_INTERNAL" && options?.allowOwnerInternal === true;
  const configIdSet = new Set(inv.configurations.map(cfg => cfg.config_id));
  const rawScenarios = filterVisibleScenarios(tcoScenariosDoc?.scenarios ?? [], configIdSet, ownerInternal);
  const tcoEntryById = new Map((tcoMatrix?.entries ?? []).map(e => [e.config_id, e]));
  const tcoScenariosById = new Map();
  for (const s of rawScenarios) {
    if (!tcoScenariosById.has(s.config_id)) tcoScenariosById.set(s.config_id, []);
    tcoScenariosById.get(s.config_id).push(s);
  }
  const nearReadyById = new Map();
  for (const item of nearReadyDoc?.entries ?? []) {
    if (!configIdSet.has(item.config_id)) continue;
    const prev = nearReadyById.get(item.config_id);
    if (!prev || (item.missing_count ?? 99) < (prev.missing_count ?? 99)) {
      nearReadyById.set(item.config_id, {
        market: item.market,
        missing_count: item.missing_count,
        missing_fields: item.missing_fields ?? [],
        research_priority: item.research_priority ?? null,
      });
    }
  }
  const tcoScenarioMarkets = rawScenarios.reduce((acc, s) => {
    const m = String(s.market ?? "").trim().toUpperCase();
    if (m) acc[m] = (acc[m] ?? 0) + 1;
    return acc;
  }, {});

  const configs = inv.configurations.map(cfg => consolidatedRow({
    ...cfg,
    _ownerInternal: ownerInternal,
    _tcoEntry: tcoEntryById.get(cfg.config_id) ?? null,
    _tcoScenarios: tcoScenariosById.get(cfg.config_id) ?? [],
    _tcoNearReady: nearReadyById.get(cfg.config_id) ?? null,
  }));
  const gaps = inv.family_gaps.map(gapRow);
  const rows = [...configs, ...gaps];
  if (new Set(rows.map(row => row.id)).size !== rows.length) throw Error("Duplicate consolidated row ID");
  rows.sort((a, b) => a.make.localeCompare(b.make) || a.category.localeCompare(b.category) || a.model.localeCompare(b.model) || (b.completeness - a.completeness) || a.name.localeCompare(b.name));
  return {
    rows,
    ownerInternal,
    summary: inv.summary,
    safeguards: inv.safeguards,
    tcoScenarios: rawScenarios,
    tcoScenarioSource,
    counts: {
      unique_configurations: inv.summary.unique_configurations,
      distinct_manufacturers: inv.summary.distinct_manufacturers,
      configs_with_price: inv.summary.configs_with_price,
      configs_with_power: inv.summary.configs_with_power,
      configs_with_battery: inv.summary.configs_with_battery,
      configs_with_at_own_weight: inv.summary.configs_with_at_own_weight,
      family_gaps: inv.summary.first100_families_without_configs,
      first100_families_total: inv.summary.first100_families_total,
      first100_families_with_configs: inv.summary.first100_families_with_configs,
      motor_atlas_correction_applications: inv.summary.motor_atlas_correction_applications,
      average_completeness_score: inv.summary.average_completeness_score,
      nexus_eligible_issues: inv.summary.nexus_eligible_issues,
      sqlite_table_counts: inv.summary.sqlite_table_counts,
      segments: tcoMatrix?.counts_by_segment ?? null,
      tco_tiers: tcoMatrix?.counts_by_tier ?? null,
      tco_ready_count: configs.filter(r => r.tcoReady).length,
      tco_scenario_count: rawScenarios.length,
      tco_scenario_markets: tcoScenarioMarkets,
      tco_near_ready_count: nearReadyById.size,
    },
  };
}

const IDENTIFIER_FIELD_SET = new Set(["AT Natcode", "DE HSN/TSN", "DE KBA Commercial Model (TSN only)", "CH Typengenehmigung", "EU Type Approval"]);
const IDENTIFIER_CODE_TOKEN_RE = /^(?:\d{5,6}|\d{1,4}\/[a-z0-9]{1,4}|[1-9][a-z]{2}[a-z0-9]{3}|[a-z]{3}\d{3}|e\d+\*[^\s]+)$/i;

export const CATALOGUE_SORT_KEYS = Object.freeze(["default", "price_asc", "power_desc", "completeness_desc"]);

// Stable sort with missing values always last: a null price/power/completeness
// is never coerced to 0, so unpriced records cannot masquerade as the cheapest.
export function sortRows(rows, sortKey = "default") {
  const list = Array.isArray(rows) ? [...rows] : [];
  const key = CATALOGUE_SORT_KEYS.includes(sortKey) ? sortKey : "default";
  if (key === "default") return list;
  const value = row => {
    const raw = key === "price_asc" ? row?.price : key === "power_desc" ? row?.power : row?.completeness;
    return typeof raw === "number" && Number.isFinite(raw) ? raw : null;
  };
  const dir = key === "price_asc" ? 1 : -1;
  return list.sort((a, b) => {
    const av = value(a), bv = value(b);
    if (av === null || bv === null) return av === bv ? 0 : av === null ? 1 : -1;
    return (av - bv) * dir;
  });
}

export function filterRows(rows, query = "", make = "", category = "", segment = "", tcoFilter = "", powertrain = "") {
  const tokens = query.toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
  return rows.filter(row => {
    if ((make && row.make !== make) || (category && row.category !== category)) return false;
    if (segment && row.segment !== segment) return false;
    if (powertrain && row.powertrain !== powertrain) return false;
    if (tcoFilter === "scenario" && !row.tcoScenario) return false;
    if (tcoFilter === "ready" && row.tcoReady !== true) return false;
    if (tcoFilter === "near-ready" && !row.tcoNearReady) return false;
    if (tcoFilter === "missing" && (row.tcoReady || row.segment !== "European commercial")) return false;
    // Fail-closed: only explicitly TCO-ready rows leave the research pool;
    // held, quarantined, gap and unflagged records are never inflated.
    if (tcoFilter === "research" && row.tcoReady === true) return false;
    if (!tokens.length) return true;
    const codes = row.identifierCodes ?? [];
    const freeText = `${row.id} ${row.name} ${row.make} ${row.model} ${row.status} ${row.fields.filter(pair => !IDENTIFIER_FIELD_SET.has(pair[0])).map(pair => pair[1]).join(" ")}`.toLocaleLowerCase();
    return tokens.every(token => {
      if (IDENTIFIER_CODE_TOKEN_RE.test(token)) {
        return codes.includes(token);
      }
      return codes.includes(token) || freeText.includes(token);
    });
  });
}

export function lookupExactNationalCode(query, root = ROOT, ownerInternal = false) {
  const q = clean(query);
  const tsnMatch = /^tsn:([a-z0-9]{3})$/i.exec(q);
  if (!q || (!IDENTIFIER_CODE_TOKEN_RE.test(q) && !tsnMatch)) {
    return { matchedConfigIds: [], unmatchedRows: [] };
  }
  const dbPath = path.join(root, "data/inventory/carautopsy.db");
  if (!existsSync(dbPath)) {
    return { matchedConfigIds: [], unmatchedRows: [] };
  }
  const variants = tsnMatch
    ? [tsnMatch[1].toUpperCase()]
    : [...new Set([q, q.toUpperCase(), q.toLowerCase()])];
  const systemFilter = tsnMatch ? "o.system = 'DE_KBA_HHN_PARTIAL' AND " : "";
  const db = new DatabaseSync(dbPath, { readOnly: true });
  try {
    const placeholders = variants.map(() => "?").join(",");
    const rows = db.prepare(`
      SELECT o.observation_id, o.country, o.system, o.raw_code, o.code_parts_json,
             o.status, o.make, o.model, o.variant, o.model_year, o.rights_status,
             o.public_export_allowed, o.identity_match_status, o.evidence_note,
             o.source_id, o.source_url, l.config_id, l.match_status AS link_match_status
      FROM identifier_observations o
      LEFT JOIN configuration_identifier_links l ON l.observation_id = o.observation_id
      WHERE ${systemFilter}o.raw_code IN (${placeholders})
    `).all(...variants);

    const matchedConfigIds = new Set();
    const unmatchedByObs = new Map();
    for (const r of rows) {
      const rights = clean(r.rights_status);
      if (!ownerInternal && (r.public_export_allowed !== 1 || rights === null || !PUBLIC_EXPORT_RIGHTS_ALLOWLIST.has(rights))) continue;
      if (r.config_id) {
        matchedConfigIds.add(r.config_id);
      } else if (!unmatchedByObs.has(r.observation_id)) {
        unmatchedByObs.set(r.observation_id, {
          id: `unmatched:${r.observation_id}`,
          make: safeMake(r.make),
          model: clean(r.model) ?? "Unmatched code",
          name: `${r.raw_code} — ${combine(r.make, r.model, r.variant) || "Unknown model/class"}`,
          category: "Unmatched national code (staged observation)",
          segment: "Unmatched national code",
          powertrain: clean(r.powertrain) ?? "",
          completeness: 0,
          status: `${r.system} · ${r.identity_match_status} · ${r.rights_status ?? "Rights unverified"}`,
          identifierCodes: [String(r.raw_code).toLocaleLowerCase()],
          fields: details(
            field("Raw code", r.raw_code),
            field("System", r.system),
            field("Country", r.country),
            field("Status", r.status),
            field("Identity match status", r.identity_match_status),
            field("Rights status", r.rights_status ?? "UNSPECIFIED"),
            field("Notes", r.evidence_note)
          ),
          auditFields: details(
            field("Source ID", r.source_id),
            field("Source URL", r.source_url)
          ),
        });
      }
    }
    return {
      matchedConfigIds: [...matchedConfigIds],
      unmatchedRows: [...unmatchedByObs.values()],
    };
  } finally {
    db.close();
  }
}
