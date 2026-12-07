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
  return params;
}
