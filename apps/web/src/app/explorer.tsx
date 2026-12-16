"use client";

import { useEffect, useMemo, useState } from "react";
import { type CostLine, dueDates, lineClasses, type ProvenanceClass, totalEvidence } from "../lib/inspections";
import { BrandName } from "../components/BrandName";

export type Result = {
  variant_id: string;
  make: string | null;
  model: string | null;
  variant_name: string | null;
  powertrain: string;
  fuel_type?: string;
  production_year?: number | null;
  power_kw: number;
  co2_gkm: number | null;
  list_price_eur: number | null;
  nova_eur: number;
  motor_tax_monthly_eur: number;
  energy_5y_eur: number;
  maintenance_5y_eur: number;
  insurance_5y_eur: number;
  tyres_5y_eur: number;
  inspection_5y_eur: number;
  total_5y_eur: number;
  monthly_eur: number;
  data_confidence: string | null;
  // #209: optional so artifacts published before the schedule still parse (shown UNLABELLED).
  inspection_count?: number;
  inspection_due_dates?: string[];
  first_registration_date?: string;
  inspection_intervals_years?: number[];
  inspection_unit_cost_eur?: number;
  inspection_unit_cost_min_eur?: number | null;
  inspection_unit_cost_max_eur?: number | null;
  cost_provenance?: Record<string, string>;
  contains_unsourced?: boolean;
};

export type Payload = {
  results: Result[];
  summary: {
    variants: number;
    bev_avg_monthly_eur: number | null;
    ice_avg_monthly_eur: number | null;
  };
  envelope: Record<string, unknown>;
};

export type Baseline = {
  annualKm: number;
  years: number;
  electricity: number;
  petrol: number;
  diesel: number;
  tyreIntervalKm: number;
  tyreCost: number;
};

export type Assumption = {
  annualKm: number;
  years: number;
  electricity: number;
  petrol: number;
  diesel: number;
  purchaseDeltaPct: number;
  depreciationPctPerYear: number;
  usedCarAgeYears: number;
  usedCarKm: number;
  unexpectedMaintenanceEur: number;
};

type CountryConfig = { countries: Record<string, { status: string; statutory_rates: string }> };
type GenerationProfiles = { status: string; profiles: Record<string, unknown> };

const DEFAULT_ASSUMPTION: Assumption = {
  annualKm: 15000,
  years: 5,
  electricity: 0.35,
  petrol: 1.65,
  diesel: 1.55,
  purchaseDeltaPct: 0,
  depreciationPctPerYear: 0,
  usedCarAgeYears: 3,
  usedCarKm: 45000,
  unexpectedMaintenanceEur: 0,
};

const ASSUMPTION_BOUNDS: Record<keyof Assumption, [number, number]> = {
  annualKm: [1000, 100000], years: [1, 15], electricity: [0.01, 2],
  petrol: [0.1, 5], diesel: [0.1, 5], purchaseDeltaPct: [-90, 200],
  depreciationPctPerYear: [0, 50], usedCarAgeYears: [0, 30], usedCarKm: [0, 500000],
  unexpectedMaintenanceEur: [0, 50000],
};

function clampAssumptions(raw: Partial<Assumption>, fallback: Assumption): Assumption {
  const next = { ...fallback };
  for (const key of Object.keys(ASSUMPTION_BOUNDS) as (keyof Assumption)[]) {
    const value = raw[key];
    const [min, max] = ASSUMPTION_BOUNDS[key];
    if (typeof value === "number" && Number.isFinite(value)) {
      next[key] = Math.min(max, Math.max(min, value));
    }
  }
  return next;
}

