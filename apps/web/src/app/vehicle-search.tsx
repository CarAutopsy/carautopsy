"use client";
// Keyword search over every configuration: make, model, variant, generation and
// model year. Each word typed must match somewhere; spaces, hyphens and dots
// are ignored, so "model3", "model 3" and "e-5"/"e5" all match.
import { useEffect, useMemo, useRef, useState } from "react";

export type Searchable = { inventory_config_id: string; make: string; model: string; variant: string | null; generation?: string | null; model_year: number | null; model_year_from?: number | null; model_year_to?: number | null; in_master: boolean };

const years = (i: Searchable) => i.model_year ? String(i.model_year) : i.model_year_from ? `${i.model_year_from}–${i.model_year_to ?? ""}` : "";

const norm = (s: string) => s.toLowerCase().replace(/[\s\-._/]+/g, "");

export function searchConfigs<T extends Searchable>(items: T[], query: string, limit = 12): T[] {
  const words = query.toLowerCase().split(/\s+/).map(norm).filter(Boolean);
  if (!words.length) return [];
  // Adjacent words are also tried joined ("model 3" → "model3") so names split differently still match.
  const hay = (i: T) => {
    const parts = [i.make, i.model, i.variant ?? "", i.generation ?? "", years(i)];
    return `${parts.map(norm).join("|")}|${norm(`${i.make}${i.model}${i.variant ?? ""}`)}`;
  };
  const joined = norm(query);
  const scored = items.flatMap((i) => {
    const h = hay(i);
    if (!words.every((w) => h.includes(w)) && !h.includes(joined)) return [];
    const name = norm(`${i.make}${i.model}`);
    const score = (norm(i.model).startsWith(words[0]) ? 0 : 2) + (name.includes(joined) ? 0 : 1) + (i.in_master ? 0 : 3);
    return [{ i, score }];
  });
  scored.sort((a, b) => a.score - b.score || a.i.make.localeCompare(b.i.make) || a.i.model.localeCompare(b.i.model) || (b.i.model_year ?? 0) - (a.i.model_year ?? 0));
  return scored.slice(0, limit).map((s) => s.i);
}

export function VehicleSearch<T extends Searchable>({ items, onPick }: { items: T[]; onPick: (item: T) => void }) {
  const [q, setQ] = useState("");
  const [active, setActive] = useState(0);
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  // A click or tap anywhere outside the search closes the results (the typed text stays).
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | TouchEvent) => { if (!rootRef.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    document.addEventListener("touchstart", close);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("touchstart", close); };
  }, [open]);
  const hits = useMemo(() => searchConfigs(items, q), [items, q]);
  const pick = (item: T) => { onPick(item); setQ(""); setActive(0); setOpen(false); };
  return (
    <div className="vehicle-search" data-testid="vehicle-search" ref={rootRef}>
      <input
        type="search"
        name="vehicle_search"
        placeholder="Search: e.g. Model 3, ID.4, 5e, Kona 2024…"
        aria-label="Search vehicles"
        aria-controls="vehicle-search-results"
        autoComplete="off"
        value={q}
        onChange={(e) => { setQ(e.target.value); setActive(0); setOpen(true); }}
        onFocus={() => setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, hits.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
          else if (e.key === "Enter") { e.preventDefault(); if (hits[active]) pick(hits[active]); }
          else if (e.key === "Escape") setOpen(false);
          else if (e.key === "Tab") setOpen(false);
        }}
      />
      {open && q.trim() && (
        <ul id="vehicle-search-results" className="vehicle-search-results">
          {hits.length ? hits.map((h, i) => (
            <li key={h.inventory_config_id}>
              <button type="button" className={i === active ? "active" : undefined} onMouseMove={() => setActive(i)} onClick={() => pick(h)}>
                <b>{h.make} {h.model}</b> {h.variant ?? ""} <span className="tag">{years(h)}{h.in_master ? "" : " · blocked"}</span>
              </button>
            </li>
          )) : <li className="tag">No vehicle matches “{q.trim()}”.</li>}
        </ul>
      )}
    </div>
  );
}
