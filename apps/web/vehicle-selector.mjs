// Browser-safe 5-step cascading vehicle selector helpers (Brand -> Model -> Year -> Type -> Engine)
// with production-span matching (productionFrom..productionTo), sale status (ACTIVE_NEW vs DISCONTINUED),
// and New vs Used/Historical selection modes. Zero Node-only imports.

export const CURRENT_MODEL_YEAR = 2026;
export const SALE_STATUS = Object.freeze({
  ACTIVE_NEW: "ACTIVE_NEW",
  DISCONTINUED: "DISCONTINUED",
});

const DISCONTINUED_MARKERS = [
  "pre-highland",
  "pre-juniper",
  "historical",
  "original",
  "facelift-2016",
  "2023-2024",
  "2025 historical",
];

export const POPULAR_MAKES = Object.freeze([
  "Volkswagen",
  "BMW",
  "Audi",
  "Mercedes-Benz",
  "Skoda",
  "Tesla",
  "Renault",
  "Hyundai",
  "Kia",
  "Toyota",
  "Ford",
  "BYD",
  "Peugeot",
  "Opel",
]);

export const YEAR_UNSPECIFIED = "__UNSPECIFIED__";
export const TYPE_ALL = "__ALL__";

const cleanStr = value => (typeof value === "string" && value.trim() ? value.trim() : null);

const normalizeYear = value => {
  if (typeof value === "number" && Number.isInteger(value) && value >= 1980 && value <= 2035) return value;
  if (typeof value === "string" && /^\d{4}$/.test(value.trim())) {
    const n = Number.parseInt(value.trim(), 10);
    return n >= 1980 && n <= 2035 ? n : null;
  }
  return null;
};

const MAKE_ALIASES = Object.freeze({
  vw: "Volkswagen",
  volkswagen: "Volkswagen",
  skoda: "Skoda",
  "škoda": "Skoda",
  bmw: "BMW",
  audi: "Audi",
  mercedes: "Mercedes-Benz",
  "mercedes-benz": "Mercedes-Benz",
  tesla: "Tesla",
  renault: "Renault",
  hyundai: "Hyundai",
  kia: "Kia",
  toyota: "Toyota",
  ford: "Ford",
  byd: "BYD",
  peugeot: "Peugeot",
  opel: "Opel",
  xpeng: "XPeng",
  cupra: "Cupra",
  citroen: "Citroen",
  "citroën": "Citroen",
  smart: "smart",
  omoda: "OMODA",
  jaecoo: "JAECOO",
  exeed: "EXEED",
});

export function normalizeMake(make) {
  const s = cleanStr(make);
  if (!s) return null;
  return MAKE_ALIASES[s.toLowerCase()] ?? s;
}

const titleToken = value => {
  const s = cleanStr(value);
  if (!s) return null;
  return s
    .replace(/_/g, " ")
    .replace(/\b\w/g, ch => ch.toUpperCase());
};

const extractPriceMeta = (fields, offers) => {
  let priceYear = null;
  let hasHistoricalBasis = false;
  let hasNonHistoricalBasis = false;

  for (const [k, v] of Array.isArray(fields) ? fields : []) {
    if (typeof k === "string" && k.startsWith("Price (") && typeof v === "string") {
      if (/historical/i.test(v)) hasHistoricalBasis = true;
      else hasNonHistoricalBasis = true;
      const m = v.match(/\b(20\d{2})\b/);
      if (m) {
        const y = Number.parseInt(m[1], 10);
        if (y >= 2010 && y <= 2035 && (priceYear === null || y > priceYear)) priceYear = y;
      }
    }
  }

  for (const o of Array.isArray(offers) ? offers : []) {
    if (!o || typeof o !== "object") continue;
    const basis = String(o.price_basis ?? "");
    if (/historical/i.test(basis)) hasHistoricalBasis = true;
    else if (o.list_price_minor > 0 || o.price_value > 0) hasNonHistoricalBasis = true;
    const m = String(o.price_date ?? "").match(/\b(20\d{2})\b/);
    if (m) {
      const y = Number.parseInt(m[1], 10);
      if (y >= 2010 && y <= 2035 && (priceYear === null || y > priceYear)) priceYear = y;
    }
  }

  return { priceYear, onlyHistoricalPrice: hasHistoricalBasis && !hasNonHistoricalBasis };
};

