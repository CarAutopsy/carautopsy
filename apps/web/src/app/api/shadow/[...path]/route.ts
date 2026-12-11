import { NextResponse } from "next/server";
// SHADOW-ONLY: proxy to the commissioning gateway (selector + /estimate-bev). Not part of the production site.
const GATEWAY = process.env.SHADOW_GATEWAY_URL ?? "http://127.0.0.1:8800";
export const dynamic = "force-dynamic";
async function forward(request: Request, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  const target = `${GATEWAY}/${path.map(encodeURIComponent).join("/")}`;
  try {
    const res = await fetch(target, { method: request.method, headers: { "Content-Type": "application/json" },
      body: request.method === "POST" ? await request.text() : undefined, cache: "no-store" });
    const body = await res.text();
    return new NextResponse(body, { status: res.status, headers: { "Content-Type": res.headers.get("Content-Type") ?? "application/json", "Cache-Control": "no-store" } });
  } catch {
    return NextResponse.json({ error: "Shadow gateway unavailable." }, { status: 503 });
  }
}
export const GET = forward;
export const POST = forward;
