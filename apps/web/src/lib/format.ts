// One money formatter for the whole site: the language chosen in the menu bar
// decides the locale, so a page never mixes "0.38 €", "0,38 €" and "€ 478,53".
export const MONEY_LOCALES: Record<string, string> = {
  en: "en-IE", de: "de-AT", fr: "fr-FR", it: "it-IT", es: "es-ES", pt: "pt-PT", nl: "nl-NL",
  pl: "pl-PL", cs: "cs-CZ", sv: "sv-SE", da: "da-DK", nb: "nb-NO", fi: "fi-FI",
};

export function moneyLocale(lang: string) {
  return MONEY_LOCALES[lang] ?? MONEY_LOCALES.en;
}

/** EUR in the chosen language; anything that is not a finite number is "–", never 0. */
export function formatEur(value: unknown, lang: string, digits = 2) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "–";
  return new Intl.NumberFormat(moneyLocale(lang), {
    style: "currency", currency: "EUR", minimumFractionDigits: digits, maximumFractionDigits: digits,
  }).format(value);
}

export function kwFromWatts(value: unknown) {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) return "Unavailable";
  const n = value;
  return `${(n / 1000).toFixed(0)} kW`;
}

export function kwhFromWh(value: unknown) {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) return "Unavailable";
  const n = value;
  return `${(n / 1000).toFixed(0)} kWh`;
}

export function kwhPer100kmFromWhKm(value: unknown) {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) return "Unavailable";
  const n = value;
  return `${(n / 10).toFixed(1)} kWh/100 km`;
}

export function kmFromMetres(value: unknown) {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) return "Unavailable";
  const n = value;
  return `${(n / 1000).toFixed(0)} km`;
}

export function powertrainLabel(value: unknown) {
  const labels: Record<string, string> = {
    bev: "Battery electric",
    ice_petrol: "Petrol",
    ice_diesel: "Diesel",
    hev: "Hybrid",
    phev: "Plug-in hybrid",
    fcev: "Fuel cell",
  };
  return labels[String(value)] || String(value ?? "Unavailable");
}

export function drivetrainLabel(value: unknown) {
  const labels: Record<string, string> = {
    fwd: "Front-wheel drive",
    rwd: "Rear-wheel drive",
    awd: "All-wheel drive",
    "4wd": "Four-wheel drive",
  };
  return labels[String(value)] || String(value ?? "Unavailable");
}
