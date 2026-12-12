// The generated 16:9 visualizer as a tree of choices (docs/superpowers/specs/2026-12-13-visualizer-variants-
// design.md): typography × object × weather, plus crimson and grain extras, over one base: a floating object that
// glows on downbeats, a reflective floor mirroring the object and the lyrics, a vignette, and the lyric column.
import React from "react";
import { AbsoluteFill, Img, useCurrentFrame, useVideoConfig } from "remotion";
import { useFont } from "../fonts";
import type { Project } from "../types";
import { downbeatGlow, dust, floatMotion, lensDrops, racers, splashes, type Drop } from "./glass";
import { Grain, ObjectLayer, Wash } from "./LayerViews";
import { LyricColumn } from "./LyricColumn";
import { makeRain, streakY } from "./rain";
import { STYLES, type StylePreset } from "./styles";

const FLOOR = 0.74; // the reflective floor starts here (fraction of the height)
const OBJECT_AT = { x: 0.78, y: 0.45 }; // centre of the right zone (62-95%)

function typographyPreset(typography: "serif" | "caps", accent: string): StylePreset {
  const base = typography === "serif" ? STYLES.B : STYLES.C;
  return {
    ...base, impact: [accent], palettes: undefined, glow: 14,
    sung: typography === "serif" ? "#F2F2F2" : "#FFFFFF",
    zone: { ...base.zone, landscape: { x: 0.08, w: 0.5, y: typography === "serif" ? 0.42 : 0.45 } },
  };
}

/** The object, the downbeat glow and the lyrics: drawn upright, and again mirrored in the floor. */
const SceneGroup: React.FC<{ project: Project; preset: StylePreset; t: number; src: string | null; artwork: string | null;
                             onBroken: () => void }> = ({ project, preset, t, src, artwork, onBroken }) => {
  const { width, height } = useVideoConfig();
  const v = project.visual!;
  const m = floatMotion(t);
  const glow = downbeatGlow(project.markers.downbeats, t);
  const float = `translate(${m.dx * width}px, ${m.dy * height}px) scale(${m.scale})`;
  return (
    <AbsoluteFill>
      {v.object === "cd" ? (
        <AbsoluteFill style={{ transform: float }}>
          <ObjectLayer kind="case" t={t} artwork={artwork ?? src} />
        </AbsoluteFill>
      ) : src ? (
        <AbsoluteFill style={{ transform: float, filter: v.object === "mono" ? "grayscale(1) contrast(1.35)" : undefined }}>
          <Img src={src} onError={onBroken} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </AbsoluteFill>
      ) : null}
      {/* light glowing from the object on downbeats */}
      <AbsoluteFill style={{ mixBlendMode: "screen", opacity: 0.55 * glow,
                             background: `radial-gradient(circle at ${(OBJECT_AT.x + m.dx) * 100}% ${(OBJECT_AT.y + m.dy) * 100}%, ${
                               v.object === "mono" ? "rgba(255,255,255,0.9)" : "rgba(255,214,150,0.95)"}, rgba(0,0,0,0) 28%)` }} />
      {/* soft dark backing behind the lyric column */}
      <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(0,0,0,0.7) 0%, rgba(0,0,0,0.5) 45%, rgba(0,0,0,0) 62%)" }} />
      <LyricColumn project={project} style={preset} t={t} pulse={0} />
    </AbsoluteFill>
  );
};

/** The reflective floor: the scene mirrored below FLOOR, rippled and darkened; the object stands in front of it. */
const Floor: React.FC<{ children: React.ReactNode; t: number; seed: number }> = ({ children, t, seed }) => {
  const { height } = useVideoConfig();
  const top = FLOOR * height;
  const id = `floor-${seed}`;
  const fade = "linear-gradient(to bottom, rgba(0,0,0,0.85), rgba(0,0,0,0.35) 60%, rgba(0,0,0,0.1))";
  return (
    <AbsoluteFill style={{ top, height: height - top, overflow: "hidden", maskImage: fade, WebkitMaskImage: fade }}>
      <svg width="0" height="0" style={{ position: "absolute" }}>
        <filter id={id}>
          <feTurbulence type="fractalNoise" baseFrequency={`0.006 ${0.06 + 0.012 * Math.sin(t * 1.3)}`} numOctaves={2}
                        seed={seed % 97} result="n" />
          <feDisplacementMap in="SourceGraphic" in2="n" scale={16 + 6 * Math.sin(t * 2.1)} />
        </filter>
      </svg>
      <div style={{ position: "absolute", left: 0, right: 0, top: -top, height, transform: "scaleY(-1)",
                    transformOrigin: `50% ${top}px`, filter: `url(#${id}) blur(1.2px) brightness(0.6)`, opacity: 0.7 }}>
        {children}
      </div>
      {/* the floor's own sheen */}
      <AbsoluteFill style={{ background: "linear-gradient(to bottom, rgba(120,140,160,0.10), rgba(0,0,0,0.55))" }} />
    </AbsoluteFill>
  );
};

