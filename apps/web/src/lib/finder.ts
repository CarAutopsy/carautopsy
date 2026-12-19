// Vehicle finder: filter and rank configurations by price, battery, efficiency
// and power, with an energy cost per kilometre from the user's tariff.
// Missing values are never treated as zero: a vehicle without the value is
// excluded by a filter on that value and ranked last when sorting by it.

export type FinderItem = {
  inventory_config_id: string;
  ca_id?: string | null;
  make: string;
  model: string;
  variant: string | null;
  in_master: boolean;
  values: Record<string, number | null>;
  markets: Record<string, { price: { prefill: number | null }; selector?: { verified_eligible?: number } | null }>;
};

export type Range = { min?: number | null; max?: number | null };

export type FinderQuery = {
  market: string;
  tariff: number | null;           // EUR per kWh
  price?: Range;                   // EUR
  battery?: Range;                 // usable kWh
  consumption?: Range;             // kWh/100 km (WLTP)
  power?: Range;                   // peak kW
  onlyEstimable?: boolean;
  sort: SortKey;
  full?: Record<string, number>;  // engine total cost per km by inventory_config_id, for the current scenario
};

export const SORT_KEYS = ["full_per_km", "energy_per_km", "price", "consumption", "battery", "range", "price_per_kwh", "power"] as const;
export type SortKey = (typeof SORT_KEYS)[number];

export type FinderRow = {
  item: FinderItem;
  price: number | null;
  battery: number | null;
  consumption: number | null;
  power: number | null;
  rangeKm: number | null;          // derived: usable battery ÷ WLTP consumption
  energyPerKm: number | null;      // EUR/km: consumption × tariff ÷ 100
  pricePerKwh: number | null;      // EUR of purchase price per usable kWh
  fullPerKm: number | null;        // EUR/km from the engine: complete economic cost ÷ km driven
};

const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) && v > 0 ? v : null);

export function toRow(item: FinderItem, market: string, tariff: number | null, full?: Record<string, number>): FinderRow {
  const price = num(item.markets?.[market]?.price?.prefill);
  const battery = num(item.values.battery_usable_kwh);
  const consumption = num(item.values.wltp_consumption_kwh_100km);
  const power = num(item.values.electric_peak_power_kw);
  const t = num(tariff);
  return {
    item, price, battery, consumption, power,
    rangeKm: battery && consumption ? Math.round((battery / consumption) * 100) : null,
    energyPerKm: consumption && t ? (consumption * t) / 100 : null,
    pricePerKwh: price && battery ? price / battery : null,
    fullPerKm: num(full?.[item.inventory_config_id]),
  };
}

const inRange = (v: number | null, r?: Range) => {
  if (!r || (r.min == null && r.max == null)) return true;
  if (v == null) return false;
  return (r.min == null || v >= r.min) && (r.max == null || v <= r.max);
};

// Lower is better for costs and consumption; higher is better for battery, range and power.
const DESC: Record<SortKey, boolean> = { full_per_km: false, energy_per_km: false, price: false, consumption: false, price_per_kwh: false, battery: true, range: true, power: true };
const FIELD: Record<SortKey, keyof FinderRow> = { full_per_km: "fullPerKm", energy_per_km: "energyPerKm", price: "price", consumption: "consumption", price_per_kwh: "pricePerKwh", battery: "battery", range: "rangeKm", power: "power" };

export function findVehicles(items: FinderItem[], q: FinderQuery): FinderRow[] {
  const rows = items
    .filter((i) => !q.onlyEstimable || i.in_master)
    .map((i) => toRow(i, q.market, q.tariff, q.full))
    .filter((r) => inRange(r.price, q.price) && inRange(r.battery, q.battery) && inRange(r.consumption, q.consumption) && inRange(r.power, q.power));
  const f = FIELD[q.sort];
  const desc = DESC[q.sort];
  return rows.sort((a, b) => {
    const x = a[f] as number | null, y = b[f] as number | null;
    if (x == null && y == null) return a.item.make.localeCompare(b.item.make) || a.item.model.localeCompare(b.item.model);
    if (x == null) return 1;
    if (y == null) return -1;
    const d = desc ? y - x : x - y;
    if (Math.abs(d) > 1e-9) return d;
    // tie: the cheaper vehicle first, then by name
    const byPrice = a.price === b.price ? 0 : a.price == null ? 1 : b.price == null ? -1 : a.price - b.price;
    return byPrice || a.item.make.localeCompare(b.item.make) || a.item.model.localeCompare(b.item.model);
  });
}
