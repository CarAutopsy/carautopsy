"use client";
import { type FormEvent, useEffect, useMemo, useRef, useState } from "react";

type Price = { prefill: number | null; ambiguous: boolean; candidates: number[]; note: string };
type Selector = { commercial: string; verified_eligible: number };
type MarketView = { price: Price; selector: Selector | null };
type Cfg = {
  ca_id: string | null; inventory_config_id: string; make: string; model: string; variant: string | null; model_year: number | null;
  in_master: boolean; blocker?: string; values: Record<string, number | null>; markets: Record<"AT" | "DE", MarketView>;
};
type Check = { check: string; ok: boolean };
type Money = number | null | undefined;
type Estimate = {
  receipt: { label: string; inventory_config_id: string; market: string; input_origins: Record<string, string>;
    request: { registration_date: string; ownership_start: string; annual_km: number; years: number; electricity_tariff?: number } };
  tco: Record<string, number | string | boolean>;
  finance: { monthlyEur: Money; eurPerKm: Money; operatingTotalEur: Money; completeTotalEur: Money; depreciationEur: Money; interestEur: Money; feesEur: Money };
  consistency: Check[]; report_sha256: string;
};
type Problem = { error: string; missing?: string[] };
type Outcome = { fp: string; result?: Estimate; problem?: Problem };

const INPUTS = [
  { key: "own_weight_kg", label: "Own weight (kg)", source: "at_own_weight_kg" },
  { key: "maximum_mass_kg", label: "Maximum permissible mass (kg)", source: "gross_vehicle_weight_kg" },
  { key: "continuous_power_kw", label: "Continuous power (kW)", source: "electric_continuous_power_kw" },
  { key: "consumption_kwh_100km", label: "WLTP consumption (kWh/100 km)", source: "wltp_consumption_kwh_100km" },
] as const;
const eur = (v: unknown) => (typeof v === "number" ? v.toLocaleString("de-AT", { style: "currency", currency: "EUR" }) : "–");