const deriveSaleStatus = ({ id, generation, segment, productionFrom, productionToExplicit, onlyHistoricalPrice, priceYear }) => {
  const hay = `${id ?? ""} ${generation ?? ""}`.toLowerCase();
  const hasMarker = DISCONTINUED_MARKERS.some(m => hay.includes(m));
  const isHistoricalSegment = segment === "Historical research";
  const agedOut =
    productionFrom !== null &&
    productionFrom <= 2022 &&
    priceYear !== null &&
    priceYear < CURRENT_MODEL_YEAR - 1;

  if (isHistoricalSegment || hasMarker || onlyHistoricalPrice || agedOut) {
    const endYear = productionToExplicit ?? (productionFrom !== null ? Math.min(productionFrom, 2024) : 2024);
    return { saleStatus: SALE_STATUS.DISCONTINUED, productionTo: endYear };
  }
  return { saleStatus: SALE_STATUS.ACTIVE_NEW, productionTo: productionToExplicit };
};

const formatSpanLabel = (productionFrom, productionTo, saleStatus) => {
  if (saleStatus === SALE_STATUS.DISCONTINUED) {
    if (productionFrom && productionTo && productionFrom !== productionTo) {
      return `${productionFrom}–${productionTo} (discontinued)`;
    }
    return productionFrom ? `${productionFrom} (discontinued)` : "Discontinued";
  }
  return productionFrom ? `${productionFrom}–present` : "Active model";
};

/**
 * Extracts a normalized 5-step selector record with production span and sale status from either:
 * - a `ledger-data.mjs` row, OR
 * - an `/engine/vehicles` canonical summary item.
 */
