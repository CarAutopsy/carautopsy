"use client";

import { useEffect, useState } from "react";

type Vehicle = {
  config_id: string;
  make: string;
  model: string;
  variant: string;
  model_year: number;
  drivetrain: string;
  battery_kwh: number | null;
  consumption: number | null;
  at_price: number | null;
  quarantined: boolean;
};

export default function Home() {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [variant, setVariant] = useState("");
  const [year, setYear] = useState("");

  useEffect(() => {
    fetch("/api/first-ten/vehicles")
      .then((r) => r.json())
      .then((d) => setVehicles(d.vehicles ?? []));
  }, []);

  const makes = [...new Set(vehicles.map((v) => v.make))].sort();
  const models = [...new Set(vehicles.filter((v) => v.make === make).map((v) => v.model))].sort();
  const variants = [...new Set(vehicles.filter((v) => v.make === make && v.model === model).map((v) => v.variant))].sort();
  const years = [...new Set(vehicles.filter((v) => v.make === make && v.model === model && v.variant === variant).map((v) => String(v.model_year)))].sort();

  // auto-select singletons
  useEffect(() => { if (makes.length === 1 && !make) setMake(makes[0]); }, [makes, make]);
  useEffect(() => { if (models.length === 1 && !model) setModel(models[0]); }, [models, model]);
  useEffect(() => { if (variants.length === 1 && !variant) setVariant(variants[0]); }, [variants, variant]);
  useEffect(() => { if (years.length === 1 && !year) setYear(years[0]); }, [years, year]);

  const selected = vehicles.find((v) => v.make === make && v.model === model && v.variant === variant && String(v.model_year) === year);

  return (
    <main className="p-6 max-w-4xl mx-auto">
      <div className="mb-4 p-3 bg-amber-100 border border-amber-400 rounded text-amber-900 font-semibold">
        DEMONSTRATION — NOT QUALIFIED FOR COMMERCIAL USE
      </div>
      <h1 className="text-2xl font-bold mb-4">Vehicle Selector</h1>
      <div className="grid gap-3 md:grid-cols-4">
        <label>Manufacturer
          <select value={make} onChange={(e) => { setMake(e.target.value); setModel(""); setVariant(""); setYear(""); }} className="border p-2 rounded w-full">
            <option value="">--</option>
            {makes.map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
        </label>
        <label>Model
          <select value={model} onChange={(e) => { setModel(e.target.value); setVariant(""); setYear(""); }} className="border p-2 rounded w-full">
            <option value="">--</option>
            {models.map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
        </label>
        <label>Variant
          <select value={variant} onChange={(e) => { setVariant(e.target.value); setYear(""); }} className="border p-2 rounded w-full">
            <option value="">--</option>
            {variants.map((v) => <option key={v} value={v}>{v}</option>)}
          </select>
        </label>
        <label>Model year
          <select value={year} onChange={(e) => setYear(e.target.value)} className="border p-2 rounded w-full">
            <option value="">--</option>
            {years.map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
        </label>
      </div>
      {selected && (
        <div className="mt-6 p-4 border rounded bg-white">
          <h2 className="font-semibold">{selected.make} {selected.model} {selected.variant} ({selected.model_year})</h2>
          <p>Canonical ID: {selected.config_id}</p>
          <p>Battery: {selected.battery_kwh ?? "MISSING"} kWh</p>
          <p>Drivetrain: {selected.drivetrain}</p>
          <p>Consumption: {selected.consumption ?? "MISSING"} kWh/100km</p>
          <p>AT Price: {selected.at_price ?? "MISSING"} EUR</p>
          <p>Status: {selected.quarantined ? "QUARANTINED" : "OK"}</p>
        </div>
      )}
    </main>
  );
}
