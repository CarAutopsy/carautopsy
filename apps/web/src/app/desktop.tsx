"use client";
// Desktop chrome for the calculator: menu bar, windows with working traffic lights, and a dock.
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { LangPicker } from "./lang";
import { Snow } from "./snow";
import { SoundToggle } from "./sound";
import { CountryPicker, type Market } from "./country";

type WinState = { min: Record<string, boolean>; max: string | null; setMin: (id: string, v: boolean) => void; setMax: (id: string | null) => void };
const Wins = createContext<WinState>({ min: {}, max: null, setMin: () => {}, setMax: () => {} });
/** Window state for content inside a window, e.g. to minimise its own window. */
export const useWindows = () => useContext(Wins);

export function Desktop({ children }: { children: ReactNode }) {
  const [min, setMinMap] = useState<Record<string, boolean>>({});
  const [max, setMax] = useState<string | null>(null);
  const setMin = (id: string, v: boolean) => setMinMap((m) => ({ ...m, [id]: v }));
  return <Wins.Provider value={{ min, max, setMin, setMax }}><div className="desktop"><Snow />{children}</div></Wins.Provider>;
}

export const THEMES = [
  { id: "midnight", label: "Midnight" },
  { id: "silky", label: "Silky Light" },
  { id: "minty", label: "Minty Light" },
  { id: "snow", label: "Snowy Navy" },
] as const;

