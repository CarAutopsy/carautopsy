"use client";
// Language picker for the shadow calculator (German has full coverage incl. sentence patterns; the others translate exact interface strings from lang-extra.ts), shown next to the theme picker.
// The page is written in English; German is applied on the client by swapping
// interface text nodes. A MutationObserver keeps it applied while React
// re-renders (new results, toggles). Vehicle data, IDs, prices and engine
// output strings that are not in the table stay as they are.
// The choice persists under "carautopsy-lang" (same key as #452's toggle).
import { useEffect, useState, useSyncExternalStore } from "react";
import { EXTRA } from "./lang-extra";

export const LANG_KEY = "carautopsy-lang";
export const LANGUAGES = [
  { code: "en", flag: "🇬🇧", name: "English" },
  { code: "de", flag: "🇩🇪", name: "Deutsch" },
  { code: "fr", flag: "🇫🇷", name: "Français" },
  { code: "it", flag: "🇮🇹", name: "Italiano" },
  { code: "es", flag: "🇪🇸", name: "Español" },
  { code: "pt", flag: "🇵🇹", name: "Português" },
  { code: "nl", flag: "🇳🇱", name: "Nederlands" },
  { code: "pl", flag: "🇵🇱", name: "Polski" },
  { code: "cs", flag: "🇨🇿", name: "Čeština" },
  { code: "sv", flag: "🇸🇪", name: "Svenska" },
  { code: "da", flag: "🇩🇰", name: "Dansk" },
  { code: "nb", flag: "🇳🇴", name: "Norsk" },
  { code: "fi", flag: "🇫🇮", name: "Suomi" },
] as const;
export type Lang = (typeof LANGUAGES)[number]["code"];
const isLang = (v: string | null): v is Lang => LANGUAGES.some((l) => l.code === v);

// The chosen language as shared state, so components that render numbers (money above all)
// can follow it without the picker being threaded through every prop.
let currentLang: Lang = "en";
const langListeners = new Set<() => void>();
function publishLang(lang: Lang) {
  if (lang === currentLang) return;
  currentLang = lang;
  for (const notify of langListeners) notify();
}
export function useLang(): Lang {
  return useSyncExternalStore(
    (notify) => { langListeners.add(notify); return () => { langListeners.delete(notify); }; },
    () => currentLang,
    () => "en" as Lang,
  );
}

