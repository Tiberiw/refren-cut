// The generated 16:9 visualizer (docs/superpowers/specs/2026-12-13-visualizer-variants-design.md, revised by the
// "Visual Remediation" gate in tasks/visualizer.md on 13 Dec): a tree of object (colour | mono | cd) × accent
// (neon script | off-white script), over one base: a continuous charcoal gradient, the single object toned down
// and feathered with slow ambient motion and a soft downbeat glow, a faint feathered reflection (no floor line),
// grain, faint scratches, sparse dust and soft bokeh, and the slender-serif lyric column.
import React from "react";
import { AbsoluteFill, Img, useCurrentFrame, useVideoConfig } from "remotion";
import { useFont } from "../fonts";
import type { Project } from "../types";
import { ambientMotion, bokeh, downbeatGlow, dust, scratches } from "./glass";
import { Grain, ObjectLayer, Wash } from "./LayerViews";
import { type AccentLook, LyricColumn } from "./LyricColumn";
import { RainLens, RainSpecular } from "./effects/rainRefraction/RainRefractionLayer";
import { RAIN } from "./effects/rainRefraction/rainPresets";
import { STYLES, type StylePreset } from "./styles";

export const SERIF = "Cormorant Garamond Medium"; // tall, slender, high-contrast editorial serif (has ș ț)
export const SCRIPT = "Pacifico"; // the cursive accent word (has ș ț)
const OFF_WHITE = "#F2F2F2";
const REFLECT_AT = 0.8; // the faint reflection starts here (fraction of the height), feathered both ways
const OBJECT_AT = { x: 0.78, y: 0.45 };

const PRESET: StylePreset = {
  ...STYLES.B, font: SERIF, impactFont: SCRIPT, text: OFF_WHITE, sung: OFF_WHITE, impact: [OFF_WHITE],
  palettes: undefined, glow: 0, caps: false, size: 1.05,
  zone: { ...STYLES.B.zone, landscape: { x: 0.08, w: 0.5, y: 0.42 } },
};

export function accentLook(v: NonNullable<Project["visual"]>): AccentLook {
  return v.accent_style === "neon" && v.neon
    ? { font: SCRIPT, color: v.neon, glow: v.neon, scale: 1.08 }
    : { font: SCRIPT, color: OFF_WHITE, glow: null, scale: 1.08 };
}

/** The base scene: the object and its downbeat glow (refracted when it rains). */
const Base: React.FC<{ project: Project; t: number; src: string | null; artwork: string | null;
                       onBroken: () => void }> = ({ project, t, src, artwork, onBroken }) => {
  const v = project.visual!;
  const m = ambientMotion(t);
  const glow = downbeatGlow(project.markers.downbeats, t);
  const motion = `translateY(${m.dyPx}px) scale(${m.scale})`;
  // feather the image into the charcoal background, so no cut-out edge or rectangle shows
  const feather = "radial-gradient(ellipse 46% 60% at 76% 48%, rgba(0,0,0,1) 55%, rgba(0,0,0,0) 100%)";
  return (
    <AbsoluteFill>
      {v.object === "cd" ? (
        <AbsoluteFill style={{ transform: motion, filter: "brightness(0.82) contrast(1.05)" }}>
          <ObjectLayer kind="case" t={t} artwork={artwork ?? src} />
        </AbsoluteFill>
      ) : src ? (
        <AbsoluteFill style={{ transform: motion, maskImage: feather, WebkitMaskImage: feather,
                               filter: `${v.object === "mono" ? "grayscale(1) " : ""}brightness(0.82) contrast(1.05)` }}>
          <Img src={src} onError={onBroken} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </AbsoluteFill>
      ) : null}
      {/* a soft glow from the object on downbeats (never a strobe) */}
      <AbsoluteFill style={{ mixBlendMode: "screen", opacity: 0.22 * glow,
                             background: `radial-gradient(circle at ${OBJECT_AT.x * 100}% ${OBJECT_AT.y * 100}%, rgba(235,240,255,0.9), rgba(0,0,0,0) 26%)` }} />
    </AbsoluteFill>
  );
};

const Lyrics: React.FC<{ project: Project; t: number }> = ({ project, t }) => (
  <AbsoluteFill>
    <LyricColumn project={project} style={PRESET} t={t} pulse={0} accent={accentLook(project.visual!)} tracking="0.02em" />
  </AbsoluteFill>
);

