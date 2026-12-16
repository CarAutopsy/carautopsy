// DE/EN language toggle for the ledger preview (port of #452's SiteHeader toggle).
// The page is rendered in English on the server; this client script swaps the
// interface text (header, filters, pills, counts, pagination) to German and
// back. Vehicle data, record values and provenance text are never translated.
// The choice persists in localStorage under the same key as the Next.js
// LanguageProvider ("carautopsy-lang").

export const LANG_STORAGE_KEY = "carautopsy-lang";

export const LANG_TOGGLE_HTML = `<div class="lang-toggle no-print" role="group" aria-label="Language"><button type="button" data-lang="de" aria-pressed="false">DE</button><button type="button" data-lang="en" aria-pressed="true">EN</button></div>`;

export const LANG_CSS = `.lang-toggle{margin-left:auto;display:inline-flex;gap:2px;padding:2px;border:1px solid #3d5753;border-radius:6px;background:#1d3230}.lang-toggle button{font:600 12px system-ui,sans-serif;color:#cfe3df;background:none;border:0;border-radius:4px;padding:4px 8px;cursor:pointer}.lang-toggle button[aria-pressed="true"]{background:#059669;color:#fff}`;

// Exact interface strings (trimmed text content) → German.
export const DE_EXACT = {
  "Evidence-Backed European Vehicle Inventory & TCO Readiness": "Belegbasierter europäischer Fahrzeugbestand & TCO-Bereitschaft",
  "Consolidated vehicle database": "Konsolidierte Fahrzeugdatenbank",
  "All Records": "Alle Einträge",
  "Tesla": "Tesla", "BYD": "BYD", "XPeng": "XPeng", "EXEED (CN)": "EXEED (CN)",
  "Search / Code": "Suche / Code",
  "Segment": "Segment",
  "Manufacturer": "Hersteller",
  "Powertrain": "Antrieb",
  "TCO Readiness": "TCO-Bereitschaft",
  "Record type": "Eintragstyp",
  "Sort": "Sortierung",
  "Apply": "Anwenden",
  "All segments": "Alle Segmente",
  "All manufacturers": "Alle Hersteller",
  "All powertrains": "Alle Antriebe",
  "All readiness": "Alle Stufen",
  "All record types": "Alle Eintragstypen",
  "European commercial": "Europäischer Handel",
  "Historical research": "Historische Recherche",
  "Non-European research": "Außereuropäische Recherche",
  "Research gap (family only)": "Recherchelücke (nur Baureihe)",
  "TCO Ready (AT / DE)": "TCO-bereit (AT / DE)",
  "EU Missing Statutory Fields": "EU: fehlende gesetzliche Felder",
  "Research Only (not TCO-ready)": "Nur Recherche (nicht TCO-bereit)",
  "Default (make & model)": "Standard (Marke & Modell)",
  "Price (low to high)": "Preis (aufsteigend)",
  "Power (high to low)": "Leistung (absteigend)",
  "Field coverage (high to low)": "Feldabdeckung (absteigend)",
  "Reset filters": "Filter zurücksetzen",
  "Reset all filters": "Alle Filter zurücksetzen",
  "No matching vehicles": "Keine passenden Fahrzeuge",
  "No records match the active filters:": "Keine Einträge passen zu den aktiven Filtern:",
  "No records are available in this view.": "In dieser Ansicht sind keine Einträge vorhanden.",
  "Search:": "Suche:", "Make:": "Marke:", "Segment:": "Segment:", "Powertrain:": "Antrieb:",
  "TCO readiness:": "TCO-Bereitschaft:", "Record type:": "Eintragstyp:",
  "← Prev": "← Zurück",
  "Next →": "Weiter →",
  "Specifications": "Technische Daten",
  "Not available in this record": "In diesem Eintrag nicht verfügbar",
};

