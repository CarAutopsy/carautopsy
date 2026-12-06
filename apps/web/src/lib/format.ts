export function kwFromWatts(value: unknown) {
  const n = Number(value);
  if (!Number.isFinite(n)) return "Unavailable";
  return `${(n / 1000).toFixed(0)} kW`;
}

export function kwhFromWh(value: unknown) {
  const n = Number(value);
  if (!Number.isFinite(n)) return "Unavailable";
  return `${(n / 1000).toFixed(0)} kWh`;
}

export function kwhPer100kmFromWhKm(value: unknown) {
  const n = Number(value);
  if (!Number.isFinite(n)) return "Unavailable";
  return `${(n / 10).toFixed(1)} kWh/100 km`;
}

export function kmFromMetres(value: unknown) {
  const n = Number(value);
  if (!Number.isFinite(n)) return "Unavailable";
  return `${(n / 1000).toFixed(0)} km`;
}

export function powertrainLabel(value: unknown) {
  const labels: Record<string, string> = {
    bev: "Battery electric",
    ice_petrol: "Petrol",
    ice_diesel: "Diesel",
    hev: "Hybrid",
    phev: "Plug-in hybrid",
    fcev: "Fuel cell",
  };
  return labels[String(value)] || String(value ?? "Unavailable");
}

export function drivetrainLabel(value: unknown) {
  const labels: Record<string, string> = {
    fwd: "Front-wheel drive",
    rwd: "Rear-wheel drive",
    awd: "All-wheel drive",
    "4wd": "Four-wheel drive",
  };
  return labels[String(value)] || String(value ?? "Unavailable");
}
