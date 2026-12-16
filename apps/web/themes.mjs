// Browser-safe 5-theme palette system (Light, Dark, Mint, Office Blue, Festive).
// Shared across `/` and `/workspace`; persisted client-side under localStorage key "carautopsy_theme".

export const THEME_STORAGE_KEY = "carautopsy_theme";
export const THEMES = Object.freeze(["light", "dark", "mint", "office-blue", "festive"]);

export const THEME_LABELS = Object.freeze({
  light: "Light",
  dark: "Dark",
  mint: "Mint",
  "office-blue": "Office Blue",
  festive: "Festive",
});

export const THEME_TOKENS = Object.freeze({
  light: {
    "--bg": "#f1f5f9",
    "--surface": "#ffffff",
    "--surface-alt": "#f8fafc",
    "--text": "#0f172a",
    "--muted": "#475569",
    "--border": "#cbd5e1",
    "--border-soft": "#e2e8f0",
    "--header-bg": "#0f172a",
    "--header-text": "#ffffff",
    "--header-muted": "#cbd5e1",
    "--header-accent": "#10b981",
    "--primary": "#0284c7",
    "--primary-text": "#ffffff",
    "--secondary": "#0f766e",
    "--secondary-text": "#ffffff",
    "--note-bg": "#f0fdfa",
    "--note-border": "#0f766e",
    "--accent": "#10b981",
    "--accent-text": "#0f172a",
    "--shadow": "0 8px 24px rgba(15, 23, 42, .06)",
  },
  dark: {
    "--bg": "#0b1120",
    "--surface": "#111827",
    "--surface-alt": "#1e293b",
    "--text": "#f1f5f9",
    "--muted": "#94a3b8",
    "--border": "#334155",
    "--border-soft": "#1e293b",
    "--header-bg": "#030712",
    "--header-text": "#f8fafc",
    "--header-muted": "#94a3b8",
    "--header-accent": "#10b981",
    "--primary": "#38bdf8",
    "--primary-text": "#082f49",
    "--secondary": "#10b981",
    "--secondary-text": "#022c22",
    "--note-bg": "#0f2924",
    "--note-border": "#10b981",
    "--accent": "#10b981",
    "--accent-text": "#022c22",
    "--shadow": "0 10px 28px rgba(0, 0, 0, .45)",
  },
  mint: {
    "--bg": "#ecfdf5",
    "--surface": "#ffffff",
    "--surface-alt": "#f0fdfa",
    "--text": "#064e3b",
    "--muted": "#047857",
    "--border": "#a7f3d0",
    "--border-soft": "#d1fae5",
    "--header-bg": "#065f46",
    "--header-text": "#ffffff",
    "--header-muted": "#a7f3d0",
    "--header-accent": "#34d399",
    "--primary": "#059669",
    "--primary-text": "#ffffff",
    "--secondary": "#0f766e",
    "--secondary-text": "#ffffff",
    "--note-bg": "#d1fae5",
    "--note-border": "#059669",
    "--accent": "#34d399",
    "--accent-text": "#064e3b",
    "--shadow": "0 8px 22px rgba(6, 95, 70, .08)",
  },
  "office-blue": {
    "--bg": "#eff6ff",
    "--surface": "#ffffff",
    "--surface-alt": "#f8fafc",
    "--text": "#1e3a8a",
    "--muted": "#475569",
    "--border": "#bfdbfe",
    "--border-soft": "#dbeafe",
    "--header-bg": "#1e3a8a",
    "--header-text": "#ffffff",
    "--header-muted": "#bfdbfe",
    "--header-accent": "#60a5fa",
    "--primary": "#2563eb",
    "--primary-text": "#ffffff",
    "--secondary": "#1d4ed8",
    "--secondary-text": "#ffffff",
    "--note-bg": "#dbeafe",
    "--note-border": "#2563eb",
    "--accent": "#3b82f6",
    "--accent-text": "#ffffff",
    "--shadow": "0 8px 22px rgba(30, 58, 138, .08)",
  },
  festive: {
    "--bg": "#fefaf6",
    "--surface": "#ffffff",
    "--surface-alt": "#fff1f2",
    "--text": "#1c1917",
    "--muted": "#57534e",
    "--border": "#fecdd3",
    "--border-soft": "#ffe4e6",
    "--header-bg": "#14532d",
    "--header-text": "#fffbeb",
    "--header-muted": "#fde68a",
    "--header-accent": "#dc2626",
    "--primary": "#b91c1c",
    "--primary-text": "#ffffff",
    "--secondary": "#15803d",
    "--secondary-text": "#ffffff",
    "--note-bg": "#fef3c7",
    "--note-border": "#d97706",
    "--accent": "#d97706",
    "--accent-text": "#ffffff",
    "--shadow": "0 8px 24px rgba(127, 29, 29, .09)",
  },
});

export function resolveTheme(input) {
  if (typeof input !== "string" || !input.trim()) return "light";
  const norm = input.trim().toLowerCase();
  return THEMES.includes(norm) ? norm : "light";
}

function tokenBlock(tokens) {
  return Object.entries(tokens)
    .map(([k, v]) => `${k}:${v}`)
    .join(";");
}

export const THEME_CSS = `:root{${tokenBlock(THEME_TOKENS.light)}}`
  + THEMES.filter(name => name !== "light")
      .map(name => `:root[data-theme="${name}"]{${tokenBlock(THEME_TOKENS[name])}}`)
      .join("");
