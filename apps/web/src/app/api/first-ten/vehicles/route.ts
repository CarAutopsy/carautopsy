import { NextResponse } from "next/server";
import { loadDemoIds, loadHolds, loadInventory, loadSelections } from "../../../../lib/first-ten";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const [inventory, selections, holds, demoIds] = await Promise.all([
      loadInventory(),
      loadSelections(),
      loadHolds(),
      loadDemoIds(),
    ]);
    const demo = new Set(demoIds);
    const vehicles = (inventory.configurations ?? [])
      .filter((c) => String(c.powertrain ?? "").toUpperCase() === "BEV")
      .filter((c) => (c.market_observations ?? []).some((o) => String((o as Record<string, unknown>).market ?? "").toUpperCase() === "AT") || demo.has(c.config_id))
      .map((c) => {
        const sel = selections.selections[c.config_id] ?? null;
        const specs = c.specs ?? {};
        return {
          config_id: c.config_id,
          make: c.make,
          model: c.model,
          variant: c.variant,
          trim: c.trim ?? null,
          model_year: c.model_year ?? null,
          drivetrain: c.drivetrain ?? null,
          battery_kwh: specs.battery_usable_kwh ?? specs.battery_gross_kwh ?? null,
          consumption: specs.wltp_consumption_kwh_100km ?? null,
          demo: demo.has(c.config_id),
          quarantined: (c.quarantine_notices ?? []).length > 0,
          held: Boolean(holds[c.config_id]),
          at_available: (c.market_observations ?? []).some((o) => String((o as Record<string, unknown>).market ?? "").toUpperCase() === "AT"),
          selection: sel
            ? {
                status: sel.status,
                selected_index: sel.selected?.index ?? null,
                price_value: sel.selected?.price_value ?? null,
                price_basis: sel.selected?.price_basis ?? null,
                source_id: sel.selected?.source_id ?? null,
                source_url: sel.selected?.source_url ?? null,
                price_date: sel.selected?.price_date ?? null,
                source_document_date: sel.source_document_date,
                price_effective_date: sel.price_effective_date,
                quarantined: sel.quarantined,
                excluded: (sel.candidates ?? []).filter((x) => x.disposition !== "CANDIDATE").length,
              }
            : null,
        };
      })
      .sort((a, b) => Number(b.demo) - Number(a.demo) || a.make.localeCompare(b.make) || a.model.localeCompare(b.model) || a.variant.localeCompare(b.variant));
    return NextResponse.json({
      policy_version: selections.policy_version,
      reference_date: selections.reference_date,
      market: "AT",
      demo_ids: demoIds,
      vehicles,
    });
  } catch (error) {
    return NextResponse.json({ error: "VEHICLES_FAILED", detail: String(error).slice(0, 500) }, { status: 500 });
  }
}