export function buildSelectorRecord(source) {
  if (!source || typeof source !== "object") return null;

  // Canonical engine API shape
  if (typeof source.variant_id === "string" && source.variant_id.trim()) {
    const make = normalizeMake(source.make);
    const model = cleanStr(source.model);
    if (!make || !model) return null;
    const id = source.variant_id.trim();
    const productionFrom = normalizeYear(source.model_year_from ?? source.model_year ?? source.identity?.model_year_from);
    const productionToExplicit = normalizeYear(source.model_year_to ?? source.identity?.model_year_to);
    const rawBody = cleanStr(source.body_style ?? source.identity?.body_style);
    const bodyStyleKey = rawBody ? rawBody.toLowerCase().replace(/[\s-]+/g, "_") : null;
    const body = titleToken(rawBody);
    const gen = cleanStr(source.generation ?? source.identity?.generation);
    const typeLabel = body && gen ? `${body} (${gen})` : (body ?? gen ?? null);
    const powertrain = cleanStr(source.powertrain);
    const variant = cleanStr(source.variant_name ?? source.trim);
    const offers = Array.isArray(source.offers) ? source.offers : [];
    const { priceYear, onlyHistoricalPrice } = extractPriceMeta([], offers);
    const { saleStatus, productionTo } = deriveSaleStatus({
      id,
      generation: gen,
      segment: cleanStr(source.segment),
      productionFrom,
      productionToExplicit,
      onlyHistoricalPrice,
      priceYear,
    });
    const firstOffer = offers.find(o => o && typeof o === "object" && Number.isFinite(o.list_price_minor) && o.list_price_minor > 0) ?? offers[0] ?? null;
    const marketCode = cleanStr(firstOffer?.country ?? firstOffer?.market)?.toUpperCase() ?? "EU";
    const priceLabel = firstOffer && Number.isFinite(firstOffer.list_price_minor) && firstOffer.list_price_minor > 0
      ? `${marketCode} €${Math.round(firstOffer.list_price_minor / 100).toLocaleString("en-US")}`
      : null;
    const trimBase = variant || cleanStr(source.powertrain_name) || id;
    const engineParts = [
      trimBase,
      powertrain,
      priceLabel,
    ].filter(Boolean);
    return {
      id,
      make,
      model,
      year: productionFrom,
      productionFrom,
      productionTo,
      productionSpanLabel: formatSpanLabel(productionFrom, productionTo, saleStatus),
      saleStatus,
      priceYear,
      generation: gen,
      bodyStyleKey,
      trimKey: trimBase.toLowerCase().replace(/[^a-z0-9]+/g, ""),
      typeLabel,
      engineLabel: engineParts.join(" · "),
      powertrain: powertrain ?? "",
      priceLabel,
      canonical: true,
      tcoReady: source.accepted === true && source.quarantined !== true,
      markets: [...new Set(offers.filter(o => o && o.currency === "EUR" && (!o.country || !o.market || String(o.country).toUpperCase() === String(o.market).toUpperCase()) && ["AT","DE"].includes(String(o.country ?? o.market).toUpperCase()) && ((Number.isInteger(o.list_price_minor) && o.list_price_minor > 0) || (typeof o.purchase_price_excl_vat_eur === "number" && Number.isFinite(o.purchase_price_excl_vat_eur) && o.purchase_price_excl_vat_eur > 0))).map(o => String(o.country ?? o.market).toUpperCase()))],
      scenarioKeys: [],
      category: "Catalogue variant",
    };
  }

  // Consolidated ledger preview shape (`ledger-data.mjs`)
  const id = cleanStr(source.id);
  const make = normalizeMake(source.make);
  const model = cleanStr(source.model);
  if (!id || !make || !model) return null;
  if (id.startsWith("gap:") || make === "Unidentified") return null;

  const fieldMap = new Map(Array.isArray(source.fields) ? source.fields : []);
  const productionFrom = normalizeYear(source.modelYear ?? fieldMap.get("Model year"));
  const productionToExplicit = normalizeYear(source.modelYearTo);
  const rawBody = cleanStr(source.bodyStyle ?? fieldMap.get("Body style"));
  const bodyStyleKey = rawBody ? rawBody.toLowerCase().replace(/[\s-]+/g, "_") : null;
  const body = titleToken(rawBody);
  const gen = cleanStr(source.generation ?? fieldMap.get("Generation"));
  const segment = cleanStr(source.segment ?? fieldMap.get("Market segment"));
  const typeLabel = body && gen ? `${body} (${gen})` : (body ?? gen ?? null);
  const powertrain = cleanStr(source.powertrain ?? fieldMap.get("Powertrain")) ?? "";
  const { priceYear, onlyHistoricalPrice } = extractPriceMeta(source.fields, []);
  const { saleStatus, productionTo } = deriveSaleStatus({
    id,
    generation: gen,
    segment,
    productionFrom,
    productionToExplicit,
    onlyHistoricalPrice,
    priceYear,
  });

  const namePrefix = `${make} ${model}`.toLowerCase();
  const fullName = cleanStr(source.name) ?? "";
  let engineBase = fullName.toLowerCase().startsWith(namePrefix)
    ? cleanStr(fullName.slice(namePrefix.length))
    : fullName;
  if (engineBase) {
    engineBase = engineBase.replace(/^[-\s·:]+/, "").trim() || fullName;
  } else {
    engineBase = powertrain || "Standard configuration";
  }

  // Normalized key stripped of parenthetical generation and punctuation for shadow dedupe.
  const trimBaseClean = engineBase
    .replace(/\([^)]*\)/g, " ")
    .replace(/\b20\d{2}\b/g, " ")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "");

  const power = typeof source.power === "number" && Number.isFinite(source.power) && source.power > 0
    ? `${source.power} kW`
    : null;
  const priceLabel = typeof source.price === "number" && Number.isFinite(source.price) && source.price > 0
    ? `€${Math.round(source.price).toLocaleString("en-US")}`
    : null;

  const scenarioKeys = Array.isArray(source.tcoScenarios)
    ? source.tcoScenarios
        .filter(sc => sc && sc.config_id && sc.market)
        .map(sc => `${sc.config_id}::${String(sc.market).trim().toUpperCase()}`)
    : [];

  const spanTag = saleStatus === SALE_STATUS.DISCONTINUED && productionFrom ? `[${productionFrom} disc.]` : null;
  const engineParts = [
    engineBase,
    power && !engineBase.includes(power) ? power : null,
    powertrain && !engineBase.toLowerCase().includes(powertrain.toLowerCase()) ? powertrain : null,
    priceLabel,
    scenarioKeys.length ? `[TCO: ${source.tcoScenarios.map(s => s.market).join("/")}]` : (source.tcoReady ? "[TCO Ready]" : spanTag),
  ].filter(Boolean);

  return {
    id,
    make,
    model,
    year: productionFrom,
    productionFrom,
    productionTo,
    productionSpanLabel: formatSpanLabel(productionFrom, productionTo, saleStatus),
    saleStatus,
    priceYear,
    generation: gen,
    bodyStyleKey,
    trimKey: trimBaseClean,
    typeLabel,
    engineLabel: engineParts.join(" · "),
    powertrain,
    priceLabel,
    tcoReady: Boolean(source.tcoReady),
    scenarioKeys,
    category: cleanStr(source.category) ?? "Vehicle configuration",
  };
}

