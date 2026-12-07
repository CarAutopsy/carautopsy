import { NextResponse } from "next/server";
import { ENGINE_URL } from "../../../lib/engine";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const res = await fetch(`${ENGINE_URL}/coverage`, { cache: "no-store" });
    const data = await res.json().catch(() => ({ error: `Engine returned HTTP ${res.status}.` }));
    return NextResponse.json(data, { status: res.status, headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    console.error("[api/coverage] engine request failed", error);
    return NextResponse.json({ error: "Engine service unavailable." }, { status: 503 });
  }
}
