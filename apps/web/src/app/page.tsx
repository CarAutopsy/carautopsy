"use client";
import { type FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { MakePicker } from "../components/MakePicker";
import { VehicleSearch } from "./vehicle-search";
import { CompareVehicles, VehicleFinder } from "./vehicle-finder";
import { Desktop, Dock, MenuBar, Win } from "./desktop";
import { BdpBadge } from "../lib/bdp";
import { formatEur } from "../lib/format";
import { useLang } from "./lang";
import { LATEST_MODEL_YEAR, modelYearKey, modelYearOptions, variantLabel, variantsForYear, yearOf } from "./vehicle-selection";

type PriceReference = { id: number | null; value: number; basis: string | null; date: string | null; vat_status: string | null };
type Price = { prefill: number | null; ambiguous: boolean; candidates: number[]; note: string; tier: string | null; basis: string | null; date: string | null; source_market?: string | null; references?: PriceReference[] };
type ReferenceProfile = { case: string; gross_price_eur: number; own_weight_kg: number; maximum_mass_kg: number; continuous_power_kw: number; consumption_kwh_100km: number };
type Selector = { commercial: string; verified_eligible: number };
type MarketView = { price: Price; selector: Selector | null };
type Cfg = {
  ca_id: string | null; inventory_config_id: string; make: string; model: string; variant: string | null; model_year: number | null; model_year_from?: number | null; model_year_to?: number | null;
  in_master: boolean; blocker?: string; generation?: string | null; drivetrain?: string | null; reference_profile?: ReferenceProfile | null; market_status?: string | null; values: Record<string, number | null>; derived?: Record<string, string>; markets: Record<"AT" | "DE", MarketView>;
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
const yk = modelYearKey;
const yearLabel = (k: string) => (k === "unknown" ? "Year not stated in the ledger" : k);

export default function Calculator() {
  const lang = useLang();
  const eur = (v: unknown) => formatEur(v, lang);
  const [items, setItems] = useState<Cfg[]>([]);
  const [latest, setLatest] = useState(LATEST_MODEL_YEAR);  // the gateway's as-of year closes open model-year spans
  const [loadError, setLoadError] = useState("");
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [year, setYear] = useState("");  // "2025", or "unknown" for records that state no model year
  const [id, setId] = useState("");
  const [profileUsed, setProfileUsed] = useState("");  // reference scenario loaded by the operator, e.g. FIRST-03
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
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [compareOpen, setCompareOpen] = useState(false);
  const [compareRun, setCompareRun] = useState(0);

  useEffect(() => {
    fetch("/api/shadow/configs")
      .then((r) => r.json())
      .then((d: { items?: Cfg[]; error?: string; as_of?: string }) => {
        const list = d.items ?? [];
        if (!list.length) { setLoadError(d.error ?? "could not load configurations"); return; }
        const ly = yearOf(d.as_of); setLatest(ly);
        setItems(list);
        const first = list.find((i) => i.make === "Tesla" && i.in_master) ?? list.find((i) => i.in_master) ?? list[0];
        setMake(first.make); setModel(first.model); setYear(yk(first, ly)); setId(first.inventory_config_id);
      })
      .catch(() => setLoadError("The gateway could not be reached; nothing is shown."));
  }, []);

  const makes = useMemo(() => Array.from(new Set(items.map((i) => i.make))), [items]);
  const models = useMemo(() => Array.from(new Set(items.filter((i) => i.make === make).map((i) => i.model))), [items, make]);
  const modelItems = useMemo(() => items.filter((i) => i.make === make && i.model === model), [items, make, model]);
  const yearOptions = useMemo(() => modelYearOptions(modelItems, latest), [modelItems, latest]);
  const variants = useMemo(() => variantsForYear(modelItems, year, latest), [modelItems, year, latest]);
  const cfg = items.find((i) => i.inventory_config_id === id);
  const m = cfg?.markets[market];

  useEffect(() => {
    if (!cfg) return;
    const next: Record<string, string> = {};
    for (const f of INPUTS) { const v = cfg.values[f.source]; next[f.key] = v == null ? "" : String(v); }
    const pf = cfg.markets[market].price.prefill;
    setVals(next); setPrice(pf == null ? "" : String(pf)); setTouched([]); setProfileUsed("");
  }, [cfg, market]);

  const regDate = mode === "new" ? start : firstReg;
  // Every input that can change a figure is part of the fingerprint: a result is shown only while it still matches.
  const fp = JSON.stringify({ id, market, mode, start, regDate, km, years, tariff, price, residual, fin, ack, touched, profileUsed, down: fin === "loan" ? down : "", rate: fin === "loan" ? rate : "", term: fin === "loan" ? term : "", vals });
  const fpRef = useRef(fp);
  fpRef.current = fp;
  const seq = useRef(0);
  const shown = outcome && outcome.fp === fp ? outcome : null;
  const stale = outcome !== null && outcome.fp !== fp;

  const origin = (key: string, source: string) => {
    const inv = key === "price" ? m?.price.prefill : cfg?.values[source];
    const cur = key === "price" ? price : vals[key];
    if (cur === "" || cur == null) return "missing";
    if (touched.includes(key) || ack) return "entered or adopted by you";
    if (profileUsed) return `reference scenario ${profileUsed}, unverified assumption`;
    const derivedNote = key === "price" ? undefined : cfg?.derived?.[source];
    if (inv != null && Number(inv) === Number(cur)) return derivedNote ?? "research reference value, unverified";
    return "entered by you";
  };
  const loadProfile = () => {  // a documented, previously exercised hypothetical scenario: not ledger data, not a quotation
    const pr = cfg?.reference_profile;
    if (!pr) return;
    setPrice(String(pr.gross_price_eur)); setVals(Object.fromEntries(INPUTS.map((f) => [f.key, String(pr[f.key])])));
    setProfileUsed(pr.case); setTouched([]); setAck(false); setOutcome(null);
  };
  const touch = (key: string) => setTouched((t) => (t.includes(key) ? t : [...t, key]));
  const pickMake = (mk: string) => {
    const first = items.find((i) => i.make === mk);
    if (!first) return;
    setMake(mk); setModel(first.model); setYear(yk(first, latest)); setId(first.inventory_config_id);
  };
  const missingNow = [...INPUTS.filter((f) => !vals[f.key]).map((f) => f.label), ...(price ? [] : ["Gross purchase price (EUR)"])];

  async function calculate(e: FormEvent) {
    e.preventDefault();
    const mine = ++seq.current;
    const sent = fp;
    setOutcome(null);
    if (!ack) { setOutcome({ fp: sent, problem: { error: "Please tick the acknowledgement: the vehicle inputs, above all the unladen weight, are unverified assumptions." } }); return; }
    const finance = fin === "cash" ? { type: "cash", residual_pct: Number(residual) }
      : { type: "loan", residual_pct: Number(residual), down_payment_eur: Number(down), rate_pct: Number(rate), term_months: Number(term) };
    const settle = (o: Outcome) => { if (mine === seq.current && sent === fpRef.current) setOutcome(o); };
    // When the comparison window is open, the A4 summary carries the same comparison rows; the gateway recalculates them with the same scenario.
    const comparison = compareOpen ? compareIds.map((cid) => items.find((i) => i.inventory_config_id === cid)?.ca_id).filter((c): c is string => !!c).slice(0, 3) : [];
    try {
      const res = await fetch("/api/shadow/estimate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
        ca_id: cfg?.ca_id, market, inputs: { ...vals, gross_price_eur: price }, acknowledged_uncertain_inputs: true,
        confirmed_fields: ["gross_price_eur", ...INPUTS.map((f) => f.key)], // the acknowledgement is the operator's explicit adoption of every value shown
        scenario: { registration_date: regDate, ownership_start: start, annual_km: km, years, electricity_tariff: tariff }, finance,
        ...(comparison.length ? { comparison_ca_ids: comparison } : {}) }) });
      const body = await res.json();
      settle(res.ok ? { fp: sent, result: body as Estimate } : { fp: sent, problem: body as Problem });
    } catch {
      settle({ fp: sent, problem: { error: "Network failure: no figures were produced." } });
    }
  }

  if (loadError) return <Desktop><MenuBar /><main className="desk"><Win id="error" title="Something went wrong" icon="⚠️" accent="red" wide><p role="alert">Error: {loadError}</p></Win></main></Desktop>;
  const result = shown?.result;
  const problem = shown?.problem;
  const scenario = { registration_date: regDate, ownership_start: start, annual_km: km, years, electricity_tariff: tariff, finance: fin === "cash" ? { type: "cash", residual_pct: Number(residual) } : { type: "loan", residual_pct: Number(residual), down_payment_eur: Number(down), rate_pct: Number(rate), term_months: Number(term) } };
  const toggleCompare = (cid: string) => setCompareIds((prev) => (prev.includes(cid) ? prev.filter((x) => x !== cid) : prev.length >= 3 ? prev : [...prev, cid]));
  const openCompare = () => {
    setCompareOpen(true);
    setCompareRun((n) => n + 1);
    requestAnimationFrame(() => requestAnimationFrame(() => document.getElementById("win-compare")?.scrollIntoView({ behavior: "smooth", block: "start" })));
  };
  return (
    <Desktop>
      <MenuBar market={market} onMarket={setMarket} />
      <main className="desk">
      <div className="banner toast" role="note"><span className="toast-icon" aria-hidden>🧪</span><span>SHADOW TEST — research data, not verified. Every result is a labelled user assumption: no identity, price, availability or statutory value is confirmed.</span></div>
      <div className="hero">
        <h1>Vehicle ownership cost</h1>
        <p className="tag" data-testid="catalogue-count">{items.length} research configurations across {new Set(items.map((i) => i.make)).size} brands ({items.filter((i) => i.in_master).length} can be estimated, {items.filter((i) => !i.in_master).length} blocked and shown with the reason). {items.length} configurations in all.</p>
      </div>
      <div className="windows finder-windows">
        <Win id="finder" title="Find a vehicle" icon="🔎" accent="teal" wide testid="finder-window">
          <VehicleFinder items={items} market={market} tariff={tariff} scenario={scenario} compareIds={compareIds} onToggleCompare={toggleCompare} onCompare={openCompare} onPick={(it) => {
            const full = items.find((x) => x.inventory_config_id === it.inventory_config_id);
            if (!full) return;
            setMake(full.make); setModel(full.model); setYear(yk(full, latest)); setId(full.inventory_config_id);
            requestAnimationFrame(() => document.getElementById("win-vehicle")?.scrollIntoView({ behavior: "smooth", block: "start" }));
          }} />
        </Win>
      </div>
      <form onSubmit={calculate} data-testid="form" className="windows">
        <Win id="vehicle" title="Vehicle" icon="🚗" accent="orange" wide>
        <fieldset><legend className="sr-only">Vehicle</legend>
          <VehicleSearch items={items} onPick={(it) => { setMake(it.make); setModel(it.model); setYear(yk(it, latest)); setId(it.inventory_config_id); }} />
          <div className="grid">
            {/* biome-ignore lint/a11y/noLabelWithoutControl: the label's control is the combobox button rendered inside <MakePicker> */}
            <label>Manufacturer<MakePicker label="Manufacturer" options={makes} value={make} onChange={pickMake} /></label>
            <label>Model<select name="model" value={model} onChange={(e) => { const md = e.target.value; const mine = items.filter((i) => i.make === make && i.model === md); const ys = modelYearOptions(mine, latest); const first = variantsForYear(mine, ys[0], latest)[0]; if (!first) return; setModel(md); setYear(ys[0]); setId(first.inventory_config_id); }}>{models.map((x) => <option key={x}>{x}</option>)}</select></label>
            <label>Model year<select name="model_year" value={year} onChange={(e) => { const y = e.target.value; const first = variantsForYear(modelItems, y, latest)[0]; if (!first) return; setYear(y); setId(first.inventory_config_id); }}>{yearOptions.map((y) => <option key={y} value={y}>{yearLabel(y)}</option>)}</select></label>
            <label>Variant<select name="variant" value={id} onChange={(e) => setId(e.target.value)}>{variants.map((v) => <option key={v.inventory_config_id} value={v.inventory_config_id}>{variantLabel(v, variants)}</option>)}</select></label>
          </div>
          {cfg && <p className="tag mono" data-testid="identity">Inventory ID {cfg.inventory_config_id} · MASTER ID {cfg.ca_id ?? "none"} · research identity, not accepted · verified: {m?.selector?.verified_eligible ? "yes" : "no"}</p>}
          {cfg?.reference_profile && <p className="tag" data-testid="reference-profile">A documented reference scenario ({cfg.reference_profile.case}) exists for this vehicle: hypothetical inputs, not ledger values or a quotation. <button type="button" className="chip" name="load_reference" onClick={loadProfile}>Load {cfg.reference_profile.case}</button>{profileUsed ? " Loaded." : ""}</p>}
          {cfg?.market_status === "used_market_only" && <p className="tag" data-testid="used-market-only" title="Model discontinued; no current new-car price. Last list price historical.">Nur Gebrauchtmarkt / Used market only</p>}
          {cfg && !cfg.in_master && <p role="alert" className="missing" data-testid="blocker">{cfg.blocker}</p>}
        </fieldset>
        </Win>
        <Win id="scenario" title="Scenario" icon="🗺️" accent="purple">
        <fieldset><legend className="sr-only">Scenario</legend>
          <div className="grid">
            
            <div><div className="tag">Vehicle</div><div className="seg"><button type="button" aria-pressed={mode === "new"} onClick={() => setMode("new")}>New</button><button type="button" aria-pressed={mode === "used"} onClick={() => setMode("used")}>Used</button></div></div>
            <label>Ownership start<input name="ownership_start" value={start} onChange={(e) => setStart(e.target.value)} /></label>
            <label className={mode === "used" ? undefined : "field-reserved"}>First registration<input name="registration_date" disabled={mode !== "used"} value={firstReg} onChange={(e) => setFirstReg(e.target.value)} /></label>
            <label>Annual mileage (km)<input name="annual_km" value={km} onChange={(e) => setKm(e.target.value)} /></label>
            <label>Ownership duration (years)<input name="years" value={years} onChange={(e) => setYears(e.target.value)} /></label>
            <label>Electricity tariff (EUR/kWh)<input name="electricity_tariff" value={tariff} onChange={(e) => setTariff(e.target.value)} /></label>
          </div>
        </fieldset>
        </Win>
        <Win id="money" title="Purchase, depreciation and financing" icon="💶" accent="green">
        <fieldset><legend className="sr-only">Purchase, depreciation and financing</legend>
          <div className="grid">
            <label>Gross purchase price (EUR) <span className={origin("price", "") === "missing" ? "missing" : "tag"}>{origin("price", "")}</span>{m?.price?.basis === "bdp" && <BdpBadge price={m.price} />}<input name="gross_price_eur" value={price} onChange={(e) => { touch("price"); setPrice(e.target.value); }} /></label>
            <label>Residual value after the period (% of price)<input name="residual_pct" value={residual} onChange={(e) => setResidual(e.target.value)} /></label>
            <div><div className="tag">Financing</div><div className="seg"><button type="button" aria-pressed={fin === "cash"} onClick={() => setFin("cash")}>Cash</button><button type="button" aria-pressed={fin === "loan"} onClick={() => setFin("loan")}>Loan</button></div></div>
            <label className={fin === "loan" ? undefined : "field-reserved"}>Down payment (EUR)<input name="down_payment_eur" disabled={fin !== "loan"} value={down} onChange={(e) => setDown(e.target.value)} /></label><label className={fin === "loan" ? undefined : "field-reserved"}>Nominal rate (% p.a.)<input name="rate_pct" disabled={fin !== "loan"} value={rate} onChange={(e) => setRate(e.target.value)} /></label><label className={fin === "loan" ? undefined : "field-reserved"}>Term (months)<input name="term_months" disabled={fin !== "loan"} value={term} onChange={(e) => setTerm(e.target.value)} /></label>
          </div>
          {m?.price.ambiguous && <p className="missing">Competing values {m.price.candidates.map((c) => eur(c)).join(" / ")} ({m.price.note}).</p>}
          {m && !m.price.ambiguous && <p className={m.price.prefill ? "tag" : "missing"} data-testid="price-source">Price: {m.price.basis === "bdp" ? m.price.note.replace(/^gross list price\b/, "best deterministic price") : m.price.note}.</p>}
        </fieldset>
        </Win>
        {cfg?.in_master && <Win id="inputs" title="Vehicle inputs for the engine" icon="⚙️" accent="teal" testid="inputs" wide>
        <fieldset><legend className="sr-only">Vehicle inputs for the engine</legend>
          <p className="tag">Prefilled values are research reference values, not statutory evidence and not confirmed by anyone. A value counts as entered by you only after you type or change it. Fields marked missing must be supplied by you.</p>
          <div className="grid">{INPUTS.map((f) => <label key={f.key}>{f.label} <span className={origin(f.key, f.source) === "missing" ? "missing" : "tag"}>{origin(f.key, f.source) === "missing" ? "missing: not in the ledger for this vehicle, enter it" : origin(f.key, f.source)}</span><input name={f.key} value={vals[f.key] ?? ""} onChange={(e) => { touch(f.key); setVals({ ...vals, [f.key]: e.target.value }); }} /></label>)}</div>
          <p data-testid="missing-list" className={missingNow.length ? "missing" : "tag ok"}>{missingNow.length ? `Missing inputs: ${missingNow.join(", ")}` : "All engine inputs present (still unverified)."}</p>
          <label className="ack"><input type="checkbox" name="ack_uncertain" checked={ack} onChange={(e) => setAck(e.target.checked)} /> I adopt the vehicle inputs shown as my own assumptions and understand that they, above all the unladen weight, are unverified. Austrian statutory unladen weight (certificate of conformity mass minus 75 kg) has not been established for this vehicle, so the motor-related tax is indicative only.</label>
          <button className="primary" type="submit" data-testid="calculate" disabled={!ack} aria-describedby={ack ? undefined : "ack-hint"}>Calculate</button>
          {!ack && <span className="tag calc-hint" id="ack-hint" data-testid="ack-hint">Tick the box above to calculate.</span>}
        </fieldset>
        </Win>}
      </form>
      {stale && <p role="status" className="toast info" data-testid="stale">Inputs changed since the last calculation: the previous figures are hidden. Calculate again.</p>}
      {problem && <section role="alert" className="win accent-red wide alert-win" data-testid="blocked"><div className="titlebar"><span className="lights"><i className="light red" /><i className="light yellow" /><i className="light green" /></span><span className="wintitle"><span aria-hidden>🚫</span> No result</span></div><div className="winbody"><h2>No figures shown</h2><p>{problem.error}{problem.missing ? `: ${problem.missing.join(", ")}` : ""}</p></div></section>}
      {result && (<Win id="result" title="Your result" icon="📊" accent="pink" wide testid="result" openOn={result.report_sha256}>
        <h2>Ownership cost over {result.period.years} years ({result.period.months} months)</h2><p className="tag">Illustrative estimate based on your assumptions. Not verified, not a quotation.</p>
        <div className="metrics">
          <div className="metric m1">Economic cost per month<b data-testid="monthly">{eur(result.finance.monthlyEur)}</b></div>
          <div className="metric m2">Cost per kilometre<b data-testid="perkm">{eur(result.finance.eurPerKm)}</b></div>
          <div className="metric m3">Operating costs ({result.period.years} years)<b data-testid="operating">{eur(result.finance.operatingTotalEur)}</b></div>
          <div className="metric m4">Total economic cost<b data-testid="economic">{eur(result.finance.completeTotalEur)}</b></div>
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
        <p><a className="chip" data-testid="report-link" href={`/api/shadow/report/${result.report_sha256}`} target="_blank" rel="noreferrer">📄 Open the one-page A4 summary</a></p>
        <details><summary>Technical audit</summary>
          <h3>Origin of the vehicle inputs</h3><ul data-testid="origins">{INPUTS.map((f) => <li key={f.key}>{f.label}: {String(result.receipt.input_origins[f.key])}</li>)}<li>Purchase price: {String(result.receipt.input_origins.gross_price_eur)}</li></ul>
          <p className="mono">{result.receipt.inventory_config_id} · {result.receipt.market} · registered {result.receipt.request.registration_date} · start {result.receipt.request.ownership_start} · {result.receipt.request.annual_km} km a year · {result.receipt.request.years} years · tariff {result.receipt.request.electricity_tariff}</p>
          <ul data-testid="consistency">{result.consistency.map((x) => <li key={x.check}>OK — {x.check}</li>)}</ul>
          <p><a data-testid="receipt-link" href={`/api/shadow/report/${result.receipt_sha256}`} target="_blank" rel="noreferrer">Open the technical audit receipt</a> · <span className="mono">SHA-256 {result.receipt_sha256}</span></p>
        </details>
      </Win>)}
      {compareOpen && compareIds.length >= 2 && (<Win id="compare" title="Compare vehicles" icon="⚖️" accent="teal" wide testid="compare" openOn={String(compareRun)}>
        <CompareVehicles items={items} market={market} scenario={scenario} ids={compareIds} />
      </Win>)}
      </main>
      <Dock items={[
        { id: "finder", icon: "🔎", label: "Find a vehicle" }, { id: "vehicle", icon: "🚗", label: "Vehicle" }, { id: "scenario", icon: "🗺️", label: "Scenario" },
        { id: "money", icon: "💶", label: "Purchase and financing" }, { id: "inputs", icon: "⚙️", label: "Engine inputs", show: !!cfg?.in_master },
        { id: "result", icon: "📊", label: "Result", show: !!result },
        { id: "compare", icon: "⚖️", label: "Compare vehicles", show: compareOpen && compareIds.length >= 2 },
      ]} />
    </Desktop>
  );
}