export default function Calculator() {
  const [items, setItems] = useState<Cfg[]>([]);
  const [loadError, setLoadError] = useState("");
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [id, setId] = useState("");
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

  useEffect(() => {
    fetch("/api/shadow/configs")
      .then((r) => r.json())
      .then((d: { items?: Cfg[]; error?: string }) => {
        const list = d.items ?? [];
        if (!list.length) { setLoadError(d.error ?? "could not load configurations"); return; }
        setItems(list);
        const first = list.find((i) => i.in_master) ?? list[0];
        setMake(first.make); setModel(first.model); setId(first.inventory_config_id);
      })
      .catch(() => setLoadError("The gateway could not be reached; nothing is shown."));
  }, []);

  const makes = useMemo(() => Array.from(new Set(items.map((i) => i.make))), [items]);
  const models = useMemo(() => Array.from(new Set(items.filter((i) => i.make === make).map((i) => i.model))), [items, make]);
  const variants = useMemo(() => items.filter((i) => i.make === make && i.model === model), [items, make, model]);
  const cfg = items.find((i) => i.inventory_config_id === id);
  const m = cfg?.markets[market];

  useEffect(() => {
    if (!cfg) return;
    const next: Record<string, string> = {};
    for (const f of INPUTS) { const v = cfg.values[f.source]; next[f.key] = v == null ? "" : String(v); }
    const pf = cfg.markets[market].price.prefill;
    setVals(next); setPrice(pf == null ? "" : String(pf));
  }, [cfg, market]);

  const regDate = mode === "new" ? start : firstReg;
  // Every input that can change a figure is part of the fingerprint: a result is shown only while it still matches.
  const fp = JSON.stringify({ id, market, mode, start, regDate, km, years, tariff, price, residual, fin, down: fin === "loan" ? down : "", rate: fin === "loan" ? rate : "", term: fin === "loan" ? term : "", vals });
  const fpRef = useRef(fp);
  fpRef.current = fp;
  const seq = useRef(0);
  const shown = outcome && outcome.fp === fp ? outcome : null;
  const stale = outcome !== null && outcome.fp !== fp;

  const origin = (key: string, source: string) => {
    const inv = key === "price" ? m?.price.prefill : cfg?.values[source];
    const cur = key === "price" ? price : vals[key];
    if (cur === "" || cur == null) return "missing";
    return inv != null && Number(inv) === Number(cur) ? "inventory observation, unaccepted" : "operator-supplied";
  };
  const missingNow = [...INPUTS.filter((f) => !vals[f.key]).map((f) => f.label), ...(price ? [] : ["Gross purchase price (EUR)"])];

  async function calculate(e: FormEvent) {
    e.preventDefault();
    const mine = ++seq.current;
    const sent = fp;
    setOutcome(null);
    const finance = fin === "cash" ? { type: "cash", residual_pct: Number(residual) }
      : { type: "loan", residual_pct: Number(residual), down_payment_eur: Number(down), rate_pct: Number(rate), term_months: Number(term) };
    const settle = (o: Outcome) => { if (mine === seq.current && sent === fpRef.current) setOutcome(o); };
    try {
      const res = await fetch("/api/shadow/estimate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
        ca_id: cfg?.ca_id, market, inputs: { ...vals, gross_price_eur: price },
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
      <form onSubmit={calculate} data-testid="form">
        <fieldset><legend>Vehicle ({items.length} research configurations)</legend>
          <div className="grid">
            <label>Manufacturer<select name="make" value={make} onChange={(e) => { const mk = e.target.value; const first = items.find((i) => i.make === mk); if (!first) return; setMake(mk); setModel(first.model); setId(first.inventory_config_id); }}>{makes.map((x) => <option key={x}>{x}</option>)}</select></label>
            <label>Model<select name="model" value={model} onChange={(e) => { const md = e.target.value; const first = items.find((i) => i.make === make && i.model === md); if (!first) return; setModel(md); setId(first.inventory_config_id); }}>{models.map((x) => <option key={x}>{x}</option>)}</select></label>
            <label>Variant<select name="variant" value={id} onChange={(e) => setId(e.target.value)}>{variants.map((v) => <option key={v.inventory_config_id} value={v.inventory_config_id}>{v.variant || v.inventory_config_id}{v.model_year ? ` (${v.model_year})` : ""}{v.in_master ? "" : " — blocked"}</option>)}</select></label>
          </div>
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
            <label>Gross purchase price (EUR) <span className={origin("price", "") === "missing" ? "missing" : "tag"}>{origin("price", "")}</span><input name="gross_price_eur" value={price} onChange={(e) => setPrice(e.target.value)} /></label>
            <label>Residual value after the period (% of price)<input name="residual_pct" value={residual} onChange={(e) => setResidual(e.target.value)} /></label>
            <div><div className="tag">Financing</div><div className="seg"><button type="button" aria-pressed={fin === "cash"} onClick={() => setFin("cash")}>Cash</button><button type="button" aria-pressed={fin === "loan"} onClick={() => setFin("loan")}>Loan</button></div></div>
            {fin === "loan" && <><label>Down payment (EUR)<input name="down_payment_eur" value={down} onChange={(e) => setDown(e.target.value)} /></label><label>Nominal rate (% p.a.)<input name="rate_pct" value={rate} onChange={(e) => setRate(e.target.value)} /></label><label>Term (months)<input name="term_months" value={term} onChange={(e) => setTerm(e.target.value)} /></label></>}
          </div>
          {m?.price.ambiguous && <p className="missing">Competing list prices {m.price.candidates.join(" / ")}: choose one yourself.</p>}
          {m && !m.price.prefill && !m.price.ambiguous && <p className="tag">Price: {m.price.note}.</p>}
        </fieldset>
        {cfg?.in_master && <fieldset data-testid="inputs"><legend>Vehicle inputs for the engine</legend>
          <p className="tag">Prefilled values are inventory observations, not statutory evidence. Fields marked missing must be supplied by you; they are then recorded as operator-supplied.</p>
          <div className="grid">{INPUTS.map((f) => <label key={f.key}>{f.label} <span className={origin(f.key, f.source) === "missing" ? "missing" : "tag"}>{origin(f.key, f.source)}</span><input name={f.key} value={vals[f.key] ?? ""} onChange={(e) => setVals({ ...vals, [f.key]: e.target.value })} /></label>)}</div>
          <p data-testid="missing-list" className={missingNow.length ? "missing" : "tag"}>{missingNow.length ? `Missing inputs: ${missingNow.join(", ")}` : "All engine inputs present (still unverified)."}</p>
          <button className="primary" type="submit">Calculate</button>
        </fieldset>}
      </form>
      {stale && <p role="status" data-testid="stale">Inputs changed since the last calculation: the previous figures are hidden. Calculate again.</p>}
      {problem && <section role="alert" data-testid="blocked"><h2>No figures shown</h2><p>{problem.error}{problem.missing ? `: ${problem.missing.join(", ")}` : ""}</p></section>}
      {result && (<section data-testid="result">
        <h2>Result</h2><p className="tag">{result.receipt.label}</p>
        <div className="metrics">
          <div className="metric">Monthly cost<b data-testid="monthly">{eur(result.finance.monthlyEur)}</b></div>
          <div className="metric">Cost per km<b data-testid="perkm">{typeof result.finance.eurPerKm === "number" ? result.finance.eurPerKm.toFixed(2) : "–"} €</b></div>
          <div className="metric">Operating cost (period)<b data-testid="operating">{eur(result.finance.operatingTotalEur)}</b></div>
          <div className="metric">Total ownership cost<b data-testid="economic">{eur(result.finance.completeTotalEur)}</b></div>
        </div>
        <table><tbody>
          <tr><td>Purchase price</td><td>{eur(result.tco.list_price_eur)}</td></tr>
          <tr><td>Depreciation</td><td data-testid="depreciation">{eur(result.finance.depreciationEur)}</td></tr>
          <tr><td>Interest / fees</td><td>{result.finance.interestEur == null ? "none (cash)" : `${eur(result.finance.interestEur)} / ${eur(result.finance.feesEur)}`}</td></tr>
          <tr><td>Energy</td><td>{eur(result.tco.energy_5y_eur)}</td></tr>
          <tr><td>Insurance / maintenance / tyres / inspection</td><td>{eur(result.tco.insurance_5y_eur)} / {eur(result.tco.maintenance_5y_eur)} / {eur(result.tco.tyres_5y_eur)} / {eur(result.tco.inspection_5y_eur)}</td></tr>
          <tr><td>Motor tax</td><td>{eur(result.tco.motor_tax_horizon_eur)}</td></tr>
        </tbody></table>
        <h3>Input origin</h3><ul>{Object.entries(result.receipt.input_origins).map(([k, v]) => <li key={k}>{k}: {String(v)}</li>)}</ul>
        <p>Receipt: {result.receipt.inventory_config_id} · {result.receipt.market} · registered {result.receipt.request.registration_date} · start {result.receipt.request.ownership_start} · {result.receipt.request.annual_km} km/yr · {result.receipt.request.years} yrs · tariff {result.receipt.request.electricity_tariff}</p>
        <ul data-testid="consistency">{result.consistency.map((x) => <li key={x.check}>OK — {x.check}</li>)}</ul>
        <p><a data-testid="report-link" href={`/api/shadow/report/${result.report_sha256}`} target="_blank" rel="noreferrer">Open printable A4 report</a> · SHA-256 {result.report_sha256}</p>
      </section>)}
    </main>
  );
}