export const DE_EXACT: Record<string, string> = {
  "Ownership cost": "Besitzkosten",
  "Mute sounds": "Töne aus",
  "Turn sounds on": "Töne an",
  "shadow test": "Schattentest",
  "Vehicle ownership cost": "Fahrzeug-Besitzkosten",
  "SHADOW TEST — research data, not verified. Every result is a labelled user assumption: no identity, price, availability or statutory value is confirmed.":
    "SCHATTENTEST — Recherchedaten, nicht geprüft. Jedes Ergebnis ist eine gekennzeichnete Annahme des Nutzers: Keine Identität, kein Preis, keine Verfügbarkeit und kein gesetzlicher Wert ist bestätigt.",
  "Vehicle": "Fahrzeug",
  "Scenario": "Szenario",
  "Manufacturer": "Hersteller",
  "Model": "Modell",
  "Model year": "Modelljahr",
  "Variant": "Variante",
  "Year not stated in the ledger": "Jahr im Register nicht angegeben",
  "Country": "Land",
  "Austria": "Österreich",
  "Germany": "Deutschland",
  "New": "Neu",
  "Used": "Gebraucht",
  "Ownership start": "Besitzbeginn",
  "First registration": "Erstzulassung",
  "Annual mileage (km)": "Jahresfahrleistung (km)",
  "Ownership duration (years)": "Besitzdauer (Jahre)",
  "Electricity tariff (EUR/kWh)": "Stromtarif (EUR/kWh)",
  "Purchase, depreciation and financing": "Kauf, Wertverlust und Finanzierung",
  "Gross purchase price (EUR)": "Brutto-Kaufpreis (EUR)",
  "Residual value after the period (% of price)": "Restwert nach dem Zeitraum (% vom Preis)",
  "Financing": "Finanzierung",
  "Cash": "Barkauf",
  "Loan": "Kredit",
  "Down payment (EUR)": "Anzahlung (EUR)",
  "Nominal rate (% p.a.)": "Nominalzins (% p.a.)",
  "Term (months)": "Laufzeit (Monate)",
  "Vehicle inputs for the engine": "Fahrzeugdaten für die Berechnung",
  "Prefilled values are research reference values, not statutory evidence and not confirmed by anyone. A value counts as entered by you only after you type or change it. Fields marked missing must be supplied by you.":
    "Vorausgefüllte Werte sind Recherche-Referenzwerte, keine gesetzlichen Nachweise und von niemandem bestätigt. Ein Wert gilt erst als von Ihnen eingegeben, wenn Sie ihn tippen oder ändern. Als fehlend markierte Felder müssen Sie selbst ausfüllen.",
  "Unladen weight (kg), uncertain": "Eigengewicht (kg), unsicher",
  "Maximum permissible mass (kg)": "Höchstzulässige Gesamtmasse (kg)",
  "Continuous motor power (kW)": "Motor-Dauerleistung (kW)",
  "WLTP consumption (kWh/100 km)": "WLTP-Verbrauch (kWh/100 km)",
  "missing": "fehlt",
  "missing: not in the ledger for this vehicle, enter it": "fehlt: für dieses Fahrzeug nicht im Register, bitte eingeben",
  "entered or adopted by you": "von Ihnen eingegeben oder übernommen",
  "entered by you": "von Ihnen eingegeben",
  "research reference value, unverified": "Recherche-Referenzwert, ungeprüft",
  "All engine inputs present (still unverified).": "Alle Eingaben vorhanden (weiterhin ungeprüft).",
  "Calculate": "Berechnen",
  "Tick the box above to calculate.": "Kreuzen Sie das Feld oben an, um zu berechnen.",
  "Inputs changed since the last calculation: the previous figures are hidden. Calculate again.":
    "Eingaben seit der letzten Berechnung geändert: Die vorherigen Zahlen sind ausgeblendet. Bitte erneut berechnen.",
  "No result": "Kein Ergebnis",
  "No figures shown": "Keine Zahlen angezeigt",
  "Your result": "Ihr Ergebnis",
  "Illustrative estimate based on your assumptions. Not verified, not a quotation.":
    "Beispielhafte Schätzung auf Basis Ihrer Annahmen. Nicht geprüft, kein Angebot.",
  "Economic cost per month": "Wirtschaftliche Kosten pro Monat",
  "Cost per kilometre": "Kosten pro Kilometer",
  "Total economic cost": "Wirtschaftliche Gesamtkosten",
  "Purchase price": "Kaufpreis",
  "Depreciation (price minus residual value)": "Wertverlust (Preis minus Restwert)",
  "Electricity": "Strom",
  "Insurance": "Versicherung",
  "Maintenance": "Wartung",
  "Tyres": "Reifen",
  "Inspection": "Prüfung (Pickerl/HU)",
  "Motor-related tax": "Kfz-bezogene Steuer",
  "It is not the loan instalment.": "Sie ist nicht die Kreditrate.",
  "A cash purchase has no monthly payment.": "Ein Barkauf hat keine Monatsrate.",
  "📄 Open the one-page A4 summary": "📄 Einseitige A4-Zusammenfassung öffnen",
  "Technical audit": "Technische Prüfung",
  "Origin of the vehicle inputs": "Herkunft der Fahrzeugdaten",
  "Open the technical audit receipt": "Technischen Prüfbeleg öffnen",
  "Something went wrong": "Etwas ist schiefgelaufen",
  "Loaded.": "Geladen.",
  "Purchase and financing": "Kauf und Finanzierung",
  "Engine inputs": "Berechnungsdaten",
  "Result": "Ergebnis",
  "Find a vehicle": "Fahrzeug finden",
  "Full cost per km (lowest)": "Gesamtkosten pro km (niedrigste)",
  "Calculate full cost per km": "Gesamtkosten pro km berechnen",
  "Full cost / km": "Gesamtkosten / km",
  "Per month": "Pro Monat",
  "Price": "Preis",
  "Battery": "Batterie",
  "Consumption": "Verbrauch",
  "Power": "Leistung",
  "Rank by": "Reihung nach",
  "Energy cost per km (lowest)": "Energiekosten pro km (niedrigste)",
  "Price (lowest)": "Preis (niedrigster)",
  "Efficiency (lowest kWh/100 km)": "Effizienz (niedrigste kWh/100 km)",
  "Battery (largest)": "Batterie (größte)",
  "Estimated range (longest)": "Geschätzte Reichweite (längste)",
  "Price per battery kWh (lowest)": "Preis pro Batterie-kWh (niedrigster)",
  "Power (highest)": "Leistung (höchste)",
  "Only vehicles that can be calculated": "Nur berechenbare Fahrzeuge",
  "Reset filters": "Filter zurücksetzen",
  "Range (est.)": "Reichweite (geschätzt)",
  "Energy / km": "Energie / km",
  "Energy / 100 km": "Energie / 100 km",
  "No vehicle matches these filters. Widen a range or reset the filters.": "Kein Fahrzeug passt zu diesen Filtern. Bereich erweitern oder Filter zurücksetzen.",
  "Compare vehicles": "Fahrzeuge vergleichen",
  "Compare": "Vergleichen",
  "Difference from cheapest": "Differenz zum günstigsten",
  "Cheapest": "Günstigster",
  "Loading comparison…": "Vergleich wird geladen …",
  "not in the engine result": "nicht im Berechnungsergebnis",
  "no result": "kein Ergebnis",
  "Select up to 3 vehicles to compare": "Bis zu 3 Fahrzeuge zum Vergleichen auswählen",
  "Measure": "Kennzahl",
  "verified: yes": "geprüft: ja",
  "verified: no": "geprüft: nein",
};

