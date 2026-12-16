"use client";
// Soft interface sounds, made with Web Audio (no sound files): a short tick on
// clicks, a two-note blip when a switch or picker changes. A speaker button in
// the menu bar mutes them; the choice persists under "carautopsy-sound".
import { useEffect, useState } from "react";

const SOUND_KEY = "carautopsy-sound";
let ctx: AudioContext | null = null;
let muted = false;

function tone(freq: number, start: number, length: number, gain: number) {
  if (!ctx) return;
  const osc = ctx.createOscillator();
  const vol = ctx.createGain();
  osc.type = "sine";
  osc.frequency.setValueAtTime(freq, ctx.currentTime + start);
  vol.gain.setValueAtTime(0.0001, ctx.currentTime + start);
  vol.gain.exponentialRampToValueAtTime(gain, ctx.currentTime + start + 0.008);
  vol.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + start + length);
  osc.connect(vol).connect(ctx.destination);
  osc.start(ctx.currentTime + start);
  osc.stop(ctx.currentTime + start + length + 0.02);
}

export function playSound(kind: "click" | "switch") {
  if (muted || typeof window === "undefined") return;
  try {
    ctx ??= new AudioContext();
    if (ctx.state === "suspended") void ctx.resume();
    if (kind === "click") tone(880, 0, 0.06, 0.05);
    else { tone(660, 0, 0.07, 0.05); tone(990, 0.06, 0.09, 0.05); }
  } catch { /* no audio available */ }
}

export function SoundToggle() {
  const [on, setOn] = useState(true);
  useEffect(() => {
    try { if (localStorage.getItem(SOUND_KEY) === "off") setOn(false); } catch { /* private mode */ }
  }, []);
  useEffect(() => {
    muted = !on;
  }, [on]);
  useEffect(() => {
    // One listener for the whole page: switches and pickers blip, other buttons tick.
    const onClick = (e: MouseEvent) => {
      const el = (e.target as Element | null)?.closest("button, [role=button], tr[tabindex], summary, input[type=checkbox]");
      if (!el || el.closest(".sound-toggle")) return;
      playSound(el.closest(".seg, .theme-menu, .theme-picker") ? "switch" : "click");
    };
    const onChange = (e: Event) => { if ((e.target as Element).tagName === "SELECT") playSound("switch"); };
    document.addEventListener("click", onClick, true);
    document.addEventListener("change", onChange, true);
    return () => { document.removeEventListener("click", onClick, true); document.removeEventListener("change", onChange, true); };
  }, []);
  const toggle = () => {
    const next = !on;
    try { localStorage.setItem(SOUND_KEY, next ? "on" : "off"); } catch { /* not remembered */ }
    muted = !next;
    setOn(next);
    if (next) playSound("switch");
  };
  return (
    <button type="button" className="theme-toggle sound-toggle" aria-pressed={on} aria-label={on ? "Mute sounds" : "Turn sounds on"}
      title={on ? "Mute sounds" : "Turn sounds on"} data-testid="sound-toggle" onClick={toggle}>
      {on ? "🔊" : "🔇"}
    </button>
  );
}
