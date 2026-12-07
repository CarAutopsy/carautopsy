// Illustrative business ownership arithmetic. This is not tax advice and does
// not assert statutory deductibility. All rates are explicit user assumptions.
// Base ownership arithmetic is delegated to the existing estimate contract.
import { estimateOwnership } from "../app/estimate/ownership.mjs";

export type BusinessInput = {
  purchase: string;
  resale: string;
  running: string;
  finance: string;
  years: string;
  annualKm: string;
  vatRatePct: string;
  deductiblePct: string;
  taxRatePct: string;
};

function percentage(value: unknown, label: string): number {
  if (typeof value !== "string" || !/^\d{1,3}(?:[.,]\d{1,2})?$/.test(value.trim())) {
    throw new Error(label + ": enter a percentage from 0 to 100.");
  }
  const n = Number(value.trim().replace(",", "."));
  if (!Number.isFinite(n) || n < 0 || n > 100) {
    throw new Error(label + ": enter a percentage from 0 to 100.");
  }
  return n;
}

function perUnit(cents: number, units: number): number {
  const magnitude = Math.floor((Math.abs(cents) + Math.floor(units / 2)) / units);
  return magnitude === 0 ? 0 : cents < 0 ? -magnitude : magnitude;
}

export function businessEstimate(input: BusinessInput) {
  const base = estimateOwnership({
    purchase: input.purchase,
    resale: input.resale,
    running: input.running,
    finance: input.finance,
    years: input.years,
    annualKm: input.annualKm,
  });
  const vatRate = percentage(input.vatRatePct, "VAT rate");
  const deductible = percentage(input.deductiblePct, "Deductible share");
  const taxRate = percentage(input.taxRatePct, "Tax rate");
  const vatRecoverable = Math.round(base.purchase * vatRate / (100 + vatRate));
  const deductibleBase = Math.max(0, base.running + base.finance);
  const taxShield = Math.round(deductibleBase * deductible / 100 * taxRate / 100);
  const total = base.total - vatRecoverable - taxShield;
  const distance = base.distance;
  return {
    ...base,
    vatRatePct: vatRate,
    deductiblePct: deductible,
    taxRatePct: taxRate,
    vatRecoverable,
    taxShield,
    businessTotal: total,
    businessMonthly: perUnit(total, base.years * 12),
    businessPerKm: distance === 0 ? null : perUnit(total, distance),
    evidence: "USER_ASSUMPTIONS_NOT_VERIFIED",
  };
}
