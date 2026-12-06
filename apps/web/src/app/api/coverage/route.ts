import { NextResponse } from "next/server";
import { ENGINE_URL } from "../../../lib/engine";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const res = await fetch(`${ENGINE_URL}/coverage`, { cache: "no-store" });
    const data = await res.json();
    return NextResponse.json(data, { status: res.status });
  } catch (error) {
    return NextResponse.json({ error: String(error) }, { status: 503 });
  }
}
