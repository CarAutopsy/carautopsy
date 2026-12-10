import { THEMES, THEME_LABELS } from "./themes.mjs";
import { SUPPORTED_LOCALES, LOCALE_LABELS, resolveLocale, t } from "./i18n.mjs";

const escape = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const labels = {
  en: ["Ownership Calculator", "Vehicle Database"],
  de: ["Autokostenrechner", "Fahrzeugdatenbank"],
  fr: ["Calcul des coûts", "Base de véhicules"],
  it: ["Calcolo dei costi", "Database veicoli"],
};
export function renderAppHeader(locale = "en", active = "ownership") {
  locale = resolveLocale(locale);
  const links = labels[locale];
  const lang = encodeURIComponent(locale);
  return `<header class="app-header no-print"><div class="brand-wrap"><a class="brand" href="/?lang=${lang}">CarAutopsy</a></div><nav class="top-nav" aria-label="Primary navigation"><a href="/?lang=${lang}" class="nav-link${active === "ownership" ? " active" : ""}">${escape(links[0])}</a><a href="/database?lang=${lang}" class="nav-link${active === "database" ? " active" : ""}">${escape(links[1])}</a><select id="app-language" aria-label="Language">${SUPPORTED_LOCALES.map(code => `<option value="${code}"${code === locale ? " selected" : ""}>${escape(LOCALE_LABELS[code])}</option>`).join("")}</select><select id="theme-select" class="theme-select" aria-label="${escape(t(locale,"themeLabel"))}">${THEMES.map(name => `<option value="${name}">${escape(THEME_LABELS[name])}</option>`).join("")}</select></nav></header>`;
}
export const APP_SHELL_CSS = `
html,body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.app-header{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;padding:15px max(20px,calc((100vw - 1200px)/2));background:var(--header-bg);color:var(--header-text);border-bottom:3px solid var(--header-accent)}
.app-header .brand{font-size:21px;font-weight:800;letter-spacing:-.02em;color:var(--header-text);text-decoration:none}
.app-header .top-nav{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.app-header .nav-link,.app-header select{width:auto;padding:8px 12px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font:inherit;font-size:13px;font-weight:650;text-decoration:none}
.app-header .nav-link.active{background:var(--accent);color:var(--accent-text)}
main{max-width:1240px;margin:auto;padding:22px 20px 64px;box-sizing:border-box}
@media(max-width:700px){main{padding:16px 12px 48px}.app-header{padding:12px}.app-header .top-nav{gap:6px}}
@media print{.app-header{display:none!important}}
`;
export const APP_SHELL_SCRIPT = `<script type="module">
import { resolveTheme, THEME_STORAGE_KEY } from "/themes.mjs";
const control = document.getElementById("theme-select");
const apply = value => { const theme = resolveTheme(value); if(theme === "light") document.documentElement.removeAttribute("data-theme"); else document.documentElement.setAttribute("data-theme",theme); if(control) control.value=theme; try{localStorage.setItem(THEME_STORAGE_KEY,theme)}catch{} };
let saved="light";try{saved=localStorage.getItem(THEME_STORAGE_KEY)||"light"}catch{};apply(saved);
control?.addEventListener("change",()=>apply(control.value));
document.getElementById("app-language")?.addEventListener("change",event=>{const url=new URL(location.href);url.searchParams.set("lang",event.target.value);location.assign(url.href)});
</script>`;