const eur = (n: number | null | undefined) =>
  n === null || n === undefined || !Number.isFinite(n)
    ? "UNKNOWN"
    : `€${n.toLocaleString("de-AT", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

const fuelLabel: Record<string, string> = {
  BEV: "Electric", ELECTRIC: "Electric", ICE_PETROL: "Petrol", PETROL: "Petrol",
  ICE_DIESEL: "Diesel", DIESEL: "Diesel", HYBRID: "Hybrid",
  PLUG_IN_HYBRID: "Plug-in hybrid", UNKNOWN: "UNKNOWN",
};

function fuelOf(result: Result): string {
  const key = String(result.fuel_type ?? result.powertrain ?? "UNKNOWN").toUpperCase();
  return fuelLabel[key] ?? key;
}

type Recalculated = Result & {
  purchase_eur: number;
  depreciation_eur: number;
  total_adjusted_eur: number;
  monthly_adjusted_eur: number;
  inspection_dates_adjusted: string[] | null;
  line_classes: Record<CostLine, ProvenanceClass> | null;
  evidence: string;
};

/** Modelled § 57a due dates for a horizon; null when the artifact lacks the schedule. */
function scheduledInspections(result: Result, startOffsetYears: number, years: number): string[] | null {
  if (!result.first_registration_date || !result.inspection_intervals_years) return null;
  return dueDates(result.first_registration_date, result.inspection_intervals_years, startOffsetYears, years);
}

function recalculate(result: Result, a: Assumption, baseline: Baseline, packStatus: unknown): Recalculated {
  const kmRatio = a.annualKm / baseline.annualKm;
  const yearRatio = a.years / baseline.years;
  const priceRatio = result.powertrain === "bev"
    ? a.electricity / baseline.electricity
    : result.powertrain === "ice_diesel"
      ? a.diesel / baseline.diesel
      : a.petrol / baseline.petrol;
  const purchase = (result.list_price_eur ?? 0) * (1 + a.purchaseDeltaPct / 100);
  const depreciation = purchase * (a.depreciationPctPerYear / 100) * a.years;
  const energy = result.energy_5y_eur * kmRatio * yearRatio * priceRatio;
  const maintenance = result.maintenance_5y_eur * yearRatio;
  const insurance = result.insurance_5y_eur * yearRatio;
  const tyres = result.tyres_5y_eur * kmRatio * yearRatio;
  // § 57a: count modelled due dates in [first registration, + years) instead of
  // scaling by years. Older artifacts without the schedule fall back to scaling.
  const inspectionDates = scheduledInspections(result, 0, a.years);
  const inspection = inspectionDates && result.inspection_unit_cost_eur !== undefined
    ? inspectionDates.length * result.inspection_unit_cost_eur
    : result.inspection_5y_eur * yearRatio;
  const motorTax = result.motor_tax_monthly_eur * 12 * a.years;
  const total = result.nova_eur + motorTax + energy + maintenance + insurance + tyres + inspection
    + depreciation + a.unexpectedMaintenanceEur;
  const kmChanged = a.annualKm !== baseline.annualKm;
  const priceChanged = result.powertrain === "bev"
    ? a.electricity !== baseline.electricity
    : result.powertrain === "ice_diesel" ? a.diesel !== baseline.diesel : a.petrol !== baseline.petrol;
  const classes = lineClasses(
    result.cost_provenance,
    { energy: kmChanged, tyres: kmChanged },
    { energy: priceChanged },
  );
  return {
    ...result,
    purchase_eur: purchase,
    depreciation_eur: depreciation,
    total_adjusted_eur: total,
    monthly_adjusted_eur: total / (a.years * 12),
    energy_5y_eur: energy,
    maintenance_5y_eur: maintenance,
    insurance_5y_eur: insurance,
    tyres_5y_eur: tyres,
    inspection_5y_eur: inspection,
    inspection_dates_adjusted: inspectionDates,
    line_classes: classes,
    evidence: totalEvidence(classes, packStatus),
  };
}

function evidenceBadge(result: Result, synthetic: boolean): string {
  if (synthetic) return "SYNTHETIC";
  const confidence = String(result.data_confidence ?? "").toLowerCase();
  if (confidence === "high") return "VERIFIED";
  if (confidence === "medium") return "ESTIMATED";
  if (confidence === "low") return "OUTDATED";
  return "UNAVAILABLE";
}

function usedCarEvaluation(result: Recalculated, a: Assumption, baseline: Baseline) {
  const kmRatioWorld = a.usedCarKm / Math.max(1, a.annualKm * a.usedCarAgeYears);
  const remainingTyres = Math.max(0, 1 - (a.usedCarKm % baseline.tyreIntervalKm) / baseline.tyreIntervalKm);
  return {
    age: a.usedCarAgeYears,
    mileage: a.usedCarKm,
    depreciation: result.depreciation_eur,
    upcomingMaintenance: result.maintenance_5y_eur / Math.max(1, a.years),
    tyreBudget: result.tyres_5y_eur * remainingTyres,
    mileageFactor: kmRatioWorld,
    // The used car's age shifts the § 57a schedule: ownership starts at the
    // first-registration anniversary equal to its age.
    inspectionDates: scheduledInspections(result, a.usedCarAgeYears, a.years),
  };
}

export default function Explorer({
  data, baseline, countries, generationProfiles, publicationIssues, stale,
}: {
  data: Payload;
  baseline: Baseline;
  countries: CountryConfig;
  generationProfiles: GenerationProfiles;
  publicationIssues: string[];
  stale: boolean;
}) {
  const [ready, setReady] = useState(false);
  const [assumption, setAssumption] = useState<Assumption>({
    ...DEFAULT_ASSUMPTION, annualKm: baseline.annualKm, years: baseline.years,
    electricity: baseline.electricity, petrol: baseline.petrol, diesel: baseline.diesel,
  });
  const [filters, setFilters] = useState({
    make: "", model: "", generation: "", productionYear: "", powertrain: "", fuelType: "",
  });
  const [selected, setSelected] = useState<string[]>([]);
  const [expanded, setExpanded] = useState<string | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const ids = (params.get("v") ?? "").split(",").filter(Boolean);
    if (ids.length) {
      setSelected(ids.filter((id) => data.results.some((item) => item.variant_id === id)).slice(0, 4));
    }
    const raw = params.get("a");
    if (raw) {
      try {
        const parsed = JSON.parse(raw) as Partial<Assumption>;
        setAssumption((prev) => clampAssumptions(parsed, prev));
      } catch {
        // Malformed shared state is ignored; no untrusted value reaches calculation.
      }
    }
    setReady(true);
  }, [data.results]);

  useEffect(() => {
    if (!ready) return;
    const params = new URLSearchParams();
    if (selected.length) params.set("v", selected.join(","));
    params.set("a", JSON.stringify(assumption));
    window.history.replaceState(null, "", `${window.location.pathname}?${params.toString()}`);
  }, [ready, selected, assumption]);

  const synthetic = data.results.some((item) => item.variant_id.startsWith("demo."));
  const filtered = useMemo(() => data.results.filter((item) => {
    const match = (value: string | null | undefined, expected: string) =>
      !expected || String(value ?? "UNKNOWN") === expected;
    return match(item.make, filters.make)
      && match(item.model, filters.model)
      && match(item.variant_name, filters.generation)
      && match(String(item.production_year ?? "UNKNOWN"), filters.productionYear)
      && match(item.powertrain, filters.powertrain)
      && match(fuelOf(item), filters.fuelType);
  }), [data.results, filters]);

  const recalculated = useMemo(
    () => data.results.map((item) => recalculate(item, assumption, baseline, data.envelope.country_pack_status)),
    [data.results, assumption, baseline, data.envelope.country_pack_status],
  );
  const byId = useMemo(
    () => new Map(recalculated.map((item) => [item.variant_id, item])),
    [recalculated],
  );
  const chosen = selected.map((id) => byId.get(id)).filter((item): item is Recalculated => Boolean(item));

  const filterOptions = useMemo(() => {
    const keys = ["make", "model", "generation", "productionYear", "powertrain", "fuelType"] as const;
    const result = {} as Record<(typeof keys)[number], string[]>;
    for (const key of keys) {
      const values = data.results.map((item) => {
        if (key === "fuelType") return fuelOf(item);
        if (key === "productionYear") return String(item.production_year ?? "UNKNOWN");
        if (key === "generation") return String(item.variant_name ?? "UNKNOWN");
        return String(item[key] ?? "UNKNOWN");
      });
      result[key] = Array.from(new Set(values)).sort();
    }
    return result;
  }, [data.results]);
  const options = (key: keyof typeof filterOptions) => filterOptions[key];

  const toggle = (id: string) => {
    setSelected((prev) => prev.includes(id)
      ? prev.filter((item) => item !== id)
      : prev.length < 4 ? [...prev, id] : prev);
  };

  const downloadReport = () => {
    const header = ["variant_id", "make", "model", "generation", "fuel_type", "production_year",
      "purchase_eur", "depreciation_eur", "nova_eur", "motor_tax", "energy", "maintenance",
      "insurance", "tyres", "inspection", "unexpected_maintenance_eur",
      "total_adjusted_eur", "monthly_adjusted_eur", "evidence"];
    const rows = chosen.map((item) => [
      item.variant_id, item.make ?? "", item.model ?? "", item.variant_name ?? "", fuelOf(item),
      item.production_year ?? "UNKNOWN", item.purchase_eur.toFixed(2), item.depreciation_eur.toFixed(2),
      item.nova_eur.toFixed(2), (item.motor_tax_monthly_eur * 12 * assumption.years).toFixed(2),
      item.energy_5y_eur.toFixed(2), item.maintenance_5y_eur.toFixed(2),
      item.insurance_5y_eur.toFixed(2), item.tyres_5y_eur.toFixed(2),
      item.inspection_5y_eur.toFixed(2), assumption.unexpectedMaintenanceEur.toFixed(2),
      item.total_adjusted_eur.toFixed(2),
      item.monthly_adjusted_eur.toFixed(2), item.evidence,
    ]);
    const csv = [header, ...rows].map((row) => row.map((value) => `"${String(value).replace(/"/g, '""')}"`).join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "carautopsy-ownership-cost.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  };

  if (publicationIssues.length > 0 || stale) {
    return <main className="min-h-screen bg-neutral-950 text-neutral-100 p-6 md:p-12">
      <h1 className="text-4xl font-bold mb-6">CarAutopsy</h1>
      <section role="alert" className="border border-amber-700/60 bg-amber-950/30 rounded-lg p-5 max-w-3xl">
        <h2 className="text-lg font-semibold text-amber-200">Published TCO data is stale or not approved</h2>
        <ul className="list-disc pl-5 mt-3 space-y-1 text-sm text-amber-100">
          {publicationIssues.map((issue) => <li key={issue}>{issue}</li>)}
        </ul>
      </section>
    </main>;
  }

  const filterSelect = (
    key: "make" | "model" | "generation" | "productionYear" | "powertrain" | "fuelType",
    label: string,
  ) => (
    <label className="flex flex-col gap-1 text-sm">
      <span className="text-neutral-400">{label}</span>
      <select
        className="rounded bg-neutral-900 border border-neutral-700 px-2 py-1"
        value={filters[key]}
        onChange={(event) => setFilters((prev) => ({ ...prev, [key]: event.target.value }))}
      >
        <option value="">Any</option>
        {options(key).map((value) => <option key={value} value={value}>{value}</option>)}
      </select>
    </label>
  );

  const numberInput = (
    key: keyof Assumption, label: string, min: number, max: number, step: number,
  ) => (
    <label className="flex flex-col gap-1 text-sm">
      <span className="text-neutral-400">{label}</span>
      <input
        type="number" min={min} max={max} step={step}
        className="rounded bg-neutral-900 border border-neutral-700 px-2 py-1"
        value={assumption[key]}
        onChange={(event) => {
          const value = Number(event.target.value);
          const [min, max] = ASSUMPTION_BOUNDS[key];
          if (Number.isFinite(value)) {
            setAssumption((prev) => clampAssumptions({ [key]: Math.min(max, Math.max(min, value)) }, prev));
          }
        }}
      />
    </label>
  );

  const downloadJsonReport = () => {
    const report = {
      schema_version: 1,
      status: "LOCAL_EXPORT",
      activation: "FORBIDDEN",
      assumptions: assumption,
      vehicles: chosen.map((item) => ({
        variant_id: item.variant_id, make: item.make, model: item.model,
        generation: item.variant_name, fuel_type: fuelOf(item), production_year: item.production_year,
        purchase_eur: item.purchase_eur, depreciation_eur: item.depreciation_eur,
        nova_eur: item.nova_eur, motor_tax_eur: item.motor_tax_monthly_eur * 12 * assumption.years,
        energy_eur: item.energy_5y_eur, maintenance_eur: item.maintenance_5y_eur,
        insurance_eur: item.insurance_5y_eur, tyres_inspection_eur: item.tyres_5y_eur + item.inspection_5y_eur,
        unexpected_maintenance_eur: assumption.unexpectedMaintenanceEur,
        total_eur: item.total_adjusted_eur, monthly_eur: item.monthly_adjusted_eur,
        evidence: item.evidence,
      })),
    };
    const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "carautopsy-ownership-report.json";
    anchor.click();
    URL.revokeObjectURL(url);
  };

  return (
    <main id="main-content" className="min-h-screen bg-neutral-950 text-neutral-100 p-4 md:p-10">
      {!ready && <p role="status" className="mb-4 text-sm text-emerald-300">Loading shared comparison…</p>}
      <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl md:text-5xl font-bold tracking-tight">CarAutopsy</h1>
          <p className="text-neutral-400 mt-2 max-w-2xl">
            Evidence-gated vehicle ownership costs. Adjust assumptions locally; nothing is published.
          </p>
        </div>
        <nav aria-label="Product sections" className="flex gap-3 text-sm text-emerald-300">
          <a href="#search" className="hover:underline focus:outline-none focus:underline">Search</a>
          <a href="#compare" className="hover:underline focus:outline-none focus:underline">Compare</a>
          <a href="#assumptions" className="hover:underline focus:outline-none focus:underline">Assumptions</a>
        </nav>
      </header>

      <section id="search" aria-labelledby="search-heading" className="mb-10">
        <h2 id="search-heading" className="text-xl font-semibold mb-3">Vehicle search</h2>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 mb-4">
          {filterSelect("make", "Manufacturer")}
          {filterSelect("model", "Model")}
          {filterSelect("generation", "Generation")}
          {filterSelect("productionYear", "Production year")}
          {filterSelect("powertrain", "Powertrain")}
          {filterSelect("fuelType", "Fuel type")}
        </div>
        <p className="text-sm text-neutral-400 mb-3" aria-live="polite">
          {filtered.length} of {data.results.length} vehicles match. Select up to four for comparison.
        </p>
        <ul className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {filtered.map((item) => {
            const computed = byId.get(item.variant_id);
            const badge = evidenceBadge(item, synthetic);
            return (
              <li key={item.variant_id} className="border border-neutral-800 rounded-lg p-4 bg-neutral-900/40">
                <div className="flex flex-wrap justify-between gap-2">
                  <div>
                    <h3 className="text-lg font-semibold">
                      <BrandName make={item.make} /> {item.model} <span className="text-neutral-500">{item.variant_name}</span>
                    </h3>
                    <p className="text-xs text-neutral-500">
                      {item.variant_id} · {fuelOf(item)} · {item.production_year ?? "year UNKNOWN"}
                    </p>
                  </div>
                  <span className="flex flex-wrap gap-1 text-xs">
                    <span className="px-2 py-1 rounded border border-neutral-600">
                      <span className="sr-only">Vehicle data: </span>data {badge}
                    </span>
                    <span className="px-2 py-1 rounded border border-amber-700">
                      <span className="sr-only">Cost evidence: </span>costs {computed?.evidence ?? "UNLABELLED"}
                    </span>
                  </span>
                </div>
                <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
                  <div className="flex justify-between"><dt className="text-neutral-500">5y cost</dt><dd>{eur(computed?.total_adjusted_eur)}</dd></div>
                  <div className="flex justify-between"><dt className="text-neutral-500">Monthly</dt><dd>{eur(computed?.monthly_adjusted_eur)}</dd></div>
                </dl>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button
                    type="button"
                    className="rounded border border-emerald-600 px-3 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-400"
                    aria-pressed={selected.includes(item.variant_id)}
                    onClick={() => toggle(item.variant_id)}
                  >
                    {selected.includes(item.variant_id) ? "Remove from compare" : "Add to compare"}
                  </button>
                  <button
                    type="button"
                    className="rounded border border-neutral-600 px-3 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-neutral-400"
                    aria-expanded={expanded === item.variant_id}
                    onClick={() => setExpanded(expanded === item.variant_id ? null : item.variant_id)}
                  >
                    Details
                  </button>
                </div>
                {expanded === item.variant_id && computed && (
                  <div className="mt-4 border-t border-neutral-800 pt-3 text-sm space-y-2">
                    <p>
                      <span className="text-neutral-500">§ 57a inspections (modelled due dates in the period):</span>{" "}
                      {computed.inspection_dates_adjusted === null
                        ? "UNLABELLED — published before the schedule existed"
                        : computed.inspection_dates_adjusted.length === 0
                          ? "none"
                          : computed.inspection_dates_adjusted.join(", ")}
                    </p>
                    <p className="text-xs text-neutral-500">
                      Due dates are counted from first registration in the period [start, start + years). This is a
                      modelling convention; it does not say who must have the inspection done or when.
                    </p>
                    <div>
                      <span className="text-neutral-500">Cost sources:</span>{" "}
                      {computed.line_classes === null ? "UNLABELLED" : (
                        <ul className="mt-1 grid grid-cols-2 gap-x-4 text-xs">
                          {Object.entries(computed.line_classes).map(([line, cls]) => (
                            <li key={line} className="flex justify-between gap-2">
                              <span className="text-neutral-500">{line.replace("_", " ")}</span><span>{cls}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                    <p><span className="text-neutral-500">Generation profile:</span> UNKNOWN — no primary-source evidence in registry.</p>
                    <p><span className="text-neutral-500">Known reliability issues:</span> UNKNOWN</p>
                    <p><span className="text-neutral-500">Maintenance intervals:</span> planning default only ({baseline.tyreIntervalKm.toLocaleString("de-AT")} km tyres).</p>
                    <p><span className="text-neutral-500">Common repair categories:</span> UNKNOWN</p>
                    {(() => {
                      const used = usedCarEvaluation(computed, assumption, baseline);
                      return <p>
                        <span className="text-neutral-500">Used-car planning:</span>{" "}
                        {used.age} years / {used.mileage.toLocaleString("de-AT")} km · estimated depreciation{" "}
                        {eur(used.depreciation)} · upcoming maintenance {eur(used.upcomingMaintenance)} · tyre budget{" "}
                        {eur(used.tyreBudget)} · § 57a inspections due{" "}
                        {used.inspectionDates === null ? "UNKNOWN" : used.inspectionDates.length} (user assumptions).
                      </p>;
                    })()}
                    {generationProfiles.status === "UNPROVISIONED" && (
                      <p className="text-xs text-amber-300">Generation profiles are unprovisioned; no reliability claim is made.</p>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </section>

      <section id="assumptions" aria-labelledby="assumptions-heading" className="mb-10 border border-neutral-800 rounded-lg p-4">
        <h2 id="assumptions-heading" className="text-xl font-semibold mb-3">Interactive assumptions</h2>
        <p className="text-sm text-neutral-400 mb-3">
          Every cost line shows its source class; lines you change become USER_ASSUMPTION. Nothing is written to the published artifact.
        </p>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {numberInput("annualKm", "Annual km", 1000, 100000, 500)}
          {numberInput("years", "Ownership years", 1, 15, 1)}
          {numberInput("electricity", "Electricity €/kWh", 0.01, 2, 0.01)}
          {numberInput("petrol", "Petrol €/l", 0.1, 5, 0.05)}
          {numberInput("diesel", "Diesel €/l", 0.1, 5, 0.05)}
          {numberInput("purchaseDeltaPct", "Purchase price Δ %", -90, 200, 1)}
          {numberInput("depreciationPctPerYear", "Depreciation %/yr (assumption)", 0, 50, 1)}
          {numberInput("usedCarAgeYears", "Used-car age (yr)", 0, 30, 1)}
          {numberInput("usedCarKm", "Used-car km", 0, 500000, 1000)}
          {numberInput("unexpectedMaintenanceEur", "Unexpected maintenance €", 0, 50000, 100)}
        </div>
        <p className="text-xs text-neutral-500 mt-3">
          Country readiness: AT = {countries.countries.AT?.status}, DE = {countries.countries.DE?.status},
          CH = {countries.countries.CH?.status}. Unprovisioned statutory rates are UNKNOWN and cannot be activated.
        </p>
      </section>

      <section id="compare" aria-labelledby="compare-heading">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <h2 id="compare-heading" className="text-xl font-semibold">Side-by-side comparison</h2>
          <div className="flex flex-wrap gap-2">
            <button
              type="button" onClick={downloadReport} disabled={chosen.length === 0}
              className="rounded border border-emerald-600 px-3 py-1 text-sm disabled:opacity-40 focus:outline-none focus:ring-2 focus:ring-emerald-400"
            >
              Download ownership-cost CSV
            </button>
            <button
              type="button" onClick={downloadJsonReport} disabled={chosen.length === 0}
              className="rounded border border-neutral-600 px-3 py-1 text-sm disabled:opacity-40 focus:outline-none focus:ring-2 focus:ring-neutral-400"
            >
              Download JSON report
            </button>
          </div>
        </div>
        {chosen.length === 0 ? (
          <p className="text-neutral-400">Select up to four vehicles above to compare.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <caption className="sr-only">Ownership cost comparison for up to four vehicles</caption>
              <thead>
                <tr className="border-b border-neutral-700">
                  <th scope="col" className="text-left p-2">Cost component</th>
                  {chosen.map((item) => <th scope="col" key={item.variant_id} className="text-left p-2">{item.variant_id}</th>)}
                </tr>
              </thead>
              <tbody>
                {([
                  ["Purchase price (assumption)", (i: Recalculated) => eur(i.purchase_eur)],
                  ["Depreciation (assumption)", (i: Recalculated) => eur(i.depreciation_eur)],
                  ["NoVA / one-off tax", (i: Recalculated) => eur(i.nova_eur)],
                  ["Motor tax", (i: Recalculated) => eur(i.motor_tax_monthly_eur * 12 * assumption.years)],
                  ["Energy", (i: Recalculated) => eur(i.energy_5y_eur)],
                  ["Maintenance", (i: Recalculated) => eur(i.maintenance_5y_eur)],
                  ["Insurance proxy", (i: Recalculated) => eur(i.insurance_5y_eur)],
                  ["Tyres + inspection", (i: Recalculated) => eur(i.tyres_5y_eur + i.inspection_5y_eur)],
                  ["Unexpected maintenance (assumption)", () => eur(assumption.unexpectedMaintenanceEur)],
                  ["Total adjusted", (i: Recalculated) => eur(i.total_adjusted_eur)],
                  ["Monthly", (i: Recalculated) => eur(i.monthly_adjusted_eur)],
                  ["Evidence", (i: Recalculated) => i.evidence],
                ] as const).map(([label, value]) => (
                  <tr key={label} className="border-b border-neutral-800">
                    <th scope="row" className="text-left p-2 font-normal text-neutral-400">{label}</th>
                    {chosen.map((item) => <td key={item.variant_id} className="p-2">{value(item)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="text-xs text-neutral-500 mt-3">
          Break-even comparison uses the same assumptions for every vehicle; no statutory rate is inferred for DE or CH.
        </p>
        <div className="mt-6 border-t border-neutral-800 pt-4">
          <h3 className="text-lg font-semibold mb-2">Powertrain group comparison</h3>
          <ul className="grid grid-cols-1 md:grid-cols-3 gap-3 text-sm">
            {(["ELECTRIC", "HYBRID", "PETROL", "DIESEL"] as const).map((group) => {
              const members = recalculated.filter((item) => fuelOf(item) === group);
              const average = members.length
                ? members.reduce((sum, item) => sum + item.total_adjusted_eur, 0) / members.length
                : null;
              return (
                <li key={group} className="border border-neutral-800 rounded p-3">
                  <p className="text-neutral-400">{group}</p>
                  <p className="text-xl">{average === null ? "UNKNOWN" : eur(average)}</p>
                  <p className="text-xs text-neutral-500">{members.length} vehicle(s), same assumptions</p>
                </li>
              );
            })}
          </ul>
          <p className="text-xs text-neutral-500 mt-3">
            Published summary: {data.summary.variants} variants · BEV avg{" "}
            {eur(data.summary.bev_avg_monthly_eur)}/mo · non-BEV avg{" "}
            {eur(data.summary.ice_avg_monthly_eur)}/mo.
          </p>
        </div>
      </section>
      <section aria-labelledby="refinement-heading" className="mt-10 border border-neutral-800 rounded-lg p-4">
        <h2 id="refinement-heading" className="text-xl font-semibold mb-3">Scenario and sensitivity planning</h2>
        <div className="flex flex-wrap gap-2 mb-4">
          {[-10, 0, 10].map((delta) => (
            <button
              key={delta}
              type="button"
              className="rounded border border-neutral-600 px-3 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-neutral-400"
              onClick={() => setAssumption((prev) => ({ ...prev, purchaseDeltaPct: delta }))}
            >
              Purchase price {delta > 0 ? "+" : ""}{delta}%
            </button>
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div>
            <h3 className="text-lg font-semibold mb-2">Depreciation sensitivity</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <caption className="sr-only">Total cost by depreciation assumption</caption>
                <thead><tr className="border-b border-neutral-700">
                  <th scope="col" className="text-left p-1">Rate / yr</th>
                  {chosen.map((item) => <th scope="col" key={item.variant_id} className="text-left p-1">{item.variant_id}</th>)}
                </tr></thead>
                <tbody>
                  {[0, 5, 10, 15].map((rate) => (
                    <tr key={rate} className="border-b border-neutral-800">
                      <th scope="row" className="text-left p-1 font-normal text-neutral-400">{rate}%</th>
                      {chosen.map((item) => {
                        const extra = (item.list_price_eur ?? 0) * (1 + assumption.purchaseDeltaPct / 100) * (rate / 100) * assumption.years;
                        const current = (item.list_price_eur ?? 0) * (1 + assumption.purchaseDeltaPct / 100) * (assumption.depreciationPctPerYear / 100) * assumption.years;
                        return <td key={item.variant_id} className="p-1">{eur(item.total_adjusted_eur - current + extra)}</td>;
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <div>
            <h3 className="text-lg font-semibold mb-2">Adjusted cost chart</h3>
            {chosen.length === 0 ? <p className="text-sm text-neutral-400">Select vehicles to chart.</p> : (
              <ul className="space-y-2">
                {chosen.map((item) => {
                  const width = Math.max(2, Math.round(item.total_adjusted_eur / Math.max(1, ...chosen.map((c) => c.total_adjusted_eur)) * 100));
                  return <li key={item.variant_id}>
                    <div className="flex justify-between text-xs"><span>{item.variant_id}</span><span>{eur(item.total_adjusted_eur)}</span></div>
                    <div className="h-3 bg-neutral-800 rounded" role="img" aria-label={`${item.variant_id} adjusted cost`}>
                      <div className="h-3 bg-emerald-500 rounded" style={{ width: `${width}%` }} />
                    </div>
                  </li>;
                })}
              </ul>
            )}
          </div>
        </div>
        <div className="mt-6">
          <h3 className="text-lg font-semibold mb-2">Upcoming maintenance planning</h3>
          {chosen.length === 0 ? <p className="text-sm text-neutral-400">Select vehicles to plan maintenance.</p> : (
            <ul className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
              {chosen.map((item) => {
                const annualMaintenance = item.maintenance_5y_eur / Math.max(1, baseline.years);
                const years = Array.from({ length: Math.min(5, assumption.years) }, (_, index) => index + 1);
                return <li key={item.variant_id} className="border border-neutral-800 rounded p-3">
                  <p className="font-semibold mb-1">{item.variant_id}</p>
                  <ul className="space-y-1">
                    {years.map((year) => {
                      const replacements = Math.floor((year * assumption.annualKm) / baseline.tyreIntervalKm)
                        - Math.floor(((year - 1) * assumption.annualKm) / baseline.tyreIntervalKm);
                      return <li key={year} className="flex justify-between">
                        <span>Year {year}</span>
                        <span>{eur(annualMaintenance)}{replacements > 0 ? ` + tyres ${eur(baseline.tyreCost * replacements)}` : ""}</span>
                      </li>;
                    })}
                  </ul>
                  <p className="text-xs text-neutral-500 mt-2">Planning defaults only; vehicle-specific intervals UNKNOWN.</p>
                </li>;
              })}
            </ul>
          )}
        </div>
        <p className="text-xs text-neutral-500 mt-4">On small screens the comparison and sensitivity tables scroll horizontally; all controls remain reachable by keyboard.</p>
      </section>
    </main>
  );
}
