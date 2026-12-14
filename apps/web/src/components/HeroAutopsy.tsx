"use client";
// Decorative "The Autopsy" scene behind the page hero: an EV rolls in, a lift
// raises it, a scan sweeps, the car explodes into its cost parts and
// reassembles, then rolls off. One 20 s loop, driven by requestAnimationFrame.
import { useEffect, useRef } from "react";

const LOOP = 20; // seconds
const CAR_W = 424; // car group width in scene units
const HOME_X = 560; // resting car x so the car sits centred-right in the scene
const WHEEL_R = 30;
const LIFT_H = 66; // how far the lift raises the car
const CAR_SCALE = 1.25; // car drawn at ~44% of hero width

const clamp01 = (v: number) => Math.max(0, Math.min(v, 1));
const seg = (t: number, a: number, b: number) => clamp01((t - a) / (b - a));
const smooth = (v: number) => v * v * (3 - 2 * v);

// Scene pose for a loop time t (seconds). Shared by the animation loop and the
// static reduced-motion frame so both show the same geometry.
function pose(t: number) {
  const rollIn = smooth(seg(t, 0.4, 3.6));
  const rollOut = smooth(seg(t, 17.4, 19.8));
  const x = rollOut > 0 ? HOME_X + rollOut * (1260 + CAR_W - HOME_X) : -CAR_W - 60 + rollIn * (HOME_X + CAR_W + 60);
  const lift = smooth(seg(t, 4.2, 5.8)) * (1 - smooth(seg(t, 15.4, 16.9)));
  const scan = seg(t, 6.2, 7.8);
  const explode = smooth(seg(t, 8.2, 10.2)) * (1 - smooth(seg(t, 13, 15)));
  const rolling = rollIn > 0 && rollIn < 1 ? -(x - HOME_X) : rollOut > 0 ? rollOut * (1260 + CAR_W - HOME_X) : 0;
  return { x, lift, scan, explode, spin: (rolling / WHEEL_R) * (180 / Math.PI) };
}