const richnessScore = rec =>
  (rec.tcoReady ? 1000 : 0) +
  (rec.scenarioKeys?.length ? 200 : 0) +
  (rec.priceLabel ? 100 : 0) +
  (rec.priceYear && rec.priceYear >= 2025 ? 30 : 0) +
  (rec.productionFrom !== null ? 10 : 0) +
  (rec.typeLabel ? 5 : 0);

/**
 * Builds the selector index and suppresses unpriced shadow duplicates that share
 * `(make, model, generation, trimKey, saleStatus)` with a richer priced/TCO-ready entry.
 */
export function buildSelectorIndex(rows) {
  const parsed = [];
  for (const row of Array.isArray(rows) ? rows : []) {
    const rec = buildSelectorRecord(row);
    if (rec) parsed.push(rec);
  }

  const bestBySig = new Map();
  for (const rec of parsed) {
    if (!rec.trimKey) continue;
    const genKey = (rec.generation ?? "").toLowerCase().replace(/[^a-z0-9]+/g, "");
    const sig = `${rec.make}::${rec.model}::${genKey}::${rec.trimKey}::${rec.saleStatus}`;
    const existing = bestBySig.get(sig);
    if (!existing || richnessScore(rec) > richnessScore(existing)) {
      bestBySig.set(sig, rec);
    }
  }

  return parsed.filter(rec => {
    if (!rec.trimKey) return true;
    const genKey = (rec.generation ?? "").toLowerCase().replace(/[^a-z0-9]+/g, "");
    const sig = `${rec.make}::${rec.model}::${genKey}::${rec.trimKey}::${rec.saleStatus}`;
    const winner = bestBySig.get(sig);
    if (!winner || winner.id === rec.id) return true;
    // Drop the loser only when it adds neither TCO readiness nor a distinct price.
    return Boolean(rec.tcoReady || (rec.priceLabel && winner.productionFrom === rec.productionFrom && winner.id !== rec.id));
  });
}

