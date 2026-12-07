import Link from "next/link";
import { EngineHttpError, getVehicleDetail } from "../../../lib/engine";
import { drivetrainLabel, kmFromMetres, kwhFromWh, kwhPer100kmFromWhKm, kwFromWatts, powertrainLabel } from "../../../lib/format";

export const dynamic = "force-dynamic";

function value(input: unknown) {
  if (input === null || input === undefined) return "Unavailable";
  if (typeof input === "boolean") return input ? "Yes" : "No";
  return String(input);
}

function money(input: unknown) {
  if (input === null || input === undefined) return "Unavailable";
  const n = Number(input);
  if (!Number.isFinite(n)) return "Unavailable";
  return new Intl.NumberFormat("de-AT", { style: "currency", currency: "EUR" }).format(n);
}

export default async function VehicleDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let data: Awaited<ReturnType<typeof getVehicleDetail>> | null = null;
  let notFound = false;
  let unavailable = false;
  try {
    data = await getVehicleDetail(id);
  } catch (error) {
    if (error instanceof EngineHttpError && error.status === 404) notFound = true;
    else unavailable = true;
  }
  const record = (data?.record ?? {}) as Record<string, unknown>;
  const hasRecord = Boolean(data?.record);
  const restricted = record.restricted === true;
  const accepted = !restricted && data?.adapter?.accepted === true;
  const identity = (record.identity || {}) as Record<string, unknown>;
  const performance = (record.performance || {}) as Record<string, unknown>;
  const energy = (record.energy || {}) as Record<string, unknown>;
  const dimensions = (record.dimensions || {}) as Record<string, unknown>;
  const emissions = (record.emissions || {}) as Record<string, unknown>;
  const offers = Array.isArray(record.offers) ? record.offers : [];
  const offer = offers[0] as Record<string, unknown> | undefined;
  const warranty = (record.warranty || {}) as Record<string, unknown>;
  const consumption = (energy.consumption_wh_km || {}) as Record<string, unknown>;
  const range = (energy.range_m || {}) as Record<string, unknown>;

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Vehicle specification</p>
        <h1>{String(identity.make || "Unavailable")} {String(identity.model || "")} {String(identity.variant_name || identity.variant || "")}</h1>
        <p className="muted">{String(identity.generation || "")} · {powertrainLabel(identity.powertrain)} · {String(identity.body_style || "Unavailable")}</p>
      </header>
      <p><Link href="/catalogue">Back to model inventory</Link></p>
      {restricted && <p className="notice warning" role="note">Restricted vehicle record. Specifications are incomplete pending evidence review.</p>}
      {!hasRecord && (
        <p className="notice warning" role="alert">
          {notFound
            ? "Vehicle not found in the current inventory."
            : "Vehicle service is temporarily unavailable. Please try again later."}
        </p>
      )}
      {hasRecord && (
        <>
          <section className="card">
            <h2>Identity</h2>
            <dl className="report-grid">
              <div><dt>Manufacturer</dt><dd>{value(identity.make)}</dd></div>
              <div><dt>Model</dt><dd>{value(identity.model)}</dd></div>
              <div><dt>Generation</dt><dd>{value(identity.generation)}</dd></div>
              <div><dt>Trim</dt><dd>{value(identity.trim)}</dd></div>
              <div><dt>Variant</dt><dd>{value(identity.variant_name || identity.variant)}</dd></div>
              <div><dt>Model year</dt><dd>{value(identity.model_year_from)}{identity.model_year_to ? `-${identity.model_year_to}` : ""}</dd></div>
              <div><dt>Body style</dt><dd>{value(identity.body_style)}</dd></div>
              <div><dt>Powertrain</dt><dd>{powertrainLabel(identity.powertrain)}</dd></div>
              <div><dt>Vehicle class</dt><dd>{value(identity.vehicle_class)}</dd></div>
              <div><dt>Doors</dt><dd>{value(identity.doors)}</dd></div>
              <div><dt>Seats</dt><dd>{value(identity.seats)}</dd></div>
              <div><dt>Calculation status</dt><dd>{accepted ? "Calculation-ready" : restricted ? "Restricted" : "Research only"}</dd></div>
            </dl>
          </section>

          <section className="card">
            <h2>Performance</h2>
            <dl className="report-grid">
              <div><dt>Continuous power</dt><dd>{kwFromWatts(performance.electric_motor_continuous_power_w)}</dd></div>
              <div><dt>Peak electric motor power</dt><dd>{kwFromWatts(performance.electric_motor_peak_power_w)}</dd></div>
              <div><dt>Combustion engine power</dt><dd>{kwFromWatts(performance.combustion_engine_power_w)}</dd></div>
              <div><dt>Power (basis unspecified)</dt><dd>{kwFromWatts(performance.power_w)}</dd></div>
              <div><dt>Torque (Nm)</dt><dd>{value(performance.torque_nm)}</dd></div>
              <div><dt>0-100 km/h (s)</dt><dd>{value(performance.accel_0_100_s)}</dd></div>
              <div><dt>Top speed (km/h)</dt><dd>{value(performance.top_speed_kmh)}</dd></div>
              <div><dt>Drive</dt><dd>{drivetrainLabel(performance.drive)}</dd></div>
            </dl>
          </section>

          <section className="card">
            <h2>Energy</h2>
            <dl className="report-grid">
              <div><dt>Battery usable</dt><dd>{kwhFromWh(energy.battery_usable_wh)}</dd></div>
              <div><dt>Battery gross</dt><dd>{kwhFromWh(energy.battery_gross_wh)}</dd></div>
              <div><dt>Battery chemistry</dt><dd>{value(energy.battery_chemistry)}</dd></div>
              <div><dt>Voltage</dt><dd>{typeof energy.voltage_architecture_v === "number" && Number.isFinite(energy.voltage_architecture_v) && energy.voltage_architecture_v > 0 ? `${energy.voltage_architecture_v} V` : "Unavailable"}</dd></div>
              <div><dt>WLTP consumption</dt><dd>{kwhPer100kmFromWhKm(consumption.wltp_combined)}</dd></div>
              <div><dt>Real-world consumption</dt><dd>{kwhPer100kmFromWhKm(consumption.real_world)}</dd></div>
              <div><dt>WLTP range</dt><dd>{kmFromMetres(range.wltp)}</dd></div>
              <div><dt>Real-world range</dt><dd>{kmFromMetres(range.real_world)}</dd></div>
              <div><dt>AC max</dt><dd>{kwFromWatts(energy.ac_max_w)}</dd></div>
              <div><dt>DC peak</dt><dd>{kwFromWatts(energy.dc_peak_w)}</dd></div>
              <div><dt>V2L</dt><dd>{value(energy.v2l)}</dd></div>
              <div><dt>V2G</dt><dd>{value(energy.v2g)}</dd></div>
            </dl>
          </section>

          <section className="card">
            <h2>Dimensions and weight</h2>
            <dl className="report-grid">
              <div><dt>Length (mm)</dt><dd>{value(dimensions.length_mm)}</dd></div>
              <div><dt>Width (mm)</dt><dd>{value(dimensions.width_mm)}</dd></div>
              <div><dt>Height (mm)</dt><dd>{value(dimensions.height_mm)}</dd></div>
              <div><dt>Wheelbase (mm)</dt><dd>{value(dimensions.wheelbase_mm)}</dd></div>
              <div><dt>Curb weight (kg)</dt><dd>{value(dimensions.own_weight_kg ?? dimensions.curb_mass_kg)}</dd></div>
              <div><dt>Max permissible mass (kg)</dt><dd>{value(dimensions.max_permissible_mass_kg)}</dd></div>
              <div><dt>Cargo (L)</dt><dd>{value(dimensions.cargo_l)}</dd></div>
              <div><dt>Towing (kg)</dt><dd>{value(dimensions.tow_braked_kg)}</dd></div>
            </dl>
          </section>

          <section className="card">
            <h2>Emissions</h2>
            <dl className="report-grid">
              <div><dt>CO2 (g/km)</dt><dd>{value(emissions.co2_wltp_gpkm)}</dd></div>
              <div><dt>Euro class</dt><dd>{value(emissions.euro_class)}</dd></div>
            </dl>
          </section>

          <section className="card">
            <h2>Price evidence</h2>
            {offer ? (
              <dl className="report-grid">
                <div><dt>Gross purchase price</dt><dd>{offer.list_price_minor ? money(Number(offer.list_price_minor) / 100) : "Unavailable"}</dd></div>
                <div><dt>Net purchase price</dt><dd>{money(offer.purchase_price_excl_vat_eur)}</dd></div>
                <div><dt>Price tier</dt><dd>{value(offer.price_tier || record.price_tier)}</dd></div>
                <div><dt>Price date</dt><dd>{value(offer.price_date || offer.price_as_of)}</dd></div>
                <div><dt>Market</dt><dd>{value(offer.market || offer.country)}</dd></div>
                <div><dt>VAT basis</dt><dd>{value(offer.vat_basis)}</dd></div>
                <div><dt>Source</dt><dd>{value(offer.source_url)}</dd></div>
              </dl>
            ) : (
              <p className="muted">No offer available.</p>
            )}
          </section>

          <section className="card">
            <h2>Warranty</h2>
            <dl className="report-grid">
              <div><dt>Vehicle warranty (years)</dt><dd>{value(warranty.vehicle_years)}</dd></div>
              <div><dt>Vehicle warranty (km)</dt><dd>{value(warranty.vehicle_km)}</dd></div>
              <div><dt>Battery warranty (years)</dt><dd>{value(warranty.battery_years)}</dd></div>
              <div><dt>Battery warranty (km)</dt><dd>{value(warranty.battery_km)}</dd></div>
              <div><dt>Battery SOH threshold (%)</dt><dd>{value(warranty.battery_soh_threshold_pct)}</dd></div>
            </dl>
          </section>

          {accepted ? (
            <div className="actions">
              <Link className="button button-primary" href={`/calculator/personal?variant=${encodeURIComponent(id)}`}>Calculate ownership</Link>
              <Link className="button button-secondary" href={`/compare?v=${encodeURIComponent(id)}`}>Compare</Link>
              <Link className="button button-secondary" href={`/reports?v=${encodeURIComponent(id)}`}>Report</Link>
            </div>
          ) : (
            <div className="notice warning" role="note">
              {restricted
                ? "Ownership-cost calculation is unavailable for this restricted record."
                : "Research record — not calculation-ready yet. Ownership-cost calculation is unavailable; missing specification fields are shown as Unavailable."}
            </div>
          )}
        </>
      )}
    </main>
  );
}
