import { NextResponse } from "next/server";
import { ENGINE_URL } from "../../../lib/engine";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  try {
    const qs = new URL(request.url).searchParams.toString();
    const res = await fetch(`${ENGINE_URL}/vehicles${qs ? `?${qs}` : ""}`, { cache: "no-store" });
    const data = await res.json().catch(() => ({ error: `Engine returned HTTP ${res.status}.` }));
    return NextResponse.json(data, { status: res.status, headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    console.error("[api/vehicles] engine request failed", error);
    return NextResponse.json({ error: "Engine service unavailable." }, { status: 503 });
  }
}
