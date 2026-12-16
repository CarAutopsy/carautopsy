"use client";
// Falling snow behind the windows, shown only in the Snowy Navy theme.
// Port of Kernwerk Digital's winter snowflakes: 64 flakes, every fifth one
// gold, drifting on a sine wave. Off when the user prefers reduced motion.
import { useEffect, useRef, useState } from "react";

const W = 1600, H = 900, COUNT = 64;

function useTheme() {
  const [theme, setTheme] = useState("");
  useEffect(() => {
    const el = document.documentElement;
    const read = () => setTheme(el.dataset.theme ?? "");
    read();
    const obs = new MutationObserver(read);
    obs.observe(el, { attributes: true, attributeFilter: ["data-theme"] });
    return () => obs.disconnect();
  }, []);
  return theme;
}

export function Snow() {
  const theme = useTheme();
  const svgRef = useRef<SVGSVGElement>(null);
  const on = theme === "snow";

  useEffect(() => {
    const svg = svgRef.current;
    if (!on || !svg || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const NS = "http://www.w3.org/2000/svg";
    const flakes = Array.from({ length: COUNT }, (_, i) => {
      const c = document.createElementNS(NS, "circle");
      c.setAttribute("r", (Math.random() * 2.3 + 0.9).toFixed(2));
      c.setAttribute("fill", i % 5 === 0 ? "#fef08a" : "#f8fafc");
      c.setAttribute("fill-opacity", (Math.random() * 0.55 + 0.3).toFixed(2));
      svg.appendChild(c);
      return { el: c, x: Math.random() * W, y: Math.random() * H, speedY: Math.random() * 0.55 + 0.25, drift: Math.random() * 0.7 + 0.2, phase: Math.random() * Math.PI * 2 };
    });
    let raf = 0;
    let t = 0;
    const tick = () => {
      t += 0.016;
      for (const f of flakes) {
        f.y += f.speedY;
        f.x += Math.sin(t + f.phase) * f.drift * 0.35;
        if (f.y > H + 6) { f.y = -6; f.x = Math.random() * W; }
        if (f.x > W + 6) f.x = -6; else if (f.x < -6) f.x = W + 6;
        f.el.setAttribute("cx", f.x.toFixed(1));
        f.el.setAttribute("cy", f.y.toFixed(1));
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); for (const f of flakes) f.el.remove(); };
  }, [on]);

  if (!on) return null;
  return <svg ref={svgRef} className="snow-stage" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid slice" aria-hidden="true" />;
}
