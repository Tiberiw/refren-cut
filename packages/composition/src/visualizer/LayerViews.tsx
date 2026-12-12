// Reusable visual layers, drawn with SVG/CSS (no fake image assets). Any style can switch any of them on
// (styles.ts `layers`); styles are examples, so new looks combine these instead of adding code.
import React from "react";
import { AbsoluteFill, Img, useCurrentFrame, useVideoConfig } from "remotion";
import { crimsonWash, grainSeed, objectBox, reelAngle, type ObjectKind } from "./layers";
import { aspectOf } from "./styles";

/** A drawn object in its zone: a distressed sepia film reel with a torn strip, or a clear CD jewel case. */
export const ObjectLayer: React.FC<{ kind: ObjectKind; t: number; artwork: string | null }> = ({ kind, t, artwork }) => {
  const { width, height } = useVideoConfig();
  const b = objectBox(kind, aspectOf(width, height));
  const box = { left: b.x * width, top: b.y * height, width: b.w * width, height: b.h * height };
  return (
    <div style={{ position: "absolute", ...box, pointerEvents: "none" }}>
      {kind === "reel" ? <FilmReel t={t} /> : <JewelCase t={t} artwork={artwork} />}
    </div>
  );
};

const FilmReel: React.FC<{ t: number }> = ({ t }) => {
  const holes = Array.from({ length: 6 }, (_, i) => (i * 360) / 6);
  const sprockets = Array.from({ length: 14 }, (_, i) => i);
  return (
    <svg viewBox="0 0 100 100" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" style={{ opacity: 0.55 }}>
      <defs>
        <filter id="distress">
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={2} seed={3} result="n" />
          <feColorMatrix in="n" type="saturate" values="0" result="g" />
          <feComposite in="SourceGraphic" in2="g" operator="arithmetic" k1={0} k2={1} k3={-0.25} k4={0} />
        </filter>
        <linearGradient id="sepia" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#8a7458" />
          <stop offset="100%" stopColor="#3b3126" />
        </linearGradient>
      </defs>
      <g filter="url(#distress)">
        {/* torn celluloid strip, curling out of the reel */}
        <g transform="rotate(-18 50 50)">
          <rect x="44" y="40" width="58" height="16" fill="#1c1813" stroke="#6b5a45" strokeWidth="0.6" />
          {sprockets.map((i) => (
            <g key={i}>
              <rect x={46 + i * 4} y="41.5" width="2" height="2" fill="#0a0a0a" />
              <rect x={46 + i * 4} y="52.5" width="2" height="2" fill="#0a0a0a" />
            </g>
          ))}
          <rect x="47" y="45" width="12" height="6.5" fill="#4a3f33" opacity="0.7" />
          <rect x="61" y="45" width="12" height="6.5" fill="#4a3f33" opacity="0.5" />
          <path d="M100 40 L102 44 L99 47 L102 51 L100 56" fill="none" stroke="#0a0a0a" strokeWidth="2" />
        </g>
        <g transform={`rotate(${reelAngle(t)} 38 50)`}>
          <circle cx="38" cy="50" r="30" fill="url(#sepia)" stroke="#a08a6a" strokeWidth="1.2" />
          <circle cx="38" cy="50" r="27" fill="none" stroke="#2a231b" strokeWidth="0.6" />
          {holes.map((a) => (
            <circle key={a} cx={38 + 16 * Math.cos((a * Math.PI) / 180)} cy={50 + 16 * Math.sin((a * Math.PI) / 180)}
                    r="6.2" fill="#0a0a0a" />
          ))}
          <circle cx="38" cy="50" r="4" fill="#0a0a0a" stroke="#a08a6a" strokeWidth="0.8" />
        </g>
      </g>
    </svg>
  );
};

/** Clear plastic CD jewel case: edges, hinge, reflections, a disc, and the artwork (the lyric symbol, or a dark
 *  placeholder until artwork is supplied). */
