"use client";

import { useEffect, useMemo, useState } from "react";

const DEMO_DISCLAIMER = "DEMONSTRATION — NOT QUALIFIED FOR COMMERCIAL USE";

type Selection = {
  status: string;
  selected_index: number | null;
  price_value: number | null;
  price_basis: string | null;
  source_id: string | null;
  source_url: string | null;
  price_date: string | null;
  source_document_date: string | null;
  price_effective_date: string | null;
  quarantined: boolean;
  excluded: number;
};

type Vehicle = {
  config_id: string;
  make: string;
  model: string;
  variant: string;
  trim: string | null;
  model_year: number | null;
  drivetrain: string | null;
  battery_kwh: number | null;
  consumption: number | null;
  demo: boolean;
  quarantined: boolean;
  held: boolean;
  at_available: boolean;
  selection: Selection | null;
};

type Operating = {
  nova: number | null;
  motor_tax: number | null;
  energy: number | null;
  maintenance: number | null;
  insurance: number | null;
  tyres: number | null;
  inspection: number | null;
  total: number | null;
};

type Result = {
  canonical_id: string | null;
  market: string | null;
  calculation_status: "OK" | "BLOCKED" | "PARTIAL";
  operating_cost_total: number | null;
  ownership_cost_total: number | null;
  monthly_cost: number | null;
  cost_per_km: number | null;
  ownership_monthly_cost: number | null;
  ownership_cost_per_km: number | null;
  cost_breakdown: {
    country_pack?: string;
    country_pack_status?: string;
    operating?: Operating;
    ownership?: { purchase_price?: number; resale?: number; operating?: number; total?: number };
    engine_contains_unsourced?: unknown;
  };
  input_provenance: Record<string, { value?: unknown; source?: string; provenance?: string; status?: string; selected_index?: number; source_document_date?: string | null; price_effective_date?: string | null; candidates?: Array<Record<string, unknown>> }>;
  missing_fields: string[];
  warnings: string[];
};

type Inputs = {
  purchase_price_eur: string;
  annual_km: string;
  ownership_years: string;
  electricity_price_eur_kwh: string;
  consumption_kwh_100km: string;
};

const eur = new Intl.NumberFormat("de-AT", { style: "currency", currency: "EUR", maximumFractionDigits: 2 });
const num = (v: number | null | undefined) => (typeof v === "number" && Number.isFinite(v) ? eur.format(v) : "–");
const kmFmt = new Intl.NumberFormat("de-AT");

