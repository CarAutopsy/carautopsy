import { NextResponse } from "next/server";
import { readFile } from "node:fs/promises";
import path from "node:path";

export async function GET() {
  const root = process.cwd();
  // apps/web is cwd in dev; repo root is two levels up
  const invPath = path.resolve(root, "..", "..", "data", "inventory", "consolidated_vehicle_inventory.json");
  const raw = await readFile(invPath, "utf8");
  const inv = JSON.parse(raw);
  const vehicles = (inv.configurations ?? [])
    .filter((c: any) => String(c.powertrain ?? "").toUpperCase() === "BEV")
    .map((c: any) => ({
      config_id: c.config_id,
      make: c.make,
      model: c.model,
      variant: c.variant,
      model_year: c.model_year,
      drivetrain: c.drivetrain,
      battery_kwh: c.specs?.battery_usable_kwh ?? c.specs?.battery_gross_kwh ?? null,
      consumption: c.specs?.wltp_consumption_kwh_100km ?? null,
      at_price: (c.market_observations ?? []).find((o: any) => o.market === "AT")?.price_value ?? null,
      quarantined: (c.quarantine_notices ?? []).length > 0,
    }));
  return NextResponse.json({ vehicles });
}
