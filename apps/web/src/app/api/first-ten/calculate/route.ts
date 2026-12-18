import { NextResponse } from "next/server";
import { CALCULATE_SCRIPT, runPythonJson } from "../../../../lib/first-ten";

export const dynamic = "force-dynamic";

type Body = {
  canonical_id?: unknown;
  market?: unknown;
  annual_km?: unknown;
  ownership_years?: unknown;
  electricity_price_eur_kwh?: unknown;
  purchase_price_eur?: unknown;
  consumption_kwh_100km?: unknown;
};

const isPositive = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v) && v > 0;
const isOptionalPositive = (v: unknown) => v === undefined || v === null || isPositive(v);

// Validated request -> fixed script. Only the documented demo inputs are
// forwarded; nothing from the request reaches the command line.
export async function POST(request: Request) {
  let body: Body;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "INVALID_JSON" }, { status: 400 });
  }
  if (!body || typeof body !== "object" || typeof body.canonical_id !== "string" || !body.canonical_id.trim()) {
    return NextResponse.json({ error: "INVALID_CANONICAL_ID" }, { status: 400 });
  }
  if (body.market !== "AT") {
    return NextResponse.json({ error: "UNSUPPORTED_MARKET", detail: "Only AT is supported" }, { status: 400 });
  }
  const errors: string[] = [];
  if (body.annual_km !== undefined && !isPositive(body.annual_km)) errors.push("annual_km must be a positive number");
  if (body.ownership_years !== undefined && !(isPositive(body.ownership_years) && Number.isInteger(body.ownership_years))) errors.push("ownership_years must be a positive whole number");
  for (const key of ["electricity_price_eur_kwh", "purchase_price_eur", "consumption_kwh_100km"] as const) {
    if (!isOptionalPositive(body[key])) errors.push(`${key} must be a positive number`);
  }
  if (errors.length) return NextResponse.json({ error: "INVALID_INPUT", detail: errors }, { status: 400 });

  const payload = {
    canonical_id: body.canonical_id.trim(),
    market: "AT",
    ...(body.annual_km !== undefined && body.annual_km !== null ? { annual_km: body.annual_km } : {}),
    ...(body.ownership_years !== undefined && body.ownership_years !== null ? { ownership_years: body.ownership_years } : {}),
    ...(body.electricity_price_eur_kwh !== undefined && body.electricity_price_eur_kwh !== null ? { electricity_price_eur_kwh: body.electricity_price_eur_kwh } : {}),
    ...(body.purchase_price_eur !== undefined && body.purchase_price_eur !== null ? { purchase_price_eur: body.purchase_price_eur } : {}),
    ...(body.consumption_kwh_100km !== undefined && body.consumption_kwh_100km !== null ? { consumption_kwh_100km: body.consumption_kwh_100km } : {}),
  };
  const out = await runPythonJson(CALCULATE_SCRIPT, payload);
  if (!out.ok) {
    return NextResponse.json({ error: out.error ?? "CALCULATION_FAILED", detail: out.detail ?? "" }, { status: 502 });
  }
  return NextResponse.json({ result: out.data, demo: true, disclaimer: "DEMONSTRATION - NOT QUALIFIED FOR COMMERCIAL USE" });
}
