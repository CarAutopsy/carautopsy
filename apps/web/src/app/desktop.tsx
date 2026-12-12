"use client";
// Desktop chrome for the calculator: menu bar, windows with working traffic lights, and a dock.
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

type WinState = { min: Record<string, boolean>; max: string | null; setMin: (id: string, v: boolean) => void; setMax: (id: string | null) => void };
const Wins = createContext<WinState>({ min: {}, max: null, setMin: () => {}, setMax: () => {} });

export function Desktop({ children }: { children: ReactNode }) {
  const [min, setMinMap] = useState<Record<string, boolean>>({});
  const [max, setMax] = useState<string | null>(null);
  const setMin = (id: string, v: boolean) => setMinMap((m) => ({ ...m, [id]: v }));
  return <Wins.Provider value={{ min, max, setMin, setMax }}><div className="desktop">{children}</div></Wins.Provider>;
}

export const THEMES = [
  { id: "dark", label: "Classic Dark" },
  { id: "light", label: "Light" },
  { id: "mint", label: "Dark Mint" },
  { id: "office", label: "Office Blue" },
] as const;

export function ThemePicker() {
  const [theme, setTheme] = useState<string>("dark");
  useEffect(() => setTheme(document.documentElement.dataset.theme ?? "dark"), []);
  const pick = (next: string) => {
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("ca-theme", next); } catch { /* private mode: theme just isn't remembered */ }
    setTheme(next);
  };
  return (
    <fieldset className="theme-picker" aria-label="Theme">
      {THEMES.map((t) => (
        <button key={t.id} type="button" aria-pressed={theme === t.id} onClick={() => pick(t.id)} title={t.label}>
          <span className={`sw sw-${t.id}`} aria-hidden /><span className="label">{t.label}</span>
        </button>
      ))}
    </fieldset>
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

export function MenuBar() {
  return (
    <header className="menubar">
      <span className="logo" aria-hidden>◐</span>
      <b className="appname">CarAutopsy</b>
      <span className="menu-item">Ownership cost</span>
      <span className="pill warn">shadow test</span>
      <span className="spacer" />
      <ThemePicker />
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