const JewelCase: React.FC<{ t: number; artwork: string | null }> = ({ t, artwork }) => {
  const [broken, setBroken] = React.useState(false);
  const sweep = 20 + 60 * (0.5 + 0.5 * Math.sin((2 * Math.PI * t) / 10)); // slow light sweep, %
  return (
    <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center" }}>
      <div style={{ position: "relative", height: "100%", aspectRatio: "142 / 125", maxWidth: "100%" }}>
        {/* disc peeking out on the right */}
        <div style={{ position: "absolute", top: "6%", bottom: "6%", right: "-8%", aspectRatio: "1",
                      borderRadius: "50%", background: "conic-gradient(from 30deg, #777, #ccc, #8aa, #ddd, #777)",
                      opacity: 0.55 }} />
        {/* case body */}
        <div style={{ position: "absolute", inset: 0, borderRadius: 6, background: "rgba(255,255,255,0.04)",
                      boxShadow: "0 0 0 2px rgba(255,255,255,0.22) inset, 0 30px 60px rgba(0,0,0,0.6)" }}>
          <div style={{ position: "absolute", left: "11%", top: "4%", right: "4%", bottom: "4%", background: "#050505",
                        overflow: "hidden" }}>
            {artwork && !broken ? (
              <Img src={artwork} onError={() => setBroken(true)}
                   style={{ width: "100%", height: "100%", objectFit: "cover", filter: "saturate(0.8)" }} />
            ) : (
              <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center",
                            color: "#3a3a44", fontFamily: "sans-serif", fontSize: 18 }}>artwork pending</div>
            )}
          </div>
          {/* hinge */}
          <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: "9%", borderRight: "1px solid rgba(255,255,255,0.25)",
                        background: "linear-gradient(90deg, rgba(255,255,255,0.12), rgba(255,255,255,0.02))" }} />
          {/* plastic reflections */}
          <div style={{ position: "absolute", inset: 0, borderRadius: 6,
                        background: `linear-gradient(115deg, rgba(255,255,255,0) ${sweep - 12}%, rgba(255,255,255,0.18) ${sweep}%, rgba(255,255,255,0) ${sweep + 10}%)` }} />
          <div style={{ position: "absolute", inset: 0, borderRadius: 6,
                        background: "linear-gradient(180deg, rgba(255,255,255,0.10), rgba(255,255,255,0) 30%)" }} />
        </div>
      </div>
    </div>
  );
};

/** Full-bleed high-contrast black-and-white backdrop with a slow push-in (the lyric symbol, or footage). */
export const MonoBackdrop: React.FC<{ src: string | null; t: number }> = ({ src, t }) => {
  const [broken, setBroken] = React.useState(false);
  if (!src || broken) return null;
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Img src={src} onError={() => setBroken(true)}
           style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${1.08 + 0.004 * t})`,
                    filter: "grayscale(1) contrast(1.6) brightness(0.75)" }} />
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(0,0,0,0.25), rgba(0,0,0,0.05) 40%, rgba(0,0,0,0.55))" }} />
    </AbsoluteFill>
  );
};

/** Controlled monochrome film grain: a new pattern every frame, the same frame in preview and MP4. */
export const Grain: React.FC<{ amount: number }> = ({ amount }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const id = `grain-${frame}`;
  return (
    <AbsoluteFill style={{ pointerEvents: "none", opacity: amount, mixBlendMode: "overlay" }}>
      <svg width={width} height={height}>
        <filter id={id}>
          <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves={2} seed={grainSeed(frame)} />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="100%" height="100%" filter={`url(#${id})`} />
      </svg>
    </AbsoluteFill>
  );
};

/** Radial motion-blur streaks around the lyric band while a phrase switches (strength 0-1). */
export const Streaks: React.FC<{ strength: number; cy: number }> = ({ strength, cy }) => {
  const { width, height } = useVideoConfig();
  if (strength <= 0.01) return null;
  const lines = Array.from({ length: 28 }, (_, i) => i);
  const cx = width / 2;
  const y = cy * height;
  return (
    <AbsoluteFill style={{ pointerEvents: "none", opacity: 0.5 * strength }}>
      <svg width={width} height={height}>
        <defs>
          <filter id="streak-blur"><feGaussianBlur stdDeviation={6} /></filter>
        </defs>
        <g filter="url(#streak-blur)" stroke="#ffffff" strokeLinecap="round">
          {lines.map((i) => {
            const a = (i / lines.length) * 2 * Math.PI;
            const r0 = 0.32 * width, r1 = r0 + (0.25 + 0.2 * ((i * 37) % 5) / 5) * width;
            return (
              <line key={i} x1={cx + r0 * Math.cos(a)} y1={y + r0 * Math.sin(a) * 0.7}
                    x2={cx + r1 * Math.cos(a)} y2={y + r1 * Math.sin(a) * 0.7} strokeWidth={3 + (i % 3) * 2}
                    strokeOpacity={0.35} />
            );
          })}
        </g>
      </svg>
    </AbsoluteFill>
  );
};

/** Opening colour wash that settles into the style's own contrast. */
export const Wash: React.FC<{ color: string; t: number }> = ({ color, t }) => {
  const a = crimsonWash(t);
  if (a <= 0) return null;
  // a coloured haze over the dark frame plus a tint on the lyrics, settling into the style's own contrast
  return (
    <>
      <AbsoluteFill style={{ pointerEvents: "none", opacity: a,
                             background: `radial-gradient(ellipse at 40% 50%, ${color}, rgba(0,0,0,0) 75%)`,
                             mixBlendMode: "screen" }} />
      <AbsoluteFill style={{ pointerEvents: "none", backgroundColor: color, opacity: a, mixBlendMode: "multiply" }} />
    </>
  );
};
