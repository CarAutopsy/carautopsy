"use client";

import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";

export type EstimationTier =
  | "E1_CROSS_MARKET"
  | "E2_TRIM_INTERPOLATION"
  | "E3_PRESS_OR_DEALER";

export interface EstimatedBadgeProps {
  tier: EstimationTier;
  basis: string;
  estimatedAt?: string;
}

const TIER_LABELS: Record<EstimationTier, string> = {
  E1_CROSS_MARKET: "E1 · VAT-adjusted proxy",
  E2_TRIM_INTERPOLATION: "E2 · Sibling-trim interpolation",
  E3_PRESS_OR_DEALER: "E3 · Press / dealer listing",
};

export function EstimatedBadge({ tier, basis, estimatedAt }: EstimatedBadgeProps) {
  const [mode, setMode] = useState<"closed" | "hover" | "pinned">("closed");
  const open = mode !== "closed";
  const popoverId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (mode !== "hover") return;
    const dismiss = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMode("closed");
    };
    window.addEventListener("keydown", dismiss);
    return () => window.removeEventListener("keydown", dismiss);
  }, [mode]);

  return (
    <div
      className="relative inline-flex items-center"
      onPointerEnter={(event) => {
        if (event.pointerType === "mouse") {
          setMode((current) => current === "closed" ? "hover" : current);
        }
      }}
      onPointerLeave={() => setMode((current) => current === "hover" ? "closed" : current)}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setMode("closed");
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          event.stopPropagation();
          setMode("closed");
          buttonRef.current?.focus();
        }
      }}
    >
      <button
        ref={buttonRef}
        type="button"
        aria-expanded={open}
        aria-controls={open ? popoverId : undefined}
        aria-describedby={open ? popoverId + "-basis" : undefined}
        onClick={() => setMode((current) => current === "pinned" ? "closed" : "pinned")}
        className="ml-1.5 inline-flex items-center rounded-full border border-amber-400/60 bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900 hover:bg-amber-200 focus:outline-none focus:ring-2 focus:ring-amber-500"
      >
        ~ Est.
      </button>

      {open && (
        <div
          id={popoverId}
          onFocus={() => setMode("pinned")}
          className="absolute left-0 top-full z-50 w-72 rounded-lg border border-amber-300 bg-white p-3 text-left text-xs text-slate-800 shadow-lg"
        >
          <div className="font-semibold text-amber-900">{TIER_LABELS[tier]}</div>
          <p id={popoverId + "-basis"} className="mt-1 text-slate-700">{basis}</p>
          {estimatedAt && (
            <p className="mt-1 text-[11px] text-slate-500">Estimated: {estimatedAt}</p>
          )}
          <p className="mt-1.5 text-[11px] text-amber-800">
            Display estimate only.
          </p>
          <Link
            href="/handbook#badges"
            className="mt-2 inline-block font-semibold text-sky-700 underline hover:text-sky-900"
          >
            Learn more about estimates
          </Link>
        </div>
      )}
    </div>
  );
}
