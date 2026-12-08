import { kwhFromWh, kmFromMetres, kwFromWatts, powertrainLabel } from "./format.ts";

export type InventoryCounts = {
  catalogVariants: number | null;
  calculationReady: number | null;
  rejected: number | null;
  familiesObserved: number | null;
  familiesResearched: number | null;
  familiesVerified: number | null;
  familiesTcoReady: number | null;
};

function finite(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function record(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

// Coverage counts are deliberately never aggregated into one ambiguous
// vehicle number: canonical catalogue variants, calculation-ready
// configurations and FIRST100 research families are different populations.
export function summarizeCoverage(coverage: unknown): InventoryCounts {
  const cov = record(coverage);
  const research = cov ? record(cov.research_coverage) : null;
  return {
    catalogVariants: cov ? finite(cov.catalog_variant_count) : null,
    calculationReady: cov ? finite(cov.accepted_count) : null,
    rejected: cov ? finite(cov.rejected_count) : null,
    familiesObserved: research ? finite(research.distinct_families_observed) : null,
    familiesResearched: research ? finite(research.families_researched) : null,
    familiesVerified: research ? finite(research.families_verified) : null,
    familiesTcoReady: research ? finite(research.families_tco_ready) : null,
  };
}

export type VehicleCard = {
  variant_id: string;
  make: string;
  model: string;
  variant_name: string;
  powertrain: string;
  body_style: string;
  price_label: string | null;
};

function offerPriceLabel(offer: Record<string, unknown>): string | null {
  const minor = finite(offer.list_price_minor);
  if (minor !== null && minor > 0) {
    return new Intl.NumberFormat("de-AT", {
      style: "currency",
      currency: "EUR",
      minimumFractionDigits: 0,
      maximumFractionDigits: 0,
    }).format(minor / 100);
  }
  const net = finite(offer.purchase_price_excl_vat_eur);
  if (net !== null && net > 0) {
    return `${new Intl.NumberFormat("de-AT", { maximumFractionDigits: 0 }).format(net)} EUR net`;
  }
  return null;
}

// Builds a customer-facing card from an engine vehicle detail payload
// ({ record, adapter }). Returns null when no usable identity is present;
// research-only records keep their real identity, never a fabricated one.
export function cardFromDetail(payload: unknown): VehicleCard | null {
  const data = record(payload);
  const rec = data ? record(data.record) : null;
  if (!rec) return null;
  const identity = record(rec.identity);
  if (!identity) return null;
  const variantId = typeof rec.variant_id === "string" ? rec.variant_id : "";
  if (!variantId) return null;
  const make = typeof identity.make === "string" ? identity.make : "";
  const model = typeof identity.model === "string" ? identity.model : "";
  // A record without a real manufacturer/model identity must not become a
  // card with fabricated "UNKNOWN UNKNOWN" branding.
  if (!make && !model) return null;
  const offers = Array.isArray(rec.offers) ? rec.offers : [];
  const firstOffer = offers.length > 0 ? record(offers[0]) : null;
  return {
    variant_id: variantId,
    make: make || "UNKNOWN",
    model: model || "UNKNOWN",
    variant_name: typeof identity.variant_name === "string" ? identity.variant_name : "",
    powertrain: typeof identity.powertrain === "string" ? identity.powertrain : "UNKNOWN",
    body_style: typeof identity.body_style === "string" ? identity.body_style : "UNKNOWN",
    price_label: firstOffer ? offerPriceLabel(firstOffer) : null,
  };
}

export type ReadinessTone = "ready" | "research" | "held";

export type ReadinessBadge = { label: string; tone: ReadinessTone };

const READY_MARKETS = ["AT", "DE"] as const;

function readyMarketsOf(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  const markets = value
    .map((entry) => (typeof entry === "string" ? entry.trim().toUpperCase() : ""))
    .filter((entry): entry is (typeof READY_MARKETS)[number] =>
      (READY_MARKETS as readonly string[]).includes(entry),
    );
  return [...new Set(markets)];
}

// Readiness is never inflated: held (quarantined) and unaccepted records are
// always research-only, and per-market "TCO Ready" labels appear only when
// the payload carries explicit ready markets. Without them an accepted
// record stays "Calculation-ready" — the engine-verified population, which
// is deliberately distinct from evidence-gated TCO-ready research families.
export function tcoReadinessBadge(item: {
  accepted?: boolean;
  quarantined?: boolean;
  tco_ready_markets?: unknown;
}): ReadinessBadge {
  if (item.quarantined) return { label: "Quarantined", tone: "held" };
  if (!item.accepted) return { label: "Research Only", tone: "research" };
  const markets = readyMarketsOf(item.tco_ready_markets);
  if (markets.includes("AT") && markets.includes("DE")) return { label: "AT + DE TCO Ready", tone: "ready" };
  if (markets.includes("AT")) return { label: "AT TCO Ready", tone: "ready" };
  if (markets.includes("DE")) return { label: "DE TCO Ready", tone: "ready" };
  return { label: "Calculation-ready", tone: "ready" };
}

export const TCO_READINESS_FILTERS = ["all", "ready", "research"] as const;

export type TcoReadinessFilter = (typeof TCO_READINESS_FILTERS)[number];

export function isTcoReadinessFilter(value: unknown): value is TcoReadinessFilter {
  return typeof value === "string" && (TCO_READINESS_FILTERS as readonly string[]).includes(value);
}

// Fail-closed readiness filter: only records that are explicitly accepted
// (boolean true) and not quarantined count as calculation-ready. Research
// only, quarantined, held and malformed records are never inflated into the
// ready population; an unrecognized filter value matches nothing.
export function filterByTcoReadiness<T extends { accepted?: boolean; quarantined?: boolean }>(
  items: T[],
  filter: TcoReadinessFilter,
): T[] {
  if (filter === "all") return [...items];
  const isReady = (item: T) => item.accepted === true && item.quarantined !== true;
  if (filter === "ready") return items.filter(isReady);
  if (filter === "research") return items.filter((item) => !isReady(item));
  return [];
}

function offerRecord(offer: unknown): Record<string, unknown> | null {
  return record(offer);
}

function offerCountry(offer: Record<string, unknown>): string {
  const raw = offer.country ?? offer.market;
  return typeof raw === "string" ? raw.trim().toUpperCase() : "";
}

// Explicit AT / DE price labels from country-tagged offers. Missing, zero or
// negative prices stay null so a card never renders €0 or an invented price.
export function marketPriceLabels(offers: unknown): { at: string | null; de: string | null } {
  const list = Array.isArray(offers) ? offers : [];
  const labels: { at: string | null; de: string | null } = { at: null, de: null };
  for (const entry of list) {
    const offer = offerRecord(entry);
    if (!offer) continue;
    const country = offerCountry(offer);
    if (country !== "AT" && country !== "DE") continue;
    const key = country === "AT" ? "at" : "de";
    if (labels[key] === null) labels[key] = offerPriceLabel(offer);
  }
  return labels;
}

// Historical first-offer price for payloads without country tags; null when
// no usable price exists, so callers can show "Price unavailable".
export function firstOfferPriceLabel(offers: unknown): string | null {
  const list = Array.isArray(offers) ? offers : [];
  const offer = list.length > 0 ? offerRecord(list[0]) : null;
  return offer ? offerPriceLabel(offer) : null;
}

export type SpecChip = { label: string; value: string };

// Compact spec strip from a full vehicle record. Every metric goes through
// the null-safe unit helpers; anything unavailable is omitted, never shown
// as zero or "Unavailable".
export function specStrip(payload: unknown): SpecChip[] {
  const rec = record(payload);
  if (!rec) return [];
  const chips: SpecChip[] = [];
  const identity = record(rec.identity);
  if (identity && typeof identity.powertrain === "string" && identity.powertrain) {
    chips.push({ label: "Powertrain", value: powertrainLabel(identity.powertrain) });
  }
  const energy = record(rec.energy);
  if (energy) {
    const battery = kwhFromWh(energy.battery_usable_wh ?? energy.battery_gross_wh);
    if (battery !== "Unavailable") chips.push({ label: "Battery", value: battery });
    const range = record(energy.range_m);
    const wltp = range ? kmFromMetres(range.wltp) : "Unavailable";
    if (wltp !== "Unavailable") chips.push({ label: "WLTP range", value: wltp });
  }
  const performance = record(rec.performance);
  if (performance) {
    const power = kwFromWatts(performance.power_w ?? performance.combustion_engine_power_w);
    if (power !== "Unavailable") chips.push({ label: "Power", value: power });
  }
  return chips;
}

// Typographic fallback for the photo frame; never fabricates an identity.
export function vehicleMonogram(make: unknown, model: unknown): string {
  const initial = (value: unknown) => {
    if (typeof value !== "string") return "";
    const word = value.trim().split(/\s+/)[0] ?? "";
    return word ? word.charAt(0).toUpperCase() : "";
  };
  const monogram = `${initial(make)}${initial(model)}`;
  return monogram || "—";
}

// A photo is only surfaced when a local web asset is explicitly linked and
// its licence has been reviewed; unverified media never reaches the card.
export function photoUrlFromDetail(payload: unknown): string | null {
  const rec = record(record(payload)?.record);
  const media = record(record(rec?.extensions)?.media);
  if (!media) return null;
  if (media.licence_status !== "REVIEWED") return null;
  const url = media.photo_url;
  if (typeof url !== "string" || !url.startsWith("/") || url.startsWith("//")) return null;
  return url;
}

export const CATALOGUE_SORTS = ["default", "price_asc", "power_desc", "completeness_desc"] as const;

export type CatalogueSort = (typeof CATALOGUE_SORTS)[number];

export function isCatalogueSort(value: unknown): value is CatalogueSort {
  return typeof value === "string" && (CATALOGUE_SORTS as readonly string[]).includes(value);
}

function sortPrice(item: { offers?: unknown }): number {
  const list = Array.isArray(item.offers) ? item.offers : [];
  for (const entry of list) {
    const offer = offerRecord(entry);
    if (!offer) continue;
    const minor = finite(offer.list_price_minor);
    if (minor !== null && minor > 0) return minor / 100;
    const net = finite(offer.purchase_price_excl_vat_eur);
    if (net !== null && net > 0) return net;
  }
  return Number.POSITIVE_INFINITY;
}

function sortPower(detail: unknown): number {
  const performance = record(record(record(detail)?.record)?.performance);
  const watts = performance ? finite(performance.power_w) : null;
  return watts !== null && watts > 0 ? watts : Number.NEGATIVE_INFINITY;
}

type SortableItem = {
  variant_id: string;
  accepted?: boolean;
  quarantined?: boolean;
  offers?: unknown;
  missing_mandatory_inputs?: unknown;
  unavailable_fields?: unknown;
};

function listLength(value: unknown): number {
  return Array.isArray(value) ? value.length : 0;
}

// Null-safe client ordering for the current catalogue page. Missing prices
// sort last in price_asc (never treated as €0), missing power sorts last in
// power_desc, and held records never lead completeness_desc. "default"
// preserves the engine's accepted-first order.
export function sortCatalogueItems<T extends SortableItem>(
  items: T[],
  sort: CatalogueSort,
  details?: Record<string, unknown>,
): T[] {
  const next = [...items];
  const byId = (a: T, b: T) => a.variant_id.localeCompare(b.variant_id);
  if (sort === "price_asc") {
    next.sort((a, b) => sortPrice(a) - sortPrice(b) || byId(a, b));
  } else if (sort === "power_desc") {
    next.sort((a, b) => sortPower(details?.[b.variant_id]) - sortPower(details?.[a.variant_id]) || byId(a, b));
  } else if (sort === "completeness_desc") {
    const completeness = (item: T) =>
      (item.quarantined ? 1 : 0) * 1_000_000
      + listLength(item.missing_mandatory_inputs) * 1_000
      + listLength(item.unavailable_fields);
    next.sort((a, b) => completeness(a) - completeness(b) || byId(a, b));
  }
  return next;
}

// Maps engine field paths to customer-readable labels so internal schema
// paths never appear on customer pages. Unknown paths fall back to a
// humanized last segment instead of the raw path.
const FIELD_LABELS: Record<string, string> = {
  "dimensions.own_weight_kg": "Curb weight",
  "dimensions.curb_mass_kg": "Curb weight",
  "dimensions.max_permissible_mass_kg": "Maximum permissible mass",
  "energy.consumption_wh_km.real_world": "Real-world consumption",
  "energy.consumption_wh_km.wltp_combined": "WLTP consumption",
  "emissions.co2_wltp_gpkm": "CO2 emissions",
  "extensions.fuel_consumption_l_100km.real_world": "Real-world fuel consumption",
  "extensions.fuel_consumption_l_100km.wltp_combined": "WLTP fuel consumption",
  "identity.powertrain": "Powertrain",
  "identity.vehicle_class": "Vehicle class",
  "identity.make": "Manufacturer",
  "identity.model": "Model",
  "identity.variant_name": "Variant name",
  "offers.0.purchase_price_excl_vat_eur": "Purchase price (net)",
  "offers.0.list_price_minor": "List price",
  "performance.combustion_engine_power_w": "Combustion power",
  "performance.electric_motor_continuous_power_w": "Continuous power",
  "performance.power_w": "Power",
  "registration.first_registration_date": "First registration",
  "provenance.confidence": "Evidence confidence",
  variant_id: "Vehicle identity",
};

export function humanizeFieldPath(path: string): string {
  const known = FIELD_LABELS[path];
  if (known) return known;
  const segments = path.split(".");
  const last = segments[segments.length - 1] || path;
  const cleaned = last.replace(/_/g, " ").trim();
  return cleaned ? cleaned.charAt(0).toUpperCase() + cleaned.slice(1) : "Field";
}

// Stable query builder for /catalogue deep links; omits empty values and
// only emits page for offsets beyond the first page.
export function buildCatalogueParams(values: {
  q?: string;
  make?: string;
  model?: string;
  year?: string;
  powertrain?: string;
  body_style?: string;
  page?: number;
  sort?: string;
  tcoReadiness?: string;
}): URLSearchParams {
  const params = new URLSearchParams();
  const clean = (value: string | undefined) => (value || "").trim();
  if (clean(values.q)) params.set("q", clean(values.q));
  if (clean(values.make)) params.set("make", clean(values.make));
  if (clean(values.model)) params.set("model", clean(values.model));
  if (clean(values.year)) params.set("year", clean(values.year));
  if (clean(values.powertrain)) params.set("powertrain", clean(values.powertrain));
  if (clean(values.body_style)) params.set("body_style", clean(values.body_style));
  if (typeof values.page === "number" && Number.isFinite(values.page) && values.page > 0) {
    params.set("page", String(values.page));
  }
  if (isCatalogueSort(values.sort) && values.sort !== "default") params.set("sort", values.sort);
  if (isTcoReadinessFilter(values.tcoReadiness) && values.tcoReadiness !== "all") {
    params.set("tcoReadiness", values.tcoReadiness);
  }
  return params;
}
