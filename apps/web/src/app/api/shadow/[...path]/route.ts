import { NextResponse } from "next/server";
// SHADOW-ONLY: proxy to the commissioning gateway (selector + /estimate-bev). Not part of the production site.
const GATEWAY = process.env.SHADOW_GATEWAY_URL ?? "http://127.0.0.1:8800";
export const dynamic = "force-dynamic";
const MAX_BODY = 64 * 1024;
const ALLOWED = new Set(["configs", "estimate", "report", "health"]);
async function forward(request: Request, ctx: { params: Promise<{ path: string[] }> }) {
  // Shadow mode is explicit: without CARAUTOPSY_SHADOW=1 (set by scripts/shadow_up.py) this route serves nothing.
  if (process.env.CARAUTOPSY_SHADOW !== "1") return NextResponse.json({ error: "Shadow mode is not enabled; this build serves no research data." }, { status: 404 });
  const { path } = await ctx.params;
  if (!ALLOWED.has(path[0] ?? "")) return NextResponse.json({ error: "Not found." }, { status: 404 });
  const bodyText = request.method === "POST" ? await request.text() : undefined;
  if (bodyText !== undefined && bodyText.length > MAX_BODY) return NextResponse.json({ error: "Request too large." }, { status: 413 });
  const target = `${GATEWAY}/${path.map(encodeURIComponent).join("/")}`;
  try {
    const res = await fetch(target, { method: request.method, headers: { "Content-Type": "application/json" },
      body: bodyText, cache: "no-store" });
    const body = await res.text();
    return new NextResponse(body, { status: res.status, headers: { "Content-Type": res.headers.get("Content-Type") ?? "application/json", "Cache-Control": "no-store" } });
  } catch {
    return NextResponse.json({ error: "Shadow gateway unavailable." }, { status: 503 });
  }
}
export const GET = forward;
export const POST = forward;