export const DE_PATTERNS: [RegExp, string][] = [
  [/^(\d+) research configurations across (\d+) brands \((\d+) can be estimated, (\d+) blocked and shown with the reason\)\. (\d+) configurations in all\.$/,
    "$1 Recherche-Konfigurationen von $2 Marken ($3 berechenbar, $4 gesperrt und mit Grund angezeigt). Insgesamt $5 Konfigurationen."],
  [/^Missing inputs: (.*)$/, "Fehlende Eingaben: $1"],
  [/^Ownership cost over (\d+) years \((\d+) months\)$/, "Besitzkosten über $1 Jahre ($2 Monate)"],
  [/^Operating costs \((\d+) years\)$/, "Betriebskosten ($1 Jahre)"],
  [/^Residual value after (\d+) years \((.+)% of the price\)$/, "Restwert nach $1 Jahren ($2 % des Preises)"],
  [/^The monthly economic cost is the total spread over (\d+) months\. $/, "Die monatlichen wirtschaftlichen Kosten sind die Gesamtkosten verteilt auf $1 Monate. "],
  [/^Load (.+)$/, "$1 laden"],
  [/^reference scenario (.+), unverified assumption$/, "Referenzszenario $1, ungeprüfte Annahme"],
  [/^Price: (.*)$/, "Preis: $1"],
  [/^(\d+) matching$/, "$1 Treffer"],
  [/^(\S+) Austria$/, "$1 Österreich"],
  [/^(\S+) Germany$/, "$1 Deutschland"],
  [/^(\S+) Switzerland \(coming soon\)$/, "$1 Schweiz (demnächst)"],
  [/^(\S+) France \(coming soon\)$/, "$1 Frankreich (demnächst)"],
  [/^(\S+) Italy \(coming soon\)$/, "$1 Italien (demnächst)"],
  [/^Calculating (\d+) of (\d+)…$/, "Berechne $1 von $2 …"],
  [/^Runs the engine for the listed vehicles \(up to 60 at a time\) with your scenario: (\S+) years, (\S+) km a year, (cash|loan) purchase, (\S+)% residual\. Includes depreciation, energy, insurance, maintenance, tyres, inspection and tax\.(?: (\d+) calculated\.)?\s*$/,
    "Berechnet die gelisteten Fahrzeuge (bis zu 60 auf einmal) mit Ihrem Szenario: $1 Jahre, $2 km pro Jahr, Kauf ($3), $4 % Restwert. Enthält Wertverlust, Energie, Versicherung, Wartung, Reifen, Prüfung und Steuer. $5"],
  [/^Show (\d+) more$/, "$1 weitere anzeigen"],
  [/^Filter the (\d+) configurations by what matters to you\. Prices are the (AT|DE) research reference prices; energy cost per km uses your electricity tariff \((.+) EUR\/kWh\) and the WLTP consumption\. Range is estimated from usable battery and WLTP consumption\. All values are unverified research data\.$/,
    "Filtern Sie die $1 Konfigurationen nach dem, was Ihnen wichtig ist. Preise sind die $2-Recherche-Referenzpreise; die Energiekosten pro km nutzen Ihren Stromtarif ($3 EUR/kWh) und den WLTP-Verbrauch. Die Reichweite ist aus nutzbarer Batterie und WLTP-Verbrauch geschätzt. Alle Werte sind ungeprüfte Recherchedaten."],
  [/^No vehicle matches “(.*)”\.$/, "Kein Fahrzeug passt zu „$1“."],
  [/^Compare \((\d+)\)$/, "Vergleichen ($1)"],
  [/^All vehicles use the scenario currently set on this page: (\S+) years, (\S+) km a year, tariff (\S+) EUR\/kWh, (\S+)% residual, (cash|loan) purchase\.$/,
    "Alle Fahrzeuge nutzen das aktuell auf dieser Seite gesetzte Szenario: $1 Jahre, $2 km pro Jahr, Tarif $3 EUR/kWh, $4 % Restwert, Kauf ($5)."],
  [/^\+ (.+) \/ month · \+ (.+) total$/, "+ $1 / Monat · + $2 gesamt"],
  [/^\+ (.+) \/ month$/, "+ $1 / Monat"],
];