export default function Home() {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [variant, setVariant] = useState("");
  const [year, setYear] = useState("");
  const [browse, setBrowse] = useState("");
  const [inputs, setInputs] = useState<Inputs>({ purchase_price_eur: "", annual_km: "15000", ownership_years: "5", electricity_price_eur_kwh: "0.30", consumption_kwh_100km: "" });
  const [result, setResult] = useState<Result | null>(null);
  const [calcError, setCalcError] = useState<string | null>(null);
  const [calculating, setCalculating] = useState(false);
  const [compare, setCompare] = useState<Array<{ vehicle: Vehicle; result: Result }>>([]);

  useEffect(() => {
    fetch("/api/first-ten/vehicles")
      .then((r) => r.json())
      .then((d) => {
        if (d.error) throw new Error(d.detail ?? d.error);
        setVehicles(d.vehicles ?? []);
      })
      .catch((e) => setLoadError(String(e)));
  }, []);

  const demos = useMemo(() => vehicles.filter((v) => v.demo), [vehicles]);
  const rest = useMemo(() => vehicles.filter((v) => !v.demo), [vehicles]);
  const makes = useMemo(() => [...new Set(vehicles.map((v) => v.make))].sort(), [vehicles]);
  const models = useMemo(() => [...new Set(vehicles.filter((v) => v.make === make).map((v) => v.model))].sort(), [vehicles, make]);
  const variants = useMemo(() => [...new Set(vehicles.filter((v) => v.make === make && v.model === model).map((v) => v.variant))].sort(), [vehicles, make, model]);
  const years = useMemo(() => [...new Set(vehicles.filter((v) => v.make === make && v.model === model && v.variant === variant).map((v) => String(v.model_year ?? "")))].filter(Boolean).sort(), [vehicles, make, model, variant]);
  const selected = useMemo(
    () => vehicles.find((v) => v.make === make && v.model === model && v.variant === variant && String(v.model_year ?? "") === year) ?? null,
    [vehicles, make, model, variant, year],
  );

  useEffect(() => {
    if (selected) {
      setInputs((prev) => ({
        ...prev,
        purchase_price_eur: selected.selection?.price_value ? String(selected.selection.price_value) : "",
        consumption_kwh_100km: selected.consumption ? String(selected.consumption) : "",
      }));
      setResult(null);
      setCalcError(null);
    }
  }, [selected]);

  const browseList = useMemo(() => {
    const q = browse.trim().toLowerCase();
    if (!q) return rest.slice(0, 40);
    return rest
      .filter((v) => [v.make, v.model, v.variant, v.config_id].join(" ").toLowerCase().includes(q))
      .slice(0, 60);
  }, [rest, browse]);

  function pick(v: Vehicle) {
    setMake(v.make);
    setModel(v.model);
    setVariant(v.variant);
    setYear(String(v.model_year ?? ""));
  }

  async function calculate() {
    if (!selected) {
      setCalcError("Bitte zuerst ein Fahrzeug wählen.");
      return;
    }
    setCalculating(true);
    setCalcError(null);
    try {
      const body: Record<string, unknown> = { canonical_id: selected.config_id, market: "AT" };
      const parse = (v: string) => (v.trim() === "" ? undefined : Number(v));
      const purchase = parse(inputs.purchase_price_eur);
      const km = parse(inputs.annual_km);
      const yrs = parse(inputs.ownership_years);
      const tariff = parse(inputs.electricity_price_eur_kwh);
      const cons = parse(inputs.consumption_kwh_100km);
      if (purchase !== undefined) body.purchase_price_eur = purchase;
      if (km !== undefined) body.annual_km = km;
      if (yrs !== undefined) body.ownership_years = yrs;
      if (tariff !== undefined) body.electricity_price_eur_kwh = tariff;
      if (cons !== undefined) body.consumption_kwh_100km = cons;
      const resp = await fetch("/api/first-ten/calculate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const data = await resp.json();
      if (!resp.ok) {
        setCalcError(`${data.error}: ${JSON.stringify(data.detail ?? "")}`);
        setResult(null);
      } else {
        setResult(data.result as Result);
      }
    } catch (e) {
      setCalcError(String(e));
    } finally {
      setCalculating(false);
    }
  }

  function addToCompare() {
    if (!selected || !result || compare.length >= 3 || compare.some((c) => c.vehicle.config_id === selected.config_id)) return;
    setCompare((prev) => [...prev, { vehicle: selected, result }]);
  }

  const unsourcedDefaults = useMemo(() => {
    if (!result) return [];
    return Object.entries(result.input_provenance ?? {})
      .filter(([, p]) => p.provenance === "UNSOURCED_DEFAULT")
      .map(([k, p]) => `${k} = ${String(p.value)} (UNSOURCED_DEFAULT)`);
  }, [result]);

  const annualOperating = result?.operating_cost_total != null && Number(inputs.ownership_years) > 0
    ? result.operating_cost_total / Number(inputs.ownership_years) : null;

  const selectorBlock = (
    <section className="rounded-lg border border-slate-300 bg-white p-4 shadow-sm" aria-label="Fahrzeugauswahl">
      <h2 className="mb-3 text-lg font-semibold">Fahrzeug wählen (Österreich)</h2>
      <div className="grid gap-3 md:grid-cols-4">
        <label className="text-sm">Hersteller
          <select value={make} onChange={(e) => { setMake(e.target.value); setModel(""); setVariant(""); setYear(""); }} className="mt-1 w-full rounded border p-2">
            <option value="">–</option>
            {makes.map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
        </label>
        <label className="text-sm">Modell
          <select value={model} onChange={(e) => { setModel(e.target.value); setVariant(""); setYear(""); }} className="mt-1 w-full rounded border p-2">
            <option value="">–</option>
            {models.map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
        </label>
        <label className="text-sm">Variante
          <select value={variant} onChange={(e) => { setVariant(e.target.value); setYear(""); }} className="mt-1 w-full rounded border p-2">
            <option value="">–</option>
            {variants.map((v) => <option key={v} value={v}>{v}</option>)}
          </select>
        </label>
        <label className="text-sm">Modelljahr
          <select value={year} onChange={(e) => setYear(e.target.value)} className="mt-1 w-full rounded border p-2">
            <option value="">–</option>
            {years.map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
        </label>
      </div>
      {selected && (
        <div className="mt-4 rounded border bg-slate-50 p-3 text-sm">
          <div className="font-semibold">{selected.make} {selected.model} {selected.variant} {selected.model_year ? `(${selected.model_year})` : ""}</div>
          <div className="break-all text-slate-600">{selected.config_id}</div>
          <div className="mt-1 flex flex-wrap gap-2">
            <span className={`rounded px-2 py-0.5 text-xs ${selected.quarantined || selected.held ? "bg-red-200 text-red-900" : "bg-emerald-100 text-emerald-900"}`}>
              {selected.quarantined ? "QUARANTÄNE" : selected.held ? "HOLD" : "EVIDENZ OFFEN"}
            </span>
            {selected.selection ? (
              <span className="rounded bg-slate-200 px-2 py-0.5 text-xs">
                Preisauswahl: {selected.selection.status} · {num(selected.selection.price_value)} · {selected.selection.price_basis ?? "ohne Basis"} · {selected.selection.source_id ?? "ohne Quelle"} · {selected.selection.excluded} Alternative(n) ausgeschlossen
              </span>
            ) : (
              <span className="rounded bg-amber-100 px-2 py-0.5 text-xs">Keine Preisauswahl verfügbar</span>
            )}
            {selected.selection?.source_document_date && (
              <span className="rounded bg-amber-100 px-2 py-0.5 text-xs">Dokumentdatum: {selected.selection.source_document_date} (kein Preis-Gültigkeitsdatum)</span>
            )}
            {selected.selection?.price_effective_date && (
              <span className="rounded bg-emerald-100 px-2 py-0.5 text-xs">Preis gültig ab: {selected.selection.price_effective_date}</span>
            )}
          </div>
        </div>
      )}
    </section>
  );

  return (
    <main className="mx-auto max-w-6xl p-4 md:p-6">
      <div className="mb-4 rounded border border-amber-400 bg-amber-100 p-3 font-bold text-amber-900" role="note">
        {DEMO_DISCLAIMER}
      </div>
      <h1 className="mb-1 text-2xl font-bold">FIRST TEN B002 · Österreich-Demo</h1>
      <p className="mb-4 text-sm text-slate-600">
        Lokale Demonstration. Berechnung: Kaufpreis + Betriebskosten, Wiederverkauf 0 € (Händlerwert). Das ist <strong>keine vollständige TCO</strong> – Abschreibung, Restwert und Finanzierung sind nicht enthalten.
      </p>

      {loadError && <div className="mb-4 rounded border border-red-400 bg-red-50 p-3 text-red-800">Ladefehler: {loadError}</div>}

      <section className="mb-6" aria-label="Zehn Demo-Fahrzeuge">
        <h2 className="mb-2 text-lg font-semibold">Zehn Demo-Fahrzeuge</h2>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {demos.map((v) => (
            <button key={v.config_id} type="button" onClick={() => pick(v)} className={`rounded border p-2 text-left text-sm hover:border-emerald-500 ${selected?.config_id === v.config_id ? "border-emerald-600 bg-emerald-50" : "bg-white"}`}>
              <div className="font-semibold">{v.make} {v.model}</div>
              <div className="truncate text-slate-600">{v.variant} {v.model_year ? `· ${v.model_year}` : ""}</div>
              <div className="text-xs text-slate-500">AT-Preis: {num(v.selection?.price_value)} · {v.selection?.status ?? "keine Auswahl"}</div>
            </button>
          ))}
        </div>
      </section>

      {selectorBlock}

      <section className="mt-6 rounded-lg border border-slate-300 bg-white p-4 shadow-sm" aria-label="Weitere österreichische BEVs">
        <h2 className="mb-2 text-lg font-semibold">Weitere österreichische BEVs durchsuchen</h2>
        <input value={browse} onChange={(e) => setBrowse(e.target.value)} placeholder="Suchen: Marke, Modell, Variante, ID …" className="mb-2 w-full rounded border p-2 text-sm" />
        <div className="max-h-64 overflow-y-auto rounded border">
          {browseList.map((v) => (
            <button key={v.config_id} type="button" onClick={() => pick(v)} className="block w-full border-b px-2 py-1 text-left text-sm last:border-b-0 hover:bg-slate-100">
              {v.make} {v.model} {v.variant} {v.model_year ? `(${v.model_year})` : ""}
              <span className="ml-2 text-xs text-slate-500">{v.quarantined || v.held ? "Quarantäne/Hold" : ""}</span>
            </button>
          ))}
          {!browseList.length && <div className="p-2 text-sm text-slate-500">Keine Treffer.</div>}
        </div>
      </section>

      <section className="mt-6 rounded-lg border border-slate-300 bg-white p-4 shadow-sm" aria-label="Eingaben">
        <h2 className="mb-3 text-lg font-semibold">Eingaben</h2>
        <div className="grid gap-3 md:grid-cols-3">
          {([
            ["purchase_price_eur", "Kaufpreis (EUR, brutto)"],
            ["annual_km", "Jahreskilometer"],
            ["ownership_years", "Haltedauer (Jahre)"],
            ["electricity_price_eur_kwh", "Strompreis (EUR/kWh)"],
            ["consumption_kwh_100km", "Verbrauch (kWh/100 km, editierbar)"],
          ] as Array<[keyof Inputs, string]>).map(([key, label]) => (
            <label key={key} className="text-sm">{label}
              <input value={inputs[key]} onChange={(e) => setInputs((p) => ({ ...p, [key]: e.target.value }))} inputMode="decimal" className="mt-1 w-full rounded border p-2" />
            </label>
          ))}
        </div>
        <p className="mt-2 text-xs text-slate-600">
          Nicht editierbare Annahmen stammen aus dem Länderpaket und werden als <strong>UNSOURCED_DEFAULT</strong> ausgewiesen, wenn keine Quelle dokumentiert ist. Geschätzwerte bleiben als Schätzung gekennzeichnet.
        </p>
        <button type="button" onClick={calculate} disabled={calculating || !selected} className="mt-3 rounded bg-emerald-700 px-4 py-2 font-semibold text-white disabled:opacity-50">
          {calculating ? "Berechne …" : "Berechnen"}
        </button>
        {calcError && <div className="mt-2 rounded border border-red-400 bg-red-50 p-2 text-sm text-red-800">{calcError}</div>}
      </section>

      {result && (
        <section className="mt-6 rounded-lg border border-slate-300 bg-white p-4 shadow-sm" aria-label="Ergebnis">
          <div className="mb-3 flex flex-wrap items-center gap-3">
            <h2 className="text-lg font-semibold">Ergebnis</h2>
            <span className="rounded bg-slate-200 px-2 py-0.5 text-xs">Status: {result.calculation_status}</span>
            <span className="rounded bg-slate-200 px-2 py-0.5 text-xs">Länderpaket: {result.cost_breakdown.country_pack} ({result.cost_breakdown.country_pack_status})</span>
            <span className="rounded bg-amber-100 px-2 py-0.5 text-xs">Entwurfs-Steuerpaket (allow_draft) – kein veröffentlichtes Ergebnis</span>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {([
              ["Monatliche Kosten (Betrieb + Steuer)", num(result.monthly_cost)],
              ["Jährliche Betriebskosten", num(annualOperating)],
              ["Gesamtkosten (Kauf + Betrieb, 0 € Restwert)", num(result.ownership_cost_total)],
              ["€/km (Betrieb)", result.cost_per_km != null ? `${result.cost_per_km.toFixed(2)} €/km` : "–"],
              ["Monatliche Gesamtkosten (inkl. Kauf/0 € Restwert)", num(result.ownership_monthly_cost)],
              ["€/km (inkl. Kauf)", result.ownership_cost_per_km != null ? `${result.ownership_cost_per_km.toFixed(2)} €/km` : "–"],
              ["Betriebskosten gesamt (Haltedauer)", num(result.operating_cost_total)],
              ["Kaufpreis", num(result.cost_breakdown.ownership?.purchase_price)],
            ] as Array<[string, string]>).map(([label, value]) => (
              <div key={label} className="rounded border bg-slate-50 p-2">
                <div className="text-xs text-slate-600">{label}</div>
                <div className="text-lg font-semibold">{value}</div>
              </div>
            ))}
          </div>
          {result.cost_breakdown.operating && (
            <div className="mt-4 overflow-x-auto">
              <h3 className="mb-1 font-semibold">Kostenaufschlüsselung (Betrieb, Haltedauer)</h3>
              <table className="w-full text-sm">
                <thead><tr className="border-b text-left"><th className="py-1">Position</th><th className="py-1 text-right">EUR</th></tr></thead>
                <tbody>
                  {Object.entries(result.cost_breakdown.operating).filter(([k]) => k !== "total").map(([k, v]) => (
                    <tr key={k} className="border-b"><td className="py-1">{k}</td><td className="py-1 text-right">{num(v as number)}</td></tr>
                  ))}
                  <tr className="font-semibold"><td className="py-1">Summe Betrieb</td><td className="py-1 text-right">{num(result.cost_breakdown.operating.total)}</td></tr>
                </tbody>
              </table>
            </div>
          )}
          {unsourcedDefaults.length > 0 && (
            <div className="mt-3 rounded border border-amber-300 bg-amber-50 p-2 text-xs">
              <div className="font-semibold">UNSOURCED_DEFAULT-Werte (nicht quellenbelegt):</div>
              <ul className="list-inside list-disc">{unsourcedDefaults.map((x) => <li key={x}>{x}</li>)}</ul>
            </div>
          )}
          {result.missing_fields.length > 0 && (
            <div className="mt-3 rounded border border-red-300 bg-red-50 p-2 text-sm">
              <div className="font-semibold">Fehlende Eingaben:</div>
              <ul className="list-inside list-disc">{result.missing_fields.map((f) => <li key={f}>{f}</li>)}</ul>
            </div>
          )}
          {result.warnings.length > 0 && (
            <details className="mt-3 rounded border bg-slate-50 p-2 text-xs">
              <summary className="cursor-pointer font-semibold">Hinweise & Provenienz ({result.warnings.length})</summary>
              <ul className="mt-1 list-inside list-disc">{[...new Set(result.warnings)].map((w) => <li key={w}>{w}</li>)}</ul>
            </details>
          )}
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="button" onClick={addToCompare} disabled={compare.length >= 3 || compare.some((c) => c.vehicle.config_id === result.canonical_id)} className="rounded bg-slate-700 px-3 py-1 text-sm text-white disabled:opacity-50">
              Zum Vergleich hinzufügen ({compare.length}/3)
            </button>
            <button type="button" onClick={() => window.print()} className="rounded border px-3 py-1 text-sm">Druckbare A4-Quittung</button>
          </div>
        </section>
      )}

      {compare.length > 0 && (
        <section className="mt-6 rounded-lg border border-slate-300 bg-white p-4 shadow-sm" aria-label="Vergleich">
          <h2 className="mb-2 text-lg font-semibold">Vergleich ({compare.length}/3)</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr className="border-b text-left"><th>Fahrzeug</th><th className="text-right">Monatlich</th><th className="text-right">Gesamt (Kauf+Betrieb)</th><th className="text-right">€/km</th><th /></tr></thead>
              <tbody>
                {compare.map((c) => (
                  <tr key={c.vehicle.config_id} className="border-b">
                    <td>{c.vehicle.make} {c.vehicle.model} {c.vehicle.variant}</td>
                    <td className="text-right">{num(c.result.monthly_cost)}</td>
                    <td className="text-right">{num(c.result.ownership_cost_total)}</td>
                    <td className="text-right">{c.result.ownership_cost_per_km != null ? `${c.result.ownership_cost_per_km.toFixed(2)}` : "–"}</td>
                    <td className="text-right"><button type="button" onClick={() => setCompare((p) => p.filter((x) => x !== c))} className="text-red-700 underline">entfernen</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {result && selected && (
        <section id="receipt" className="receipt mt-6 rounded border bg-white p-4 print:block" aria-label="Druckbare Quittung">
          <h2 className="text-lg font-bold">Kostenquittung (A4, Demo)</h2>
          <div className="text-sm text-slate-600">Erstellt: {new Date().toISOString().slice(0, 16).replace("T", " ")} · {DEMO_DISCLAIMER}</div>
          <table className="mt-2 w-full text-sm">
            <tbody>
              <tr className="border-b"><td>Fahrzeug</td><td className="text-right">{selected.make} {selected.model} {selected.variant} {selected.model_year ?? ""}</td></tr>
              <tr className="border-b"><td>Canonical ID</td><td className="break-all text-right">{selected.config_id}</td></tr>
              <tr className="border-b"><td>Kaufpreis</td><td className="text-right">{num(result.cost_breakdown.ownership?.purchase_price)}</td></tr>
              <tr className="border-b"><td>Jahreskilometer / Haltedauer</td><td className="text-right">{kmFmt.format(Number(inputs.annual_km))} km · {inputs.ownership_years} Jahre</td></tr>
              <tr className="border-b"><td>Strompreis</td><td className="text-right">{Number(inputs.electricity_price_eur_kwh).toFixed(2)} €/kWh</td></tr>
              <tr className="border-b"><td>Betriebskosten gesamt</td><td className="text-right">{num(result.operating_cost_total)}</td></tr>
              <tr className="border-b"><td>Restwert</td><td className="text-right">0,00 € (Händlerwert – nicht modelliert)</td></tr>
              <tr className="border-b font-semibold"><td>Gesamtkosten</td><td className="text-right">{num(result.ownership_cost_total)}</td></tr>
              <tr className="border-b"><td>Monatlich</td><td className="text-right">{num(result.ownership_monthly_cost)}</td></tr>
              <tr><td>Kosten je km</td><td className="text-right">{result.ownership_cost_per_km != null ? `${result.ownership_cost_per_km.toFixed(2)} €/km` : "–"}</td></tr>
            </tbody>
          </table>
          <p className="mt-2 text-xs">
            Diese Berechnung umfasst Kaufpreis und Betriebskosten bei 0 € Wiederverkauf. Abschreibung, Restwert und Finanzierung sind nicht enthalten; das Steuerpaket ist ein Entwurf.
            DEMONSTRATION – NICHT FÜR DEN KOMMERZIELLEN GEBRAUCH QUALIFIZIERT.
          </p>
        </section>
      )}
    </main>
  );
}
