"use client";

import Image from "next/image";
import { useEffect, useState } from "react";

type Props = { params: Record<string, string> };

export default function ReportsClient({ params }: Props) {
  const [html, setHtml] = useState<string | null>(null);
  const [mode, setMode] = useState<string | null>(null);
  const [reasons, setReasons] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const ids = (params.v || "").split(",").map((v) => v.trim()).filter(Boolean);
    const years = Number(params.years || 5);
    const annualKm = Number(params.annualKm || 15000);
    const resaleValue = Number(params.resaleValue || 15000);
    const body: Record<string, unknown> = {
      variant_id: ids[0] || null,
      annual_km: annualKm,
      years: years,
      audience: params.mode === "business" ? "business" : "personal",
      electricity_tariff: Number(params.electricityTariff || 0.35),
      finance: {
        type: "cash",
        variant_id: ids[0] || null,
        acquisition_basis: "gross",
        annual_km: annualKm,
        years: years,
        resale_cents: Math.round(resaleValue * 100),
        horizon_months: years * 12,
      },
    };
    if (!ids[0] && !params.purchase) {
      setError("No variant selected. Choose variants from the catalogue.");
      setLoading(false);
      return;
    }
    fetch("/api/report", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
      .then(async (r) => {
        const data = await r.json();
        if (!r.ok) throw new Error(data.error || "report failed");
        setHtml(data.html);
        setMode(data.mode);
        setReasons(data.mode_reasons || []);
      })
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [params]);

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">PRESSROOM report</p>
        <h1>Financial report</h1>
      </header>
      <div className="actions no-print">
        <a className="button button-secondary" href="/catalogue">Back to catalogue</a>
        <button className="button button-primary" type="button" onClick={() => window.print()}>
          Print / Save as PDF
        </button>
      </div>
      {loading && <p className="muted">Generating report...</p>}
      {error && <div className="notice warning">{error}</div>}
      {mode && <p className="muted small">Mode: {mode}. {reasons.join(" ")}</p>}
      {html && (
        <div data-testid="print-report">
          <div className="report-brand">
            <Image src="/brand/logo_squircle_mint_org_v2_1000px.png" alt="CarAutopsy" width={92} height={92} unoptimized priority />
          </div>
          {/* biome-ignore lint/security/noDangerouslySetInnerHtml: trusted PRESSROOM HTML from the local engine */}
          <div dangerouslySetInnerHTML={{ __html: html }} />
        </div>
      )}
    </main>
  );
}