/** One drop on the glass acting as a lens: a small, magnified, upside-down view of the scene behind it. */
const Lens: React.FC<{ d: Drop; src: string | null }> = ({ d, src }) => {
  const { width, height } = useVideoConfig();
  const r = d.r * width;
  const k = 0.35; // the scene, shrunk and turned upside down inside the drop
  const w = width * k, h = height * k;
  return (
    <div style={{ position: "absolute", left: d.x * width - r, top: d.y * height - r, width: 2 * r, height: 2 * r,
                  borderRadius: "50%", overflow: "hidden", opacity: 0.8,
                  boxShadow: `inset 0 0 ${r * 0.35}px rgba(255,255,255,0.18), 0 ${r * 0.12}px ${r * 0.3}px rgba(0,0,0,0.25)` }}>
      {src ? (
        <Img src={src} style={{ position: "absolute", width: w, height: h, maxWidth: "none",
                                left: r - (1 - d.x) * w, top: r - (1 - d.y) * h, transform: "rotate(180deg)",
                                filter: "brightness(1.6) saturate(1.1)", opacity: 0.55 }} />
      ) : <div style={{ position: "absolute", inset: 0, background: "radial-gradient(circle, #2a2f38, #0b0c10)" }} />}
      <div style={{ position: "absolute", inset: 0, borderRadius: "50%",
                    background: "radial-gradient(circle at 34% 28%, rgba(255,255,255,0.9), rgba(255,255,255,0) 16%), radial-gradient(ellipse at 52% 82%, rgba(255,255,255,0.35), rgba(255,255,255,0) 38%), radial-gradient(circle at 50% 50%, rgba(0,0,0,0) 62%, rgba(255,255,255,0.22) 92%, rgba(255,255,255,0) 100%)" }} />
    </div>
  );
};

/** Looking through wet glass: rain behind it, splashes on the floor, lens drops and the odd drop racing down. */
const Rain: React.FC<{ seed: number; t: number; src: string | null }> = ({ seed, t, src }) => {
  const { width, height } = useVideoConfig();
  const streaks = React.useMemo(() => makeRain(seed, 1).streaks, [seed]);
  const drops = React.useMemo(() => lensDrops(seed), [seed]);
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <svg width={width} height={height} style={{ position: "absolute" }}>
        {streaks.map((s, i) => {
          const y = streakY(s, t) * height;
          return <line key={i} x1={s.x * width} y1={y} x2={s.x * width - 0.003 * width} y2={y + s.len * height}
                       stroke="#d8e6f2" strokeOpacity={s.a * 0.8} strokeWidth={Math.max(1, width / 1100)} strokeLinecap="round" />;
        })}
        {splashes(seed, t).map((sp, i) => (
          <g key={`sp${i}`} opacity={(1 - sp.age) * 0.7}>
            <ellipse cx={sp.x * width} cy={sp.y * height} rx={(0.004 + sp.age * 0.03) * width} ry={(0.0015 + sp.age * 0.008) * width}
                     fill="none" stroke="#cfe0ee" strokeWidth={1.2} />
            {sp.age < 0.25 ? <circle cx={sp.x * width} cy={sp.y * height - (0.25 - sp.age) * 0.03 * height} r={1.6} fill="#e6f0f8" /> : null}
          </g>
        ))}
      </svg>
      {/* the glass: a faint mist, then the drops on it */}
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 40%, rgba(200,215,230,0.05), rgba(200,215,230,0.10))" }} />
      {drops.map((d, i) => <Lens key={`d${i}`} d={d} src={src} />)}
      {racers(seed, t).map((r, i) => (
        <React.Fragment key={`r${i}`}>
          {r.trail.map((d, j) => <Lens key={j} d={d} src={src} />)}
          <Lens d={r} src={src} />
        </React.Fragment>
      ))}
    </AbsoluteFill>
  );
};

const Dust: React.FC<{ seed: number; t: number }> = ({ seed, t }) => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <svg width={width} height={height}>
        {dust(seed, t).map((p, i) => (
          <circle key={i} cx={p.x * width} cy={p.y * height} r={Math.max(0.8, p.r * width)} fill="#f3ead8" opacity={p.a * 0.55} />
        ))}
      </svg>
    </AbsoluteFill>
  );
};

export const GlassScene: React.FC<{ project: Project; fontBase: string; assetBase: string }> = ({ project, fontBase, assetBase }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const v = project.visual!;
  const preset = typographyPreset(v.typography ?? "serif", v.accent ?? "#F2F2F2");
  useFont(preset.font, fontBase);
  const [broken, setBroken] = React.useState(false); // a missing image hides itself, never fails the render
  const src = v.symbol && !broken ? `${assetBase}/${v.symbol}` : null;
  const artwork = v.artwork ? `${assetBase}/${v.artwork}` : null;
  const group = <SceneGroup project={project} preset={preset} t={t} src={src} artwork={artwork} onBroken={() => setBroken(true)} />;
  return (
    <AbsoluteFill style={{ backgroundColor: "#050507", overflow: "hidden" }}>
      <AbsoluteFill style={{ clipPath: `inset(0 0 ${(1 - FLOOR) * 100}% 0)` }}>{group}</AbsoluteFill>
      <Floor t={t} seed={project.seed}>{group}</Floor>
      {v.weather === "rain" ? <Rain seed={project.seed} t={t} src={v.object === "cd" ? artwork ?? src : src} />
        : <Dust seed={project.seed} t={t} />}
      {/* vignette */}
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.6) 100%)" }} />
      {v.grain ? <Grain amount={0.35} /> : null}
      {v.crimson ? <Wash color="#B3121F" t={t} /> : null}
    </AbsoluteFill>
  );
};