// Interface strings with numbers → German. Applied in order to trimmed text.
export const DE_PATTERNS = [
  [/^European Commercial \((.+)\)$/, "Europäischer Handel ($1)"],
  [/^Historical Research \((.+)\)$/, "Historische Recherche ($1)"],
  [/^Non-European Research \((.+)\)$/, "Außereuropäische Recherche ($1)"],
  [/^(.+) EV Op\. \+ Tax Scenarios$/, "$1 E-Auto-Betriebs- + Steuerszenarien"],
  [/^(.+) EV Operating & Tax Scenarios$/, "$1 E-Auto-Betriebs- & Steuerszenarien"],
  [/^TCO Ready \((.+)\)$/, "TCO-bereit ($1)"],
  [/^Near TCO-Ready \((.+)\)$/, "Fast TCO-bereit ($1)"],
  [/^(\d[\d,.]*) matching records(.*)$/, "$1 passende Einträge$2"],
  [/ · Showing (\d+)–(\d+) of (\d+)/, " · Angezeigt $1–$2 von $3"],
  [/^Page (\d+) of (\d+)$/, "Seite $1 von $2"],
  [/^Provenance, conflicts & safeguards \((\d+)\)$/, "Herkunft, Konflikte & Schutzregeln ($1)"],
];

export function translateToGerman(text) {
  const trimmed = text.trim();
  if (!trimmed) return text;
  const lead = text.slice(0, text.indexOf(trimmed));
  const trail = text.slice(lead.length + trimmed.length);
  if (Object.hasOwn(DE_EXACT, trimmed)) return lead + DE_EXACT[trimmed] + trail;
  let out = trimmed;
  for (const [re, rep] of DE_PATTERNS) out = out.replace(re, rep);
  return out === trimmed ? text : lead + out + trail;
}

// Only interface chrome is walked; vehicle cards' data (dd) is left alone.
const SCOPE = "header, main > h1, .pills, form.filters, p.result, .pagination, .empty-state, #catalogue dt, #catalogue details.audit > summary";

export const LANG_SCRIPT = `<script>(function(){
var KEY=${JSON.stringify(LANG_STORAGE_KEY)};
var EXACT=${JSON.stringify(DE_EXACT)};
var PATTERNS=${JSON.stringify(DE_PATTERNS.map(([re, rep]) => [re.source, rep]))}.map(function(p){return [new RegExp(p[0]),p[1]];});
${translateToGerman.toString().replace("Object.hasOwn(DE_EXACT, trimmed)", "Object.prototype.hasOwnProperty.call(EXACT, trimmed)").replace("DE_EXACT[trimmed]", "EXACT[trimmed]").replace("DE_PATTERNS", "PATTERNS")}
var originals=new Map();
function nodes(){var out=[];document.querySelectorAll(${JSON.stringify(SCOPE)}).forEach(function(root){var w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);var n;while((n=w.nextNode())){if(!n.parentElement.closest(".lang-toggle"))out.push(n);}});return out;}
function apply(lang){
  nodes().forEach(function(n){if(!originals.has(n))originals.set(n,n.nodeValue);var en=originals.get(n);n.nodeValue=lang==="de"?translateToGerman(en):en;});
  var input=document.querySelector('form.filters input[name="q"]');
  if(input){if(!input.dataset.enPlaceholder)input.dataset.enPlaceholder=input.placeholder;input.placeholder=input.dataset.enPlaceholder;}
  document.documentElement.lang=lang;
  document.querySelectorAll(".lang-toggle button").forEach(function(b){b.setAttribute("aria-pressed",String(b.dataset.lang===lang));});
}
var initial="en";try{if(localStorage.getItem(KEY)==="de")initial="de";}catch(e){}
document.querySelectorAll(".lang-toggle button").forEach(function(b){b.addEventListener("click",function(){try{localStorage.setItem(KEY,b.dataset.lang);}catch(e){}apply(b.dataset.lang);});});
apply(initial);
})();</script>`;
