"use client";

import { useMemo, useState } from "react";
import type { Baseline, Vehicle } from "../lib/vehicle";
import { formatEur, recalculate, vehicleLabel } from "../lib/vehicle";

type FleetRow = { quantity: number; annualKm: number };

export function FleetPlanner({ vehicles, baseline }: { vehicles: Vehicle[]; baseline: Baseline }) {
  const [rows, setRows] = useState<Record<string, FleetRow>>(() => Object.fromEntries(
    vehicles.map((vehicle) => [vehicle.variant_id, { quantity: 1, annualKm: baseline.annualKm }]),
  ));

  const calculated = useMemo(() => vehicles.map((vehicle) => {
    const row = rows[vehicle.variant_id];
    const assumption = {
      annualKm: row.annualKm,
      years: baseline.years,
      electricity: baseline.electricity,
      petrol: baseline.petrol,
      diesel: baseline.diesel,
      purchaseDeltaPct: 0,
      depreciationPctPerYear: 0,
      usedCarAgeYears: 0,
      usedCarKm: 0,
      unexpectedMaintenanceEur: 0,
    };
    const perVehicle = recalculate(vehicle, assumption, baseline);
    return { vehicle, row, perVehicle, total: perVehicle.total_adjusted_eur * row.quantity };
  }), [vehicles, rows, baseline]);

  const fleetTotal = calculated.reduce((sum, item) => sum + item.total, 0);
  const fleetMonthly = fleetTotal / (baseline.years * 12);
  const fleetKm = calculated.reduce((sum, item) => sum + item.row.annualKm * item.row.quantity * baseline.years, 0);

  return (
    <div className="stack">
      <div className="metric-grid">
        <div className="metric-card"><p className="metric-label">Fleet cost over {baseline.years} years</p><p className="metric-value">{formatEur(fleetTotal)}</p></div>
        <div className="metric-card"><p className="metric-label">Fleet monthly equivalent</p><p className="metric-value">{formatEur(fleetMonthly)}</p></div>
        <div className="metric-card"><p className="metric-label">Fleet kilometres</p><p className="metric-value">{Math.round(fleetKm).toLocaleString("de-AT")}</p></div>
      </div>

      <div className="table-wrap card">
        <table className="data-table">
          <caption className="sr-only">Fleet planning by vehicle</caption>
          <thead>
            <tr>
              <th scope="col">Vehicle</th>
              <th scope="col">Quantity</th>
              <th scope="col">Annual km each</th>
              <th scope="col">Annual cost each</th>
              <th scope="col">Fleet total</th>
            </tr>
          </thead>
          <tbody>
            {calculated.map(({ vehicle, row, perVehicle, total }) => (
              <tr key={vehicle.variant_id}>
                <th scope="row">{vehicleLabel(vehicle)}<span className="vehicle-id">{vehicle.variant_id}</span></th>
                <td>
                  <input
                    className="compact-input"
                    type="number"
                    min={0}
                    max={500}
                    value={row.quantity}
                    aria-label={`Quantity for ${vehicleLabel(vehicle)}`}
                    onChange={(event) => {
                      const quantity = Math.max(0, Math.min(500, Number(event.target.value) || 0));
                      setRows((old) => ({ ...old, [vehicle.variant_id]: { ...old[vehicle.variant_id], quantity } }));
                    }}
                  />
                </td>
                <td>
                  <input
                    className="compact-input"
                    type="number"
                    min={0}
                    max={100000}
                    step={500}
                    value={row.annualKm}
                    aria-label={`Annual kilometres for ${vehicleLabel(vehicle)}`}
                    onChange={(event) => {
                      const annualKm = Math.max(0, Math.min(100000, Number(event.target.value) || 0));
                      setRows((old) => ({ ...old, [vehicle.variant_id]: { ...old[vehicle.variant_id], annualKm } }));
                    }}
                  />
                </td>
                <td className="numeric">{formatEur(perVehicle.total_adjusted_eur)}</td>
                <td className="numeric">{formatEur(total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">Fleet figures reuse the same published baseline and are illustrative planning estimates. They do not include fleet discounts, procurement, resale timing or tax advice.</p>
    </div>
  );
}