/** Interface text in the chosen language; English (or an untranslated string) stays as it is. */
export function translate(text: string, lang: Lang): string {
  if (lang === "en") return text;
  if (lang === "de") return toGerman(text);
  const table = EXTRA[lang];
  const trimmed = text.trim();
  if (!table || !trimmed || !Object.hasOwn(table, trimmed)) return text;
  const lead = text.slice(0, text.indexOf(trimmed));
  return lead + table[trimmed] + text.slice(lead.length + trimmed.length);
}

export function toGerman(text: string): string {
  const trimmed = text.trim();
  if (!trimmed) return text;
  const lead = text.slice(0, text.indexOf(trimmed));
  const trail = text.slice(lead.length + trimmed.length);
  if (Object.hasOwn(DE_EXACT, trimmed)) return lead + DE_EXACT[trimmed] + trail;
  for (const [re, rep] of DE_PATTERNS) if (re.test(text)) return text.replace(re, rep);
  for (const [re, rep] of DE_PATTERNS) if (re.test(trimmed)) return lead + trimmed.replace(re, rep) + trail;
  return text;
}

// Text we wrote, per node, so React's own English updates are told apart from ours.
const written = new WeakMap<Text, string>();
const english = new WeakMap<Text, string>();

function remember(node: Text): string {
  const current = node.nodeValue ?? "";
  if (written.get(node) !== current) english.set(node, current);
  return english.get(node) ?? current;
}

// JSX like {"{n} configurations across {m} brands"} renders as several sibling
// text nodes. Translate the joined sentence, put it in the first node and empty
// the rest; English restores each node's own text.
function applyGroup(parent: Element, lang: Lang): boolean {
  // React separates adjacent text pieces with comment nodes; those don't count.
  const kids = Array.from(parent.childNodes).filter((k) => k.nodeType !== Node.COMMENT_NODE);
  if (kids.length < 2 || !kids.every((k) => k.nodeType === Node.TEXT_NODE)) return false;
  const texts = kids as Text[];
  const ens = texts.map(remember);
  const joined = ens.join("");
  const de = translate(joined, lang);
  const out = de === joined ? ens : [de, ...ens.slice(1).map(() => "")];
  texts.forEach((t, i) => { if (t.nodeValue !== out[i]) t.nodeValue = out[i]; written.set(t, out[i]); });
  return true;
}

function applyTo(node: Text, lang: Lang) {
  const parent = node.parentElement;
  if (!parent || parent.closest(".lang-picker, script, style, input, textarea, .mono")) return;
  if (applyGroup(parent, lang)) return;
  const current = node.nodeValue ?? "";
  if (written.get(node) !== current) english.set(node, current); // React (or first sight) set English text
  const en = english.get(node) ?? current;
  const next = translate(en, lang);
  if (next !== current) node.nodeValue = next;
  written.set(node, next);
}

function applyAll(root: Node, lang: Lang) {
  if (root.nodeType === Node.TEXT_NODE) { applyTo(root as Text, lang); return; }
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) applyTo(n as Text, lang);
}

export function LangPicker() {
  const [lang, setLang] = useState<Lang>("en");
  useEffect(() => {
    try { const saved = localStorage.getItem(LANG_KEY); if (isLang(saved)) { publishLang(saved); setLang(saved); } } catch { /* private mode */ }
  }, []);
  useEffect(() => {
    document.documentElement.lang = lang;
    applyAll(document.body, lang);
    const obs = new MutationObserver((records) => {
      for (const r of records) {
        if (r.type === "characterData") applyTo(r.target as Text, lang);
        else for (const n of Array.from(r.addedNodes)) applyAll(n, lang);
      }
    });
    obs.observe(document.body, { subtree: true, childList: true, characterData: true });
    return () => obs.disconnect();
  }, [lang]);
  const pick = (next: Lang) => {
    try { localStorage.setItem(LANG_KEY, next); } catch { /* private mode: choice just isn't remembered */ }
    publishLang(next);
    setLang(next);
  };
  return (
    <label className="lang-picker country-picker" data-testid="lang-picker">
      <span className="sr-only">Language</span>
      <select name="lang" aria-label="Language" value={lang} onChange={(e) => { if (isLang(e.target.value)) pick(e.target.value); }}>
        {LANGUAGES.map((l) => <option key={l.code} value={l.code}>{`${l.flag} ${l.name}`}</option>)}
      </select>
    </label>
  );
}
