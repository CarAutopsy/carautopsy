export function kwFromWatts(value: unknown) {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) return "Unavailable";
  const n = value;
  return `${(n / 1000).toFixed(0)} kW`;
}

export function kwhFromWh(value: unknown) {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) return "Unavailable";
  const n = value;
  return `${(n / 1000).toFixed(0)} kWh`;
}

export function kwhPer100kmFromWhKm(value: unknown) {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) return "Unavailable";
  const n = value;
  return `${(n / 10).toFixed(1)} kWh/100 km`;
}

export function kmFromMetres(value: unknown) {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) return "Unavailable";
  const n = value;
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