// Discovery and engine acceptance are separate concerns. Never replace the
// consolidated ledger with the smaller engine catalogue or join by trim name.
// Commercial labels never encode internal record type or duplicate year.
export function commercialVersionLabel(value, generation) {
  let label = cleanStr(value) || "Version unspecified";
  if (generation) {
    const prefix = "(" + generation + ")";
    if (label.startsWith(prefix)) label = label.slice(prefix.length).trim();
  }
  return label.replace(/\bMY\s*20\d{2}\b/gi,"")
    .replace(/\b(?:Hinterradantrieb|Heckantrieb|rear[-\s]+wheel[-\s]+drive|RWD)\b/gi,"RWD")
    .replace(/\b(?:Allradantrieb|all[-\s]+wheel[-\s]+drive|AWD)\b/gi,"AWD")
    .replace(/\b(?:Frontantrieb|Vorderradantrieb|front[-\s]+wheel[-\s]+drive|FWD)\b/gi,"FWD")
    .replace(/\s+/g," ").trim() || "Version unspecified";
}
export function buildDiscoverySelectorIndex(ledgerRows, engineRows) {
  const engines = new Map(), claimed = new Set(), result = [];
  for (const raw of Array.isArray(engineRows) ? engineRows : []) {
    const row = buildSelectorRecord(raw);
    if (row?.canonical === true) engines.set(row.id, {raw,row});
  }
  const key = value => String(value ?? "").trim().toLowerCase();
  for (const raw of Array.isArray(ledgerRows) ? ledgerRows : []) {
    const row = buildSelectorRecord(raw);
    if (!row) continue;
    const prefix = row.make + " " + row.model;
    const fallback = String(raw.name ?? "").startsWith(prefix) ? String(raw.name).slice(prefix.length).trim() : raw.name;
    const label = commercialVersionLabel(raw.variant || fallback, row.generation);
    for (const id of raw.catalogueSourceIds ?? []) { if (engines.has(id)) claimed.add(id); }
    const candidates = [...new Set(raw.engineCandidateIds ?? [])].map(id=>engines.get(id)).filter(Boolean);
    const exact = candidates.length === 1 ? candidates[0] : null;
    // Catalogue provenance plus matching explicit identity dimensions. Missing
    // year or generation is not treated as an exact match.
    const mapped = exact && raw.identityStatus === "RESOLVED_CONFIGURATION" &&
      row.productionFrom !== null && row.productionFrom === exact.row.productionFrom &&
      row.generation && key(row.generation) === key(exact.row.generation) &&
      key(row.make) === key(exact.row.make) && key(row.model) === key(exact.row.model) &&
      key(row.powertrain) === key(exact.row.powertrain) &&
      row.bodyStyleKey && row.bodyStyleKey === exact.row.bodyStyleKey;
    if (mapped) claimed.add(exact.row.id);
    result.push({...row, ledgerId:row.id, engineId:mapped ? exact.row.id : null,
      engineLabel:label, priceLabel:null, offerYears:raw.offerYears ?? [], yearEvidenceOnly:true, productionTo:normalizeYear(raw.modelYearTo), canonical:Boolean(mapped),
      tcoReady:Boolean(mapped && exact.row.tcoReady), markets:mapped ? exact.row.markets : [],
      scenarioKeys:[], identityStatus:raw.identityStatus ?? "UNKNOWN"});
  }
  // An engine-only row remains discoverable; do not infer a ledger match.
  for (const {raw,row} of engines.values()) {
    if (claimed.has(row.id)) continue;
    result.push({...row,id:result.some(r=>r.id===row.id) ? "engine:"+row.id : row.id,
      ledgerId:null, engineId:row.id, engineLabel:commercialVersionLabel(raw.variant_name ?? raw.trim, row.generation)});
  }
  return result;
}

// Group display aliases without selecting a financial identity by label.
// A group with multiple candidates requires explicit disambiguation.
// Suppress incomplete discovery shadows only within the already filtered
// make/model/year/generation context. Never transfer specs, prices, rights,
// national identifiers or engine acceptance between records.
export function suppressMissingBodyShadows(records) {
  const rows = Array.isArray(records) ? records : [];
  const norm = value => String(value ?? "").trim().toLowerCase().replace(/\s+/g," ");
  const key = row => JSON.stringify([row.make,row.model,row.generation,row.powertrain,commercialVersionLabel(row.engineLabel,row.generation)].map(norm));
  const documented = new Set(rows.filter(r => r.bodyStyleKey && norm(r.engineLabel) && r.generation).map(key));
  return rows.filter(r => r.bodyStyleKey || r.canonical === true || !r.generation || !norm(r.engineLabel) || !documented.has(key(r)));
}