export function HeroAutopsy() {
  const carRef = useRef<SVGGElement>(null);
  const liftRef = useRef<SVGGElement>(null);
  const platformRef = useRef<SVGGElement>(null);
  const wheelsRef = useRef<SVGGElement>(null);
  const batteryRef = useRef<SVGGElement>(null);
  const motorRef = useRef<SVGGElement>(null);
  const scanRef = useRef<SVGGElement>(null);
  const labelsRef = useRef<SVGGElement>(null);

  useEffect(() => {
    const apply = (t: number) => {
      const p = pose(t);
      carRef.current?.setAttribute("transform", `translate(${p.x.toFixed(1)} 196) scale(${CAR_SCALE})`);
      liftRef.current?.setAttribute("transform", `translate(0 ${(-LIFT_H * p.lift).toFixed(1)})`);
      platformRef.current?.setAttribute("transform", `translate(0 ${(-LIFT_H * p.lift).toFixed(1)})`);
      const wheels = wheelsRef.current?.querySelectorAll<SVGGElement>(".ha-wheel");
      wheels?.[0]?.setAttribute("transform", `translate(${(116 - 52 * p.explode).toFixed(1)} ${(70 + 16 * p.explode).toFixed(1)})`);
      wheels?.[1]?.setAttribute("transform", `translate(${(338 + 52 * p.explode).toFixed(1)} ${(70 + 16 * p.explode).toFixed(1)})`);
      batteryRef.current?.setAttribute("transform", `translate(0 ${(40 * p.explode).toFixed(1)})`);
      motorRef.current?.setAttribute("transform", `translate(${(-56 * p.explode).toFixed(1)} ${(8 * p.explode).toFixed(1)})`);
      const spin = p.spin.toFixed(1);
      for (const g of wheelsRef.current?.querySelectorAll<SVGGElement>(".ha-spin") ?? []) {
        g.setAttribute("transform", `rotate(${spin} 0 0)`);
      }
      const scanOn = p.scan > 0 && p.scan < 1 ? 1 : 0;
      scanRef.current?.setAttribute("opacity", String(scanOn));
      scanRef.current?.setAttribute("transform", `translate(${(352 + p.scan * 500).toFixed(1)} 0)`);
      labelsRef.current?.setAttribute("opacity", clamp01((p.explode - 0.15) / 0.4).toFixed(2));
    };

    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (mq.matches) {
      apply(11.5); // static frame: fully exploded, labels on
      return;
    }
    let raf = 0;
    let last = performance.now();
    let acc = 0; // scene clock in ms
    const frame = (now: number) => {
      raf = requestAnimationFrame(frame);
      acc += Math.min(now - last, 64); // clamped so a wake-up never jumps
      last = now;
      apply((acc % (LOOP * 1000)) / 1000);
    };
    const stop = () => {
      cancelAnimationFrame(raf);
      raf = 0;
    };
    const start = () => {
      if (raf !== 0) return;
      last = performance.now();
      raf = requestAnimationFrame(frame);
    };
    const onVisibility = () => (document.hidden ? stop() : start());
    document.addEventListener("visibilitychange", onVisibility);
    onVisibility(); // no rAF when mounted in an already-hidden tab
    return () => {
      stop();
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  // The viewBox is the scene's real bounds, not 0 0 1200 300: the resting wheels
  // reach y=321, the floor ticks y=306 and the "Battery" label y=338, so the box
  // runs from y=30 to y=350. With xMidYMax the whole scene then stays inside the
  // hero box instead of spilling under the Vehicle panel below it.
  return (
    <svg
      className="hero-autopsy"
      viewBox="0 30 1200 320"
      preserveAspectRatio="xMidYMax meet"
      aria-hidden="true"
      focusable="false"
    >
      <g fill="none" strokeLinecap="round" strokeLinejoin="round">
        {/* workshop backdrop: blueprint arcs, floor, posts, platform */}
        <g stroke="var(--accent)">
          <circle cx="600" cy="150" r="240" strokeWidth="1" strokeOpacity="0.06" strokeDasharray="4 8" />
          <circle cx="600" cy="150" r="320" strokeWidth="1" strokeOpacity="0.04" />
          <path className="ha-draw" d="M 60 300 L 1140 300" strokeWidth="1.5" strokeOpacity="0.35" />
          <path className="ha-draw" d="M 344 300 L 344 96 M 856 300 L 856 96" strokeWidth="1.5" strokeOpacity="0.3" />
          <path className="ha-draw" d="M 330 96 L 358 96 M 842 96 L 870 96 M 344 108 L 358 96 M 856 108 L 842 96" strokeWidth="1.2" strokeOpacity="0.22" />
        </g>
        <g ref={platformRef} stroke="var(--accent)">
          <path d="M 336 292 L 420 292 M 780 292 L 864 292 M 336 292 L 344 300 M 864 292 L 856 300" strokeWidth="1.8" strokeOpacity="0.38" />
        </g>
        <g stroke="var(--accent)" strokeOpacity="0.22" strokeWidth="1.2">
          <path d="M 120 300 L 120 306 M 240 300 L 240 306 M 360 300 L 360 306 M 480 300 L 480 306 M 600 300 L 600 306 M 720 300 L 720 306 M 840 300 L 840 306 M 960 300 L 960 306 M 1080 300 L 1080 306" />
        </g>

        {/* the car on the lift */}
        <g ref={liftRef}>
          <g ref={carRef} transform={`translate(${HOME_X} 196) scale(${CAR_SCALE})`}>
            {/* battery pack: drops away in the exploded view */}
            <g ref={batteryRef} stroke="var(--accent)" strokeOpacity="0.4">
              <rect x="140" y="72" width="150" height="14" rx="4" strokeWidth="1.5" />
              <path d="M 165 72 L 165 86 M 190 72 L 190 86 M 215 72 L 215 86 M 240 72 L 240 86 M 265 72 L 265 86" strokeWidth="1" strokeOpacity="0.3" />
            </g>
            {/* motor: slides out towards the rear */}
            <g ref={motorRef} stroke="var(--accent)" strokeOpacity="0.4">
              <circle cx="66" cy="62" r="15" strokeWidth="1.5" />
              <circle cx="66" cy="62" r="6" strokeWidth="1.2" strokeOpacity="0.3" />
              <path d="M 51 62 L 40 62 M 66 47 L 66 38" strokeWidth="1.2" strokeOpacity="0.3" />
            </g>
            {/* wheels: roll apart in the exploded view */}
            <g ref={wheelsRef}>
              <g className="ha-wheel" transform="translate(116 70)">
                <g className="ha-spin" stroke="var(--accent)" strokeOpacity="0.4">
                  <circle cx="0" cy="0" r="30" strokeWidth="1.8" />
                  <circle cx="0" cy="0" r="16" strokeWidth="1.2" strokeOpacity="0.3" />
                  <path d="M -16 0 L 16 0 M 0 -16 L 0 16 M -11 -11 L 11 11 M -11 11 L 11 -11" strokeWidth="1" strokeOpacity="0.3" />
                </g>
              </g>
              <g className="ha-wheel" transform="translate(338 70)">
                <g className="ha-spin" stroke="var(--accent)" strokeOpacity="0.4">
                  <circle cx="0" cy="0" r="30" strokeWidth="1.8" />
                  <circle cx="0" cy="0" r="16" strokeWidth="1.2" strokeOpacity="0.3" />
                  <path d="M -16 0 L 16 0 M 0 -16 L 0 16 M -11 -11 L 11 11 M -11 11 L 11 -11" strokeWidth="1" strokeOpacity="0.3" />
                </g>
              </g>
            </g>
            {/* EV side outline, drawn in on load */}
            <g stroke="var(--accent)">
              <path
                className="ha-draw"
                strokeWidth="2"
                strokeOpacity="0.4"
                d="M 30 70 L 24 44 C 22 18 42 4 82 -2 L 200 -8 C 252 -6 284 8 314 28 L 362 40 C 396 46 408 58 406 70 L 372 70 A 34 34 0 0 0 304 70 L 150 70 A 34 34 0 0 0 82 70 Z"
              />
              <path className="ha-draw" strokeWidth="1.5" strokeOpacity="0.3" d="M 92 6 C 120 -2 160 -4 196 -4 L 246 -2 C 250 8 248 16 244 22 L 98 24 C 90 18 88 12 92 6 Z" />
              <path strokeWidth="1.2" strokeOpacity="0.25" d="M 168 -3 L 166 23 M 396 52 L 404 52 M 20 34 L 28 34" />
              <circle cx="400" cy="46" r="3" strokeWidth="1.2" strokeOpacity="0.3" />
            </g>
          </g>
        </g>

        {/* scan line sweep */}
        <g ref={scanRef} opacity="0">
          <line x1="0" y1="60" x2="0" y2="300" stroke="var(--accent)" strokeWidth="1.8" strokeOpacity="0.4" />
          <line x1="5" y1="60" x2="5" y2="300" stroke="var(--accent)" strokeWidth="4" strokeOpacity="0.12" />
        </g>

        {/* cost labels, visible only while exploded */}
        <g ref={labelsRef} opacity="0" stroke="var(--accent)" strokeWidth="1.5" strokeOpacity="0.4">
          <g transform={`translate(${HOME_X} ${196 - LIFT_H}) scale(${CAR_SCALE})`}>
            <path d="M 215 128 L 215 160 L 240 160" fill="none" />
            <path d="M 424 86 L 452 86 L 464 72" fill="none" />
            <path d="M 200 26 L 200 -20 L 172 -34" fill="none" />
            <path d="M 10 90 L 10 120 L -22 120" fill="none" />
            <g stroke="none" fill="var(--accent)" fillOpacity="0.6" fontFamily="var(--font-mono)" fontSize="11">
              <text x="244" y="164">Battery</text>
              <text x="468" y="76">Tyres</text>
              <text x="166" y="-38" textAnchor="end">Insurance</text>
              <text x="-28" y="124" textAnchor="end">Energy EUR/km</text>
            </g>
          </g>
        </g>
      </g>
    </svg>
  );
}
