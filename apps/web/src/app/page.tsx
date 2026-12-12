"use client";
import { type FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { modelYearOptions, variantLabel, variantsForYear } from "./vehicle-selection";

type PriceReference = { id: number | null; value: number; basis: string | null; date: string | null; vat_status: string | null };
type Price = { prefill: number | null; ambiguous: boolean; candidates: number[]; note: string; references?: PriceReference[] };
type ReferenceProfile = { case: string; gross_price_eur: number; own_weight_kg: number; maximum_mass_kg: number; continuous_power_kw: number; consumption_kwh_100km: number };
type Selector = { commercial: string; verified_eligible: number };
type MarketView = { price: Price; selector: Selector | null };
type Cfg = {
  ca_id: string | null; inventory_config_id: string; make: string; model: string; variant: string | null; model_year: number | null;
  in_master: boolean; blocker?: string; generation?: string | null; drivetrain?: string | null; reference_profile?: ReferenceProfile | null; values: Record<string, number | null>; markets: Record<"AT" | "DE", MarketView>;
};
type Check = { check: string; ok: boolean };
type Money = number | null | undefined;
type Estimate = {
  receipt: { label: string; inventory_config_id: string; market: string; input_origins: Record<string, string>;
    request: { registration_date: string; ownership_start: string; annual_km: number; years: number; electricity_tariff?: number } };
  tco: Record<string, number | string | boolean>;
  finance: { monthlyEur: Money; eurPerKm: Money; operatingTotalEur: Money; operatingMonthlyEur: Money; completeTotalEur: Money; depreciationEur: Money; interestEur: Money; feesEur: Money;
    acquisitionEur: Money; residualEur: Money; residualPct: number; financing: "cash" | "loan"; instalmentEur: Money; downPaymentEur: Money; instalmentCount: number; termMonths: number | null; settlementEur: Money; instalmentsPaidInPeriod: number; nominalRatePct: number | null; cashShortfallEur: Money };
  period: { years: number; months: number; km_total: number; annual_km: number };
  consistency: Check[]; report_sha256: string; receipt_sha256: string;
};
type Problem = { error: string; missing?: string[] };
type Outcome = { fp: string; result?: Estimate; problem?: Problem };

const INPUTS = [
  { key: "own_weight_kg", label: "Unladen weight (kg), uncertain", source: "at_own_weight_kg" },
  { key: "maximum_mass_kg", label: "Maximum permissible mass (kg)", source: "gross_vehicle_weight_kg" },
  { key: "continuous_power_kw", label: "Continuous motor power (kW)", source: "electric_continuous_power_kw" },
  { key: "consumption_kwh_100km", label: "WLTP consumption (kWh/100 km)", source: "wltp_consumption_kwh_100km" },
] as const;
const eur = (v: unknown) => (typeof v === "number" ? v.toLocaleString("de-AT", { style: "currency", currency: "EUR" }) : "–");

export default function Calculator() {
  const [items, setItems] = useState<Cfg[]>([]);
  const [loadError, setLoadError] = useState("");
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [modelYear, setModelYear] = useState("");
  const [id, setId] = useState("");
  const [profileUsed, setProfileUsed] = useState("");
  const [priceReference, setPriceReference] = useState("");
  const [market, setMarket] = useState<"AT" | "DE">("AT");
  const [mode, setMode] = useState<"new" | "used">("new");
  const [start, setStart] = useState("2026-12-15");
  const [firstReg, setFirstReg] = useState("2024-12-15");
  const [km, setKm] = useState("15000");
  const [years, setYears] = useState("4");
  const [tariff, setTariff] = useState("0.30");
  const [price, setPrice] = useState("");
  const [residual, setResidual] = useState("50");
  const [fin, setFin] = useState<"cash" | "loan">("cash");
  const [down, setDown] = useState("0");
  const [rate, setRate] = useState("4.5");
  const [term, setTerm] = useState("48");
  const [vals, setVals] = useState<Record<string, string>>({});
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [ack, setAck] = useState(false);
  const [touched, setTouched] = useState<string[]>([]);

  useEffect(() => {
    fetch("/api/shadow/configs")
      .then((r) => r.json())
      .then((d: { items?: Cfg[]; error?: string }) => {
        const list = d.items ?? [];
        if (!list.length) { setLoadError(d.error ?? "could not load configurations"); return; }
        setItems(list);
        const first = list.find((i) => i.make === "Tesla" && i.in_master) ?? list.find((i) => i.in_master) ?? list[0];
        setMake(first.make); setModel(first.model);
      })
      .catch(() => setLoadError("The gateway could not be reached; nothing is shown."));
  }, []);

  const makes = useMemo(() => Array.from(new Set(items.map((i) => i.make))), [items]);
  const models = useMemo(() => Array.from(new Set(items.filter((i) => i.make === make).map((i) => i.model))), [items, make]);
  const modelItems = useMemo(() => items.filter((i) => i.make === make && i.model === model), [items, make, model]);
  const modelYears = useMemo(() => modelYearOptions(modelItems), [modelItems]);
  const variants = useMemo(() => variantsForYear(modelItems, modelYear), [modelItems, modelYear]);
  const cfg = variants.find((i) => i.inventory_config_id === id);
  const m = cfg?.markets[market];

  useEffect(() => {
    if (!cfg) return;
    const next: Record<string, string> = {};
    for (const f of INPUTS) { const v = cfg.values[f.source]; next[f.key] = v == null ? "" : String(v); }
    const pf = cfg.markets[market].price.prefill;
    // The empty MY2026 stub has an explicit, independently exercised scenario reference.
    // It is not a ledger value and is never promoted to verified data.
    const demo = cfg.inventory_config_id === "tesla.model-3.highland.standard-rwd.my2026.bev" ? cfg.reference_profile : null;
    if (demo) {
      for (const f of INPUTS) next[f.key] = String(demo[f.key]);
    }
    setVals(next); setPrice(demo ? String(demo.gross_price_eur) : pf == null ? "" : String(pf));
    setProfileUsed(demo?.case ?? ""); setPriceReference(""); setTouched([]); setAck(false);
  }, [cfg, market]);

  const regDate = mode === "new" ? start : firstReg;
  // Every input that can change a figure is part of the fingerprint: a result is shown only while it still matches.
  const fp = JSON.stringify({ id, market, mode, start, regDate, km, years, tariff, price, residual, fin, ack, touched, down: fin === "loan" ? down : "", rate: fin === "loan" ? rate : "", term: fin === "loan" ? term : "", vals });
  const fpRef = useRef(fp);
  fpRef.current = fp;
  const seq = useRef(0);
  const clearVehicle = () => { seq.current += 1; setId(""); setVals({}); setPrice(""); setProfileUsed(""); setPriceReference(""); setTouched([]); setAck(false); setOutcome(null); };
  const loadProfile = () => {
    const profile = cfg?.reference_profile;
    if (!profile) return;
    seq.current += 1; setOutcome(null); setAck(false); setTouched([]); setPriceReference("");
    setProfileUsed(profile.case); setPrice(String(profile.gross_price_eur));
    setVals(Object.fromEntries(INPUTS.map((f) => [f.key, String(profile[f.key])])));
  };
  const restoreLedgerInputs = () => {
    if (!cfg) return;
    seq.current += 1; setOutcome(null); setAck(false); setTouched([]); setProfileUsed(""); setPriceReference("");
    const pf = cfg.markets[market].price.prefill;
    setPrice(pf == null ? "" : String(pf));
    setVals(Object.fromEntries(INPUTS.map((f) => [f.key, cfg.values[f.source] == null ? "" : String(cfg.values[f.source])])));
  };
  const shown = outcome && outcome.fp === fp ? outcome : null;
  const stale = outcome !== null && outcome.fp !== fp;

  const origin = (key: string, source: string) => {
    const inv = key === "price" ? m?.price.prefill : cfg?.values[source];
    const cur = key === "price" ? price : vals[key];
    if (cur === "" || cur == null) return "missing";
    if (touched.includes(key) || ack) return "entered or adopted by you";
    if (key === "price" && priceReference) return "selected ledger price reference, unverified";
    if (profileUsed) return `reference scenario ${profileUsed}, unverified assumption`;
    return inv != null && Number(inv) === Number(cur) ? "research reference value, unverified" : "entered by you";
  };
  const touch = (key: string) => setTouched((t) => (t.includes(key) ? t : [...t, key]));
  const missingNow = [...INPUTS.filter((f) => !vals[f.key]).map((f) => f.label), ...(price ? [] : ["Gross purchase price (EUR)"])];

  async function calculate(e: FormEvent) {
    e.preventDefault();
    const mine = ++seq.current;
    const sent = fp;
    setOutcome(null);
    if (!cfg?.in_master) { setOutcome({ fp: sent, problem: { error: "Select a model year and a calculable variant first." } }); return; }
    if (!ack) { setOutcome({ fp: sent, problem: { error: "Please tick the acknowledgement: the vehicle inputs, above all the unladen weight, are unverified assumptions." } }); return; }
    const finance = fin === "cash" ? { type: "cash", residual_pct: Number(residual) }
      : { type: "loan", residual_pct: Number(residual), down_payment_eur: Number(down), rate_pct: Number(rate), term_months: Number(term) };
    const settle = (o: Outcome) => { if (mine === seq.current && sent === fpRef.current) setOutcome(o); };
    try {
      const res = await fetch("/api/shadow/estimate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
        ca_id: cfg?.ca_id, market, inputs: { ...vals, gross_price_eur: price }, acknowledged_uncertain_inputs: true,
        confirmed_fields: ["gross_price_eur", ...INPUTS.map((f) => f.key)], // the acknowledgement is the operator's explicit adoption of every value shown
        scenario: { registration_date: regDate, ownership_start: start, annual_km: km, years, electricity_tariff: tariff }, finance }) });
      const body = await res.json();
      settle(res.ok ? { fp: sent, result: body as Estimate } : { fp: sent, problem: body as Problem });
    } catch {
      settle({ fp: sent, problem: { error: "Network failure: no figures were produced." } });
    }
  }

  if (loadError) return <main><p role="alert">Error: {loadError}</p></main>;
  const result = shown?.result;
  const problem = shown?.problem;
  return (
    <main>
      <div className="banner">SHADOW TEST — research data, not verified. Every result is a labelled user assumption: no identity, price, availability or statutory value is confirmed.</div>
      <h1>Vehicle ownership cost</h1>
      <p className="tag" data-testid="catalogue-count">{items.filter((i) => i.make === "Tesla").length} Tesla research configurations ({items.filter((i) => i.make === "Tesla" && i.in_master).length} permit manual inputs, {items.filter((i) => i.make === "Tesla" && !i.in_master).length} blocked and shown with the reason). {items.length} configurations in all.</p>
      <form onSubmit={calculate} data-testid="form">
        <fieldset><legend>Vehicle</legend>
          <div className="grid">
            <label>Manufacturer<select name="make" value={make} onChange={(e) => { const mk = e.target.value; const first = items.find((i) => i.make === mk); if (!first) return; clearVehicle(); setMake(mk); setModel(first.model); setModelYear(""); }}>{makes.map((x) => <option key={x}>{x}</option>)}</select></label>
            <label>Model<select name="model" value={model} onChange={(e) => { clearVehicle(); setModel(e.target.value); setModelYear(""); }}>{models.map((x) => <option key={x}>{x}</option>)}</select></label>
            <label>Model year<select name="model_year" value={modelYear} disabled={!modelYears.length} onChange={(e) => { clearVehicle(); setModelYear(e.target.value); }}><option value="" disabled>Select model year</option>{modelYears.map((y) => <option key={y} value={y}>{y === "unknown" ? "Unknown year — research only" : y}</option>)}</select></label>
            <label>Variant<select name="variant" value={id} disabled={!modelYear || !variants.length} onChange={(e) => { clearVehicle(); setId(e.target.value); }}><option value="" disabled>Select variant</option>{variants.map((v) => <option key={v.inventory_config_id} value={v.inventory_config_id}>{variantLabel(v, variants)}</option>)}</select></label>
          </div>
          {modelYear === "unknown" && <p className="tag">Undated research records: these are not presumed to be a particular model year.</p>}
          {cfg?.reference_profile && <p data-testid="reference-profile" className="tag">{profileUsed ? `Reference scenario ${profileUsed} loaded. Values are documented hypothetical inputs, not verified ledger values or market quotations. ` : "A complete, previously exercised reference scenario is available for this exact research record. "}<button type="button" onClick={profileUsed ? restoreLedgerInputs : loadProfile}>{profileUsed ? "Use ledger inputs instead" : "Load complete reference inputs"}</button></p>}
          {cfg && <p className="tag" data-testid="identity">Inventory ID {cfg.inventory_config_id} · MASTER ID {cfg.ca_id ?? "none"} · research identity, not accepted · price reference: {m?.selector?.commercial ?? "none"} (not an availability statement) · verified: {m?.selector?.verified_eligible ? "yes" : "no"}</p>}
          {cfg && !cfg.in_master && <p role="alert" className="missing" data-testid="blocker">{cfg.blocker}</p>}
        </fieldset>
        <fieldset><legend>Scenario</legend>
          <div className="grid">
            <div><div className="tag">Country</div><div className="seg"><button type="button" aria-pressed={market === "AT"} onClick={() => setMarket("AT")}>Austria</button><button type="button" aria-pressed={market === "DE"} onClick={() => setMarket("DE")}>Germany</button></div></div>
            <div><div className="tag">Vehicle</div><div className="seg"><button type="button" aria-pressed={mode === "new"} onClick={() => setMode("new")}>New</button><button type="button" aria-pressed={mode === "used"} onClick={() => setMode("used")}>Used</button></div></div>
            <label>Ownership start<input name="ownership_start" value={start} onChange={(e) => setStart(e.target.value)} /></label>
            {mode === "used" && <label>First registration<input name="registration_date" value={firstReg} onChange={(e) => setFirstReg(e.target.value)} /></label>}
            <label>Annual mileage (km)<input name="annual_km" value={km} onChange={(e) => setKm(e.target.value)} /></label>
            <label>Ownership duration (years)<input name="years" value={years} onChange={(e) => setYears(e.target.value)} /></label>
            <label>Electricity tariff (EUR/kWh)<input name="electricity_tariff" value={tariff} onChange={(e) => setTariff(e.target.value)} /></label>
          </div>
        </fieldset>
        <fieldset><legend>Purchase, depreciation and financing</legend>
          <div className="grid">
            <label>Gross purchase price (EUR) <span className={origin("price", "") === "missing" ? "missing" : "tag"}>{origin("price", "")}</span><input name="gross_price_eur" value={price} onChange={(e) => { touch("price"); setPrice(e.target.value); }} /></label>
            <label>Residual value after the period (% of price)<input name="residual_pct" value={residual} onChange={(e) => setResidual(e.target.value)} /></label>
            <div><div className="tag">Financing</div><div className="seg"><button type="button" aria-pressed={fin === "cash"} onClick={() => setFin("cash")}>Cash</button><button type="button" aria-pressed={fin === "loan"} onClick={() => setFin("loan")}>Loan</button></div></div>
            {fin === "loan" && <><label>Down payment (EUR)<input name="down_payment_eur" value={down} onChange={(e) => setDown(e.target.value)} /></label><label>Nominal rate (% p.a.)<input name="rate_pct" value={rate} onChange={(e) => setRate(e.target.value)} /></label><label>Term (months)<input name="term_months" value={term} onChange={(e) => setTerm(e.target.value)} /></label></>}
          </div>
          {cfg && !!m?.price.references?.length && <label>Recorded prices — {market}, this exact research configuration<select name="price_reference" value={priceReference} onChange={(e) => { const key = e.target.value; setPriceReference(key); const p = m.price.references?.find((r, i) => String(r.id ?? i) === key); if (p) { setPrice(String(p.value)); setAck(false); touch("price"); } }}><option value="">Choose a recorded price as your assumption</option>{m.price.references.map((p, i) => <option key={String(p.id ?? i)} value={String(p.id ?? i)}>{eur(p.value)} · {p.basis?.replaceAll("_", " ") ?? "basis unknown"} · {p.date ?? "date unknown"} · {p.vat_status ?? "VAT status not recorded"}</option>)}</select><span className="tag">Historical list and other observations are not current or used-car quotations. Check the recorded date and basis before adoption.</span></label>}
          {m?.price.ambiguous && <p className="missing">Competing list prices {m.price.candidates.join(" / ")}: choose one yourself.</p>}
          {m && !m.price.prefill && !m.price.ambiguous && !profileUsed && <p className="tag">Price: {m.price.note}.</p>}
        </fieldset>
        {cfg?.in_master && <fieldset data-testid="inputs"><legend>Vehicle inputs for the engine</legend>
          <p className="tag">Prefilled values are research reference values, not statutory evidence and not confirmed by anyone. A value counts as entered by you only after you type or change it. Fields marked missing must be supplied by you.</p>
          <div className="grid">{INPUTS.map((f) => <label key={f.key}>{f.label} <span className={origin(f.key, f.source) === "missing" ? "missing" : "tag"}>{origin(f.key, f.source)}</span><input name={f.key} value={vals[f.key] ?? ""} onChange={(e) => { touch(f.key); setVals({ ...vals, [f.key]: e.target.value }); }} /></label>)}</div>
          <p data-testid="missing-list" className={missingNow.length ? "missing" : "tag"}>{missingNow.length ? `Missing inputs: ${missingNow.join(", ")}` : "All engine inputs present (still unverified)."}</p>
          <label className="ack"><input type="checkbox" name="ack_uncertain" checked={ack} onChange={(e) => setAck(e.target.checked)} /> I adopt the vehicle inputs shown as my own assumptions and understand that they, above all the unladen weight, are unverified. Austrian statutory unladen weight (certificate of conformity mass minus 75 kg) has not been established for this vehicle, so the motor-related tax is indicative only.</label>
          <button className="primary" type="submit">Calculate</button>
        </fieldset>}
      </form>
      {stale && <p role="status" data-testid="stale">Inputs changed since the last calculation: the previous figures are hidden. Calculate again.</p>}
      {problem && <section role="alert" data-testid="blocked"><h2>No figures shown</h2><p>{problem.error}{problem.missing ? `: ${problem.missing.join(", ")}` : ""}</p></section>}
      {result && (<section data-testid="result">
        <h2>Ownership cost over {result.period.years} years ({result.period.months} months)</h2><p className="tag">Illustrative estimate based on your assumptions. Not verified, not a quotation.</p>
        <div className="metrics">
          <div className="metric">Economic cost per month<b data-testid="monthly">{eur(result.finance.monthlyEur)}</b></div>
          <div className="metric">Cost per kilometre<b data-testid="perkm">{typeof result.finance.eurPerKm === "number" ? result.finance.eurPerKm.toFixed(2) : "–"} €</b></div>
          <div className="metric">Operating costs ({result.period.years} years)<b data-testid="operating">{eur(result.finance.operatingTotalEur)}</b></div>
          <div className="metric">Total economic cost<b data-testid="economic">{eur(result.finance.completeTotalEur)}</b></div>
        </div>
        <table><tbody>
          <tr><td>Purchase price</td><td data-testid="acquisition">{eur(result.finance.acquisitionEur)}</td></tr>
          <tr><td>Residual value after {result.period.years} years ({result.finance.residualPct}% of the price)</td><td data-testid="residual">{eur(result.finance.residualEur)}</td></tr>
          <tr><td>Depreciation (price minus residual value)</td><td data-testid="depreciation">{eur(result.finance.depreciationEur)}</td></tr>
          <tr><td>Financing</td><td data-testid="financing">{result.finance.financing === "loan" ? `Loan: down payment ${eur(result.finance.downPaymentEur)}, ${result.finance.instalmentsPaidInPeriod} instalments of ${eur(result.finance.instalmentEur)} paid during your ${result.period.months} months of ownership (loan term ${result.finance.termMonths} months), interest paid ${eur(result.finance.interestEur)}; nominal rate ${result.finance.nominalRatePct}%${(result.finance.settlementEur ?? 0) > 0 ? ((result.finance.cashShortfallEur ?? 0) > 0 ? `; the remaining loan balance of ${eur(result.finance.settlementEur)} exceeds the assumed sale proceeds of ${eur(result.finance.residualEur)}: CASH SHORTFALL of ${eur(result.finance.cashShortfallEur)} to pay when you sell` : `; the remaining loan balance of ${eur(result.finance.settlementEur)} is settled from the sale proceeds and is repayment, not an extra cost`) : ""}` : "Cash purchase, no interest or fees"}</td></tr>
          <tr><td>Electricity</td><td>{eur(result.tco.energy_5y_eur)}</td></tr>
          <tr><td>Insurance</td><td>{eur(result.tco.insurance_5y_eur)}</td></tr>
          <tr><td>Maintenance</td><td>{eur(result.tco.maintenance_5y_eur)}</td></tr>
          <tr><td>Tyres</td><td>{eur(result.tco.tyres_5y_eur)}</td></tr>
          <tr><td>Inspection</td><td>{eur(result.tco.inspection_5y_eur)}</td></tr>
          <tr><td>Motor-related tax</td><td data-testid="tax">{eur(result.tco.motor_tax_horizon_eur)}</td></tr>
        </tbody></table>
        <p className="tag">The monthly economic cost is the total spread over {result.period.months} months. {result.finance.financing === "loan" ? "It is not the loan instalment." : "A cash purchase has no monthly payment."} Insurance, maintenance, tyres, inspection and tax are draft policy assumptions of the calculation engine ({String(result.tco.country_pack)}), not sourced values.</p>
        <p><a data-testid="report-link" href={`/api/shadow/report/${result.report_sha256}`} target="_blank" rel="noreferrer">Open the one-page A4 summary</a></p>
        <details><summary>Technical audit</summary>
          <h3>Origin of the vehicle inputs</h3><ul data-testid="origins">{INPUTS.map((f) => <li key={f.key}>{f.label}: {String(result.receipt.input_origins[f.key])}</li>)}<li>Purchase price: {String(result.receipt.input_origins.gross_price_eur)}</li></ul>
          <p>{result.receipt.inventory_config_id} · {result.receipt.market} · registered {result.receipt.request.registration_date} · start {result.receipt.request.ownership_start} · {result.receipt.request.annual_km} km a year · {result.receipt.request.years} years · tariff {result.receipt.request.electricity_tariff}</p>
          <ul data-testid="consistency">{result.consistency.map((x) => <li key={x.check}>OK — {x.check}</li>)}</ul>
          <p><a data-testid="receipt-link" href={`/api/shadow/report/${result.receipt_sha256}`} target="_blank" rel="noreferrer">Open the technical audit receipt</a> · SHA-256 {result.receipt_sha256}</p>
        </details>
      </section>)}
    </main>
  );
}
