// Standalone arithmetic for user-entered EUR scenarios.
// No catalogue, tax rules, external data or publication artifact.
const MAX_MONEY_CENTS = 1_000_000_000;

/** @param {unknown} value @param {string} label */
function moneyCents(value, label) {
  if (typeof value !== "string" || !/^\d{1,8}(?:[.,]\d{1,2})?$/.test(value.trim())) {
    throw new Error(label + ": enter a non-negative euro amount (maximum two decimal places).");
  }
  const [whole, fraction = ""] = value.trim().split(/[.,]/);
  const cents = Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
  if (!Number.isSafeInteger(cents) || cents > MAX_MONEY_CENTS) {
    throw new Error(label + ": amount exceeds the scenario limit of EUR 10,000,000.");
  }
  return cents;
}

/** @param {unknown} value @param {string} label @param {number} min @param {number} max */
function wholeNumber(value, label, min, max) {
  if (typeof value !== "string" || !/^\d{1,7}$/.test(value.trim())) {
    throw new Error(label + ": enter a whole number.");
  }
  const n = Number(value.trim());
  if (!Number.isSafeInteger(n) || n < min || n > max) {
    throw new Error(label + ": enter a value from " + min + " to " + max + ".");
  }
  return n;
}

/** Round signed integer cents per unit, half away from zero.
 * @param {number} cents @param {number} units
 */
function perUnit(cents, units) {
  const magnitude = Math.floor((Math.abs(cents) + Math.floor(units / 2)) / units);
  return magnitude === 0 ? 0 : cents < 0 ? -magnitude : magnitude;
}

/**
 * Nominal net ownership cost. All inputs are explicit user assumptions.
 * @param {{purchase: string, resale: string, running: string, finance: string, years: string, annualKm: string}} input
 */
export function estimateOwnership(input) {
  if (!input || typeof input !== "object") throw new Error("Enter scenario assumptions.");
  const purchase = moneyCents(input.purchase, "All-in purchase price");
  const resale = moneyCents(input.resale, "Net resale proceeds");
  const annualRunning = moneyCents(input.running, "Annual running costs");
  const finance = moneyCents(input.finance, "Total financing costs");
  const years = wholeNumber(input.years, "Ownership years", 1, 30);
  const annualKm = wholeNumber(input.annualKm, "Annual kilometres", 0, 1_000_000);
  const running = annualRunning * years;
  const depreciation = purchase - resale;
  const total = depreciation + running + finance;
  const distance = annualKm * years;
  return {
    purchase, resale, depreciation, running, finance, total,
    monthly: perUnit(total, years * 12),
    perKm: distance === 0 ? null : perUnit(total, distance),
    distance, years, evidence: "USER_ASSUMPTIONS_NOT_VERIFIED",
  };
}