export function ThemePicker() {
  const [theme, setTheme] = useState<string>("midnight");
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const itemRefs = useRef<Array<HTMLButtonElement | null>>([]);
  useEffect(() => setTheme(document.documentElement.dataset.theme ?? "midnight"), []);
  const pick = (next: string) => {
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("ca-theme", next); } catch { /* private mode: theme just isn't remembered */ }
    setTheme(next);
    setOpen(false);
    toggleRef.current?.focus();
  };
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { setOpen(false); toggleRef.current?.focus(); }
    };
    const onClick = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    // move focus into the menu when it opens
    const idx = Math.max(0, THEMES.findIndex((t) => t.id === theme));
    itemRefs.current[idx]?.focus();
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onClick);
    };
  }, [open, theme]);
  const current = THEMES.find((t) => t.id === theme) ?? THEMES[0];
  const moveFocus = (from: number, delta: number) => {
    const next = (from + delta + THEMES.length) % THEMES.length;
    itemRefs.current[next]?.focus();
  };
  return (
    <div className="theme-picker" ref={rootRef} data-testid="theme-picker">
      <button
        ref={toggleRef}
        type="button"
        className="theme-toggle"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Theme: ${current.label}`}
        data-testid="theme-toggle"
        onClick={() => setOpen((v) => !v)}
        title={current.label}
      >
        <span className={`sw sw-${current.id}`} aria-hidden="true" />
        <span className="label">{current.label}</span>
        <span aria-hidden="true" className="theme-caret">▾</span>
      </button>
      {open && (
        <div
          className="theme-menu"
          data-testid="theme-menu"
          role="menu"
          aria-label="Theme"
          onKeyDown={(e) => {
            const idx = itemRefs.current.findIndex((el) => el === document.activeElement);
            if (e.key === "ArrowDown") { e.preventDefault(); moveFocus(idx < 0 ? 0 : idx, 1); }
            else if (e.key === "ArrowUp") { e.preventDefault(); moveFocus(idx < 0 ? 0 : idx, -1); }
            else if (e.key === "Home") { e.preventDefault(); itemRefs.current[0]?.focus(); }
            else if (e.key === "End") { e.preventDefault(); itemRefs.current[THEMES.length - 1]?.focus(); }
          }}
        >
          {THEMES.map((t, i) => (
            <button
              key={t.id}
              ref={(el) => { itemRefs.current[i] = el; }}
              type="button"
              role="menuitemradio"
              aria-checked={theme === t.id}
              tabIndex={theme === t.id ? 0 : -1}
              data-testid="theme-option"
              data-theme-id={t.id}
              className={theme === t.id ? "theme-option active" : "theme-option"}
              onClick={() => pick(t.id)}
            >
              <span className={`sw sw-${t.id}`} aria-hidden="true" />
              <span>{t.label}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function Clock() {
  const [now, setNow] = useState<string>("");
  useEffect(() => {
    const tick = () => setNow(new Date().toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }));
    tick();
    const t = setInterval(tick, 15000);
    return () => clearInterval(t);
  }, []);
  return <span className="clock" suppressHydrationWarning>{now}</span>;
}

export function MenuBar({ market, onMarket }: { market?: Market; onMarket?: (m: Market) => void } = {}) {
  return (
    <header className="menubar">
      <span className="logo" aria-hidden>◐</span>
      <b className="appname">CarAutopsy</b>
      <span className="menu-item">Ownership cost</span>
      <span className="pill warn">shadow test</span>
      <span className="spacer" />
      {market && onMarket && <CountryPicker value={market} onChange={onMarket} />}
      <LangPicker />
      <ThemePicker />
      <SoundToggle />
      <Clock />
    </header>
  );
}

/** A window. The yellow light minimises it, the green one maximises it, the red one is a polite no-op (this window can't close). */
/** `openOn`: whenever this value changes (e.g. a new result), the window opens again so new content is never hidden. */
export function Win({ id, title, icon, accent = "teal", wide = false, children, testid, openOn }: { id: string; title: string; icon: string; accent?: string; wide?: boolean; children: ReactNode; testid?: string; openOn?: string }) {
  const { min, max, setMin, setMax } = useContext(Wins);
  // biome-ignore lint/correctness/useExhaustiveDependencies: reopen only when openOn changes
  useEffect(() => { if (openOn !== undefined) setMin(id, false); }, [openOn]);
  const isMin = !!min[id];
  const isMax = max === id;
  const [nope, setNope] = useState(false);
  return (
    <section id={`win-${id}`} tabIndex={-1} aria-label={title} className={`win accent-${accent}${wide || isMax ? " wide" : ""}${isMax ? " maxed" : ""}${isMin ? " minimised" : ""}${nope ? " nope" : ""}`} data-testid={testid}>
      <div className="titlebar">
        <span className="lights">
          <button type="button" className="light red" aria-label={`${title}: this window can't be closed`} onClick={() => { setNope(true); setTimeout(() => setNope(false), 450); }} />
          <button type="button" className="light yellow" aria-label={`${isMin ? "Restore" : "Minimise"} ${title}`} aria-expanded={!isMin} onClick={() => setMin(id, !isMin)} />
          <button type="button" className="light green" aria-label={`${isMax ? "Restore size of" : "Maximise"} ${title}`} onClick={() => { setMin(id, false); setMax(isMax ? null : id); }} />
        </span>
        <span className="wintitle"><span aria-hidden>{icon}</span> {title}</span>
      </div>
      <div className="winbody" hidden={isMin}>{children}</div>
    </section>
  );
}

/** Dock: jump to a window, restoring it if it was minimised. */
export function Dock({ items }: { items: { id: string; icon: string; label: string; show?: boolean }[] }) {
  const { min, setMin } = useContext(Wins);
  const [bounce, setBounce] = useState<string | null>(null);
  const go = (id: string) => {
    setMin(id, false);
    setBounce(id); setTimeout(() => setBounce(null), 600);
    const smooth = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    requestAnimationFrame(() => {
      const el = document.getElementById(`win-${id}`);
      el?.scrollIntoView({ behavior: smooth ? "smooth" : "auto", block: "start" });
      el?.focus({ preventScroll: true }); // move keyboard focus to the window the dock opened
    });
  };
  return (
    <nav className="dock" aria-label="Windows">
      {items.filter((i) => i.show !== false).map((i) => (
        <button key={i.id} type="button" className={`dock-item${bounce === i.id ? " bounce" : ""}`} onClick={() => go(i.id)} title={i.label} aria-label={`Show ${i.label}`}>
          <span aria-hidden>{i.icon}</span>{min[i.id] && <i className="dot" aria-hidden />}
        </button>
      ))}
    </nav>
  );
}
