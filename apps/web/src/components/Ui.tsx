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
