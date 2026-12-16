"use client";
import { useEffect, useId, useRef, useState } from "react";
import { BrandLogo } from "./BrandName";

// Select-only combobox for the calculator's manufacturer picker (WAI-ARIA pattern):
// a button with role="combobox" opens a role="listbox" of role="option" entries, each
// showing the brand logo. Keyboard: ArrowUp/Down/Home/End move, Enter/Space pick,
// Escape closes, printable keys type-ahead (closed: picks, open: moves the highlight),
// clicking outside closes. A visually hidden native <select name="make"> mirrors the
// same options and stays in sync so e2e journeys using page.selectOption keep working.
export function MakePicker({ options, value, onChange, label }: { options: string[]; value: string; onChange: (make: string) => void; label: string }) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLSpanElement>(null);
  const btnRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const ta = useRef({ str: "", t: 0 });
  const listId = useId();
  const activeRef = useRef(active);
  activeRef.current = active;
  const openRef = useRef(open);
  openRef.current = open;

  // click (or touch) outside the picker closes the listbox
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | TouchEvent) => { if (!rootRef.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    document.addEventListener("touchstart", close);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("touchstart", close); };
  }, [open]);

  // opening highlights the selected option; the list scrolls it into view (without scrolling the page)
  useEffect(() => {
    if (open) setActive(Math.max(0, options.indexOf(value)));
  }, [open, options, value]);
  useEffect(() => {
    const list = listRef.current;
    const opt = list?.children[active] as HTMLElement | undefined;
    if (!open || !list || !opt) return;
    const top = opt.offsetTop, bottom = top + opt.offsetHeight;
    if (top < list.scrollTop) list.scrollTop = top;
    else if (bottom > list.scrollTop + list.clientHeight) list.scrollTop = bottom - list.clientHeight;
  }, [open, active]);

  const choose = (mk: string) => { onChange(mk); setOpen(false); btnRef.current?.focus(); };
  const move = (delta: number) => { const n = options.length; if (n) setActive(((activeRef.current + delta) % n + n) % n); };
  const typeahead = (ch: string) => {
    const n = options.length;
    if (!n || !ch.trim()) return;
    const now = Date.now();
    const prev = now - ta.current.t < 500 ? ta.current.str : "";
    let s = (prev + ch).toLowerCase();
    const from = (needle: string, start: number) => {
      for (let k = 0; k < n; k++) if (options[(start + k) % n].toLowerCase().startsWith(needle)) return (start + k) % n;
      return -1;
    };
    let idx = from(s, 0);
    if (idx === -1 && s.length > 1) { // same key repeated: cycle through options starting with that character
      s = ch.toLowerCase();
      idx = from(s, activeRef.current + 1);
      if (idx === -1) idx = from(s, 0);
    }
    ta.current = { str: s, t: now };
    if (idx === -1) return;
    if (openRef.current) setActive(idx); else choose(options[idx]);
  };
  const onKey = (e: React.KeyboardEvent) => {
    const k = e.key;
    if (k === "Escape" && openRef.current) { e.preventDefault(); setOpen(false); return; }
    if (!openRef.current) {
      if (k === "ArrowDown" || k === "ArrowUp") { e.preventDefault(); setOpen(true); }
      else if (k.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) typeahead(k); // Enter/Space toggle via the button itself
      return;
    }
    if (k === "ArrowDown") { e.preventDefault(); move(1); }
    else if (k === "ArrowUp") { e.preventDefault(); move(-1); }
    else if (k === "Home") { e.preventDefault(); if (options.length) setActive(0); }
    else if (k === "End") { e.preventDefault(); if (options.length) setActive(options.length - 1); }
    else if (k === "Enter" || k === " ") { e.preventDefault(); if (options.length) choose(options[activeRef.current]); }
    else if (k === "Tab") setOpen(false);
    else if (k.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) typeahead(k);
  };

  return (
    <span className="make-picker" ref={rootRef} data-open={open || undefined}>
      <button
        type="button"
        ref={btnRef}
        className="make-combobox"
        role="combobox"
        aria-expanded={open}
        aria-haspopup="listbox"
        aria-controls={open ? listId : undefined}
        aria-activedescendant={open ? `${listId}-opt-${active}` : undefined}
        aria-autocomplete="list"
        onClick={() => setOpen(!open)}
        onKeyDown={onKey}
      >
        <BrandLogo make={value} size={30} />
        <span className="make-value">{value || "…"}</span>
        <span className="make-caret" aria-hidden />
      </button>
      {open && (
        <div id={listId} role="listbox" aria-label={label} className="make-listbox" ref={listRef}>
          {options.map((mk, i) => (
            <div
              key={mk}
              id={`${listId}-opt-${i}`}
              role="option"
              aria-selected={mk === value}
              tabIndex={-1}
              className={`make-option${i === active ? " active" : ""}`}
              onMouseDown={(e) => e.preventDefault()}
              onMouseMove={() => setActive(i)}
              onClick={() => choose(mk)}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(mk); } }}
            >
              <BrandLogo make={mk} size={30} />
              <span className="make-option-label">{mk}</span>
            </div>
          ))}
        </div>
      )}
      <select name="make" className="sr-only" tabIndex={-1} aria-hidden="true" value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map((mk) => <option key={mk} value={mk}>{mk}</option>)}
      </select>
    </span>
  );
}