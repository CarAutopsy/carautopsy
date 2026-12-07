import { NextResponse } from "next/server";
import { ENGINE_URL } from "../../../../lib/engine";

export const dynamic = "force-dynamic";

export async function GET(_request: Request, context: { params: Promise<{ id: string }> }) {
  try {
    const { id } = await context.params;
    const res = await fetch(`${ENGINE_URL}/vehicles/${encodeURIComponent(id)}`, { cache: "no-store" });
    const data = await res.json().catch(() => ({ error: `Engine returned HTTP ${res.status}.` }));
    return NextResponse.json(data, { status: res.status, headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    console.error("[api/vehicles/:id] engine request failed", error);
    return NextResponse.json({ error: "Engine service unavailable." }, { status: 503 });
  }
}