export function groupCommercialVersions(records) {
  const groups = new Map();
  for (const row of records) {
    const label = commercialVersionLabel(row.engineLabel, row.generation);
    const key = label.toLowerCase().replace(/\s+/g," ").trim();
    if (!groups.has(key)) groups.set(key,{label,records:[]});
    groups.get(key).records.push(row);
  }
  return [...groups.values()].sort((a,b)=>a.label.localeCompare(b.label));
}

function filterByMode(records, mode = "all") {
  const list = Array.isArray(records) ? records : [];
  if (mode === "new") {
    return list.filter(rec => rec?.saleStatus === SALE_STATUS.ACTIVE_NEW);
  }
  return list;
}

export function getMakeOptions(records, mode = "all") {
  const present = new Set();
  for (const rec of filterByMode(records, mode)) {
    if (rec?.make) present.add(rec.make);
  }
  const popular = POPULAR_MAKES.filter(m => present.has(m));
  const all = [...present].sort((a, b) => a.localeCompare(b));
  return { popular, all };
}

export function getModelOptions(records, make, mode = "all") {
  const target = normalizeMake(make);
  if (!target) return [];
  const models = new Set();
  for (const rec of filterByMode(records, mode)) {
    if (rec?.make === target && rec?.model) models.add(rec.model);
  }
  return [...models].sort((a, b) => a.localeCompare(b));
}

function spanYearsForRecord(rec) {
  if (rec.productionFrom === null) return rec.offerYears ?? [];
  if (rec.yearEvidenceOnly && rec.productionTo === null) return [...new Set([rec.productionFrom,...(rec.offerYears ?? [])])];
  const end = rec.productionTo !== null ? Math.min(rec.productionTo, CURRENT_MODEL_YEAR + 1) : CURRENT_MODEL_YEAR;
  if (end < rec.productionFrom) return [rec.productionFrom];
  const years = [];
  for (let y = rec.productionFrom; y <= end; y += 1) years.push(y);
  return years;
}

function matchesYear(rec, yearToken) {
  if (!yearToken) return false;
  if (yearToken === YEAR_UNSPECIFIED) return rec.yearEvidenceOnly ? rec.productionFrom === null : true;
  const yr = normalizeYear(yearToken);
  if (yr === null) return false;
  if (rec.offerYears?.includes(yr)) return true;
  if (rec.productionFrom === null) return false;
  if (rec.yearEvidenceOnly && rec.productionTo === null) return yr === rec.productionFrom;
  const end = rec.productionTo !== null ? rec.productionTo : CURRENT_MODEL_YEAR;
  return yr >= rec.productionFrom && yr <= Math.max(rec.productionFrom, end);
}

export function getYearOptions(records, make, model, mode = "new") {
  const targetMake = normalizeMake(make);
  const targetModel = cleanStr(model);
  if (!targetMake || !targetModel) return { years: [], hasUnspecified: false };
  const years = new Set();
  let hasUnspecified = false;
  for (const rec of filterByMode(records, mode)) {
    if (rec?.make === targetMake && rec?.model === targetModel) {
      const span = spanYearsForRecord(rec);
      if (span.length) {
        for (const y of span) years.add(y);
      } else {
        hasUnspecified = true;
      }
    }
  }
  return {
    years: [...years].sort((a, b) => b - a),
    hasUnspecified,
  };
}

// Discovery years and exact technical applicability are separate. A bounded
// gap between dated records of the same generation can be searched, but cannot
// authorize a calculation or imply that adjacent variants are identical.
export function getDiscoveryYearOptions(records, make, model, mode = "new") {
  const base = getYearOptions(records, make, model, mode);
  const known = new Set(base.years);
  const gaps = new Set();
  if (mode === "used") {
    const groups = new Map();
    for (const r of filterByMode(records, mode)) {
      if (r.make !== normalizeMake(make) || r.model !== cleanStr(model) || !r.generation) continue;
      const year = normalizeYear(r.productionFrom);
      if (year === null) continue;
      if (!groups.has(r.generation)) groups.set(r.generation, []);
      groups.get(r.generation).push(year);
    }
    for (const years of groups.values()) {
      for (let y = Math.min(...years); y <= Math.max(...years); y++) {
        if (!known.has(y)) gaps.add(y);
      }
    }
  }
  const years = [...new Set([...known, ...gaps])].sort((a,b)=>b-a);
  return {years, gapYears:[...gaps].sort((a,b)=>b-a), hasUnspecified:base.hasUnspecified && years.length===0};
}