/** A faint (≈15%) reflection below the composition, softly distorted and feathered into darkness: no floor line. */
const Reflection: React.FC<{ children: React.ReactNode; t: number; seed: number }> = ({ children, t, seed }) => {
  const { height } = useVideoConfig();
  const axis = REFLECT_AT * height;
  const id = `refl-${seed}`;
  const fade = `linear-gradient(to bottom, rgba(0,0,0,0) ${(REFLECT_AT - 0.04) * 100}%, rgba(0,0,0,0.18) ${(REFLECT_AT + 0.03) * 100}%, rgba(0,0,0,0) 100%)`;
  return (
    <AbsoluteFill style={{ pointerEvents: "none", maskImage: fade, WebkitMaskImage: fade, opacity: 0.85 }}>
      <svg width="0" height="0" style={{ position: "absolute" }}>
        <filter id={id}>
          <feTurbulence type="fractalNoise" baseFrequency={`0.008 ${0.035 + 0.008 * Math.sin(t * 0.9)}`} numOctaves={2}
                        seed={seed % 97} result="n" />
          <feDisplacementMap in="SourceGraphic" in2="n" scale={10} />
          <feGaussianBlur stdDeviation="2" />
        </filter>
      </svg>
      <AbsoluteFill style={{ transform: "scaleY(-1)", transformOrigin: `50% ${axis}px`, filter: `url(#${id})` }}>
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/** Organic texture instead of rain: soft bokeh, sparse falling dust, faint vertical scratches (10-20% opacity). */
const Texture: React.FC<{ seed: number; t: number }> = ({ seed, t }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {bokeh(seed, t).map((p, i) => (
        <div key={`b${i}`} style={{ position: "absolute", left: p.x * width - p.r * width, top: p.y * height - p.r * width,
                                     width: 2 * p.r * width, height: 2 * p.r * width, borderRadius: "50%", opacity: p.a,
                                     filter: `blur(${p.r * width * 0.35}px)`,
                                     background: "radial-gradient(circle, rgba(230,235,245,0.55), rgba(230,235,245,0) 70%)" }} />
      ))}
      <svg width={width} height={height} style={{ position: "absolute" }}>
        {dust(seed, t).map((p, i) => (
          <circle key={`d${i}`} cx={p.x * width} cy={p.y * height} r={Math.max(0.7, p.r * width)} fill="#ECEFF4" opacity={p.a} />
        ))}
        {scratches(seed, frame).map((s, i) => (
          <line key={`s${i}`} x1={s.x * width} y1={0} x2={s.x * width + 2} y2={height} stroke="#E8ECF2" strokeOpacity={s.a}
                strokeWidth={s.w} />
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
  useFont(SERIF, fontBase);
  useFont(SCRIPT, fontBase);
  const [broken, setBroken] = React.useState(false); // a missing image hides itself, never fails the render
  const src = v.symbol && !broken ? `${assetBase}/${v.symbol}` : null;
  const artwork = v.artwork ? `${assetBase}/${v.artwork}` : null;
  const base = <Base project={project} t={t} src={src} artwork={artwork} onBroken={() => setBroken(true)} />;
  const lyrics = <Lyrics project={project} t={t} />;
  const rain = v.weather === "rain";
  const bg = "linear-gradient(180deg, #08090B 0%, #111318 100%)";
  return (
    <AbsoluteFill style={{ background: bg, overflow: "hidden" }}>
      {rain ? (
        // looking through wet glass: the background and the object are refracted; the lyrics stay sharp above
        <RainLens seed={project.seed} preset={RAIN.editorial}>
          <AbsoluteFill style={{ background: bg }}>{base}</AbsoluteFill>
        </RainLens>
      ) : base}
      {lyrics}
      <Reflection t={t} seed={project.seed}>{base}{lyrics}</Reflection>
      <Texture seed={project.seed} t={t} />
      {rain ? <RainSpecular seed={project.seed} preset={RAIN.editorial} /> : null}
      <Grain amount={0.18} />
      {/* soft bottom vignette */}
      <AbsoluteFill style={{ background: "radial-gradient(ellipse 120% 90% at 50% 35%, rgba(0,0,0,0) 60%, rgba(0,0,0,0.55) 100%)" }} />
      {v.crimson ? <Wash color="#B3121F" t={t} /> : null}
    </AbsoluteFill>
  );
};
