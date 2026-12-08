import Image from "next/image";

export function Notice({ children, tone = "info" }: { children: React.ReactNode; tone?: "info" | "warning" }) {
  return <div className={`notice notice-${tone}`} role={tone === "warning" ? "alert" : undefined}>{children}</div>;
}

export function MetricCard({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="metric-card">
      <p className="metric-label">{label}</p>
      <p className="metric-value">{value}</p>
      {detail ? <p className="metric-detail">{detail}</p> : null}
    </div>
  );
}

export function StatusPill({ label, tone }: { label: string; tone: "ready" | "research" | "held" }) {
  return <span className={`status-pill status-pill-${tone}`}>{label}</span>;
}

export function SpecStrip({ chips }: { chips: Array<{ label: string; value: string }> }) {
  if (chips.length === 0) return null;
  return (
    <ul className="spec-strip">
      {chips.map((chip) => (
        <li key={chip.label}>
          <span className="spec-label">{chip.label}</span>
          <span className="spec-value">{chip.value}</span>
        </li>
      ))}
    </ul>
  );
}

export function MarketPrices({ at, de, fallback }: { at: string | null; de: string | null; fallback: string | null }) {
  if (!at && !de) {
    return <p className="muted small vehicle-price">{fallback ?? "Price unavailable"}</p>;
  }
  return (
    <ul className="market-prices">
      {at && <li><span className="market-tag">AT</span> {at}</li>}
      {de && <li><span className="market-tag">DE</span> {de}</li>}
    </ul>
  );
}

export function VehiclePhoto({ photoUrl, monogram, alt }: { photoUrl: string | null; monogram: string; alt: string }) {
  return (
    <div className="vehicle-card-photo">
      {photoUrl ? (
        <Image src={photoUrl} alt={alt} width={440} height={280} unoptimized />
      ) : (
        <div className="vehicle-photo-fallback" role="img" aria-label={`${alt} — photo pending rights clearance`}>
          <span className="vehicle-monogram" aria-hidden="true">{monogram}</span>
          <span className="vehicle-photo-note">Photo pending rights clearance</span>
        </div>
      )}
    </div>
  );
}

export function BarList({ items, max }: { items: Array<{ label: string; value: number; display: string }>; max?: number }) {
  const ceiling = max ?? Math.max(1, ...items.map((item) => item.value));
  return (
    <ul className="bar-list">
      {items.map((item) => (
        <li key={item.label}>
          <div className="bar-label"><span>{item.label}</span><strong>{item.display}</strong></div>
          <div className="bar-track" role="img" aria-label={`${item.label}: ${item.display}`}>
            <div className="bar-fill" style={{ width: `${Math.max(2, Math.round(item.value / ceiling * 100))}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}