export function getTypeOptions(records, make, model, yearToken, mode = "new") {
  const targetMake = normalizeMake(make);
  const targetModel = cleanStr(model);
  if (!targetMake || !targetModel || !yearToken) return { types: [], options: [], hasAllFallback: false };
  const optionMap = new Map();
  let untypedCount = 0;
  let matchingCount = 0;
  for (const rec of filterByMode(records, mode)) {
    if (rec?.make === targetMake && rec?.model === targetModel && matchesYear(rec, yearToken)) {
      matchingCount += 1;
      if (rec.typeLabel) {
        if (!optionMap.has(rec.typeLabel)) {
          optionMap.set(rec.typeLabel, {
            value: rec.typeLabel,
            bodyStyleKey: rec.bodyStyleKey ?? null,
            generation: rec.generation ?? null,
          });
        }
      } else {
        untypedCount += 1;
      }
    }
  }
  const types = [...optionMap.keys()].sort((a, b) => a.localeCompare(b));
  const options = types.map(k => optionMap.get(k));
  return {
    types,
    options,
    hasAllFallback: matchingCount > 0 && (untypedCount > 0 || (yearToken === YEAR_UNSPECIFIED && types.length > 1)),
  };
}

export function getEngineOptions(records, make, model, yearToken, typeToken, mode = "new") {
  const targetMake = normalizeMake(make);
  const targetModel = cleanStr(model);
  if (!targetMake || !targetModel || !yearToken || !typeToken) return [];
  const matches = [];
  for (const rec of filterByMode(records, mode)) {
    if (rec?.make !== targetMake || rec?.model !== targetModel) continue;
    if (!matchesYear(rec, yearToken)) continue;
    if (typeToken !== TYPE_ALL && rec.typeLabel !== typeToken) continue;
    matches.push(rec);
  }
  return matches.sort((a, b) => {
    const tcoDiff = Number(b.tcoReady) - Number(a.tcoReady);
    if (tcoDiff !== 0) return tcoDiff;
    const priceDiff = Number(Boolean(b.priceLabel)) - Number(Boolean(a.priceLabel));
    if (priceDiff !== 0) return priceDiff;
    return a.engineLabel.localeCompare(b.engineLabel);
  });
}

/** Generation discovery only. Adjacent-year observations are not exact-year
 * specifications and must never carry an engine or ledger handoff identity. */
export function getHistoricalDiscoveryOptions(records, make, model, yearToken, mode = "new") {
  const exact = getEngineOptions(records, make, model, yearToken, TYPE_ALL, mode);
  if (exact.length || mode !== "used") return exact;
  const year = normalizeYear(yearToken);
  if (year === null) return [];
  const groups = new Map();
  for (const row of filterByMode(records, mode)) {
    if (row.make !== normalizeMake(make) || row.model !== cleanStr(model) ||
        !row.generation || normalizeYear(row.productionFrom) === null) continue;
    if (!groups.has(row.generation)) groups.set(row.generation, []);
    groups.get(row.generation).push(row);
  }
  const references = [];
  for (const rows of groups.values()) {
    if (!rows.some(r => r.productionFrom < year) || !rows.some(r => r.productionFrom > year)) continue;
    // Keep only commercial labels and observed body types, never technical inputs.
    for (const row of rows) {
      references.push({
        id: "reference:" + year + ":" + row.id, make: row.make, model: row.model,
        generation: row.generation, bodyStyleKey: row.bodyStyleKey,
        powertrain: row.powertrain, engineLabel: commercialVersionLabel(row.engineLabel, row.generation),
        discoveryOnly: true, canonical: false, tcoReady: false, markets: [],
        offerYears: [], engineId: null, ledgerId: null, priceLabel: null
      });
    }
  }
  return references;
}
