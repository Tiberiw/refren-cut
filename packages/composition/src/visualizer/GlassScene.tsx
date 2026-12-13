// The generated 16:9 visualizer (docs/superpowers/specs/2026-12-13-visualizer-variants-design.md, revised by the
// "Visual Remediation" gate in tasks/visualizer.md on 13 Dec): a tree of object (colour | mono | cd) × accent
// (neon script | off-white script), over one base: a continuous charcoal gradient, the single object toned down
// and feathered with slow ambient motion and a soft downbeat glow, a faint feathered reflection (no floor line),
// faint scratches, sparse dust and soft bokeh, the slender-serif lyric column, refraction rain on rain drafts
// (tasks/rain-refraction.md), and the cinema finishing pass on top (tasks/cinema-finishing.md).
import React from "react";
import { AbsoluteFill, Img, useCurrentFrame, useVideoConfig } from "remotion";
import { useFont } from "../fonts";
import type { Project } from "../types";
import { ambientMotion, bokeh, downbeatGlow, dust, scratches } from "./glass";
import { ObjectLayer, Wash } from "./LayerViews";
import { CinemaFinishingPass } from "./effects/cinemaFinishing/CinemaFinishingPass";
import { type CinemaFinishingConfig, finishingFor, halationShadow, highlightBytes,
         vocalEnergy } from "./effects/cinemaFinishing/finishingConfig";
import { fbmBytes } from "./effects/cinemaFinishing/noise";
import { useBakedGlow, useBakedImage } from "./effects/cinemaFinishing/useBakedImage";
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

const GLOW_W = 480, GLOW_H = 270; // the object's halation is baked at quarter resolution

/** The base scene: the object (with its baked halation, breathing ±10% with the vocals) and its downbeat glow
 *  (refracted when it rains). */
const Base: React.FC<{ project: Project; t: number; src: string | null; artwork: string | null;
                       finish: CinemaFinishingConfig; onBroken: () => void }> = ({ project, t, src, artwork, finish, onBroken }) => {
  const v = project.visual!;
  const m = ambientMotion(t);
  const glow = downbeatGlow(project.markers.downbeats, t);
  const motion = `translateY(${m.dyPx}px) scale(${m.scale})`;
  const hal = finish.halation;
  const process = React.useCallback(
    (rgba: Uint8ClampedArray) => highlightBytes(rgba, GLOW_W, GLOW_H, { ...hal, coreIntensity: hal.coreIntensity * 1.1,
                                                                      wideIntensity: hal.wideIntensity * 1.1 }, GLOW_W / 1920),
    [hal]);
  const halo = useBakedGlow(hal.enabled && v.object !== "cd" ? src : null,
                            `${hal.tintHex}-${hal.coreIntensity}-${hal.wideIntensity}`, GLOW_W, GLOW_H, process);
  const breathe = (1 + hal.rmsModulation * (2 * vocalEnergy(project.captions, t) - 1)) / 1.1;
  // tasks/visual-remediation-2.md: an elliptical mask round the object (the brief's 42% -> 78% stops, sized to the
  // object zone of the full-frame image), the black point crushed, and `lighten` so any pixel darker than the
  // backdrop never shows: no box, no seam, no dark hole, whatever the image model put behind the object
  const feather = "radial-gradient(ellipse 41% 66% at 74% 48%, rgba(0,0,0,1) 42%, rgba(0,0,0,0) 78%)";
  return (
    <AbsoluteFill>
      {v.object === "cd" ? (
        <AbsoluteFill style={{ transform: motion, filter: "brightness(0.82) contrast(1.05)" }}>
          <ObjectLayer kind="case" t={t} artwork={artwork ?? src} />
        </AbsoluteFill>
      ) : src ? (
        <AbsoluteFill style={{ transform: motion, maskImage: feather, WebkitMaskImage: feather, mixBlendMode: "lighten",
                               filter: `${v.object === "mono" ? "grayscale(1) " : ""}brightness(0.92) contrast(1.12)` }}>
          <Img src={src} onError={onBroken} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          {halo ? <img src={halo} alt="" style={{ position: "absolute", inset: 0, width: "100%", height: "100%",
                                                  mixBlendMode: "plus-lighter", opacity: breathe }} /> : null}
        </AbsoluteFill>
      ) : null}
      {/* a soft glow from the object on downbeats (never a strobe) */}
      <AbsoluteFill style={{ mixBlendMode: "screen", opacity: 0.22 * glow,
                             background: `radial-gradient(circle at ${OBJECT_AT.x * 100}% ${OBJECT_AT.y * 100}%, rgba(235,240,255,0.9), rgba(0,0,0,0) 26%)` }} />
    </AbsoluteFill>
  );
};

const Lyrics: React.FC<{ project: Project; t: number; finish: CinemaFinishingConfig }> = ({ project, t, finish }) => {
  const { width, height } = useVideoConfig();
  const halo = halationShadow(finish.halation, vocalEnergy(project.captions, t), Math.min(width, height) / 1080);
  return (
    <AbsoluteFill>
      <LyricColumn project={project} style={PRESET} t={t} pulse={0} accent={accentLook(project.visual!)} tracking="0.02em"
                   sweep={finish.phraseSweep} haloShadow={halo} />
    </AbsoluteFill>
  );
};

/** Atmospheric drift: a faint, slow fBm haze (baked once per seed), masked to one zone. Two passes: the object zone
 *  (8%) and, behind the lyrics, a left-zone mist (6%) that gives the rain something to refract
 *  (tasks/visual-remediation-2.md). */
const HAZE_W = 640, HAZE_H = 270; // drawn at 3× over the frame; it travels at most ~125 px in a 50 s clip
const ZONES = [
  { mask: "radial-gradient(ellipse 22% 42% at 78% 48%, rgba(0,0,0,1), rgba(0,0,0,0) 100%)", opacity: 0.08, speed: -2.5, salt: 0 },
  { mask: "radial-gradient(ellipse 38% 55% at 30% 45%, rgba(0,0,0,1), rgba(0,0,0,0) 100%)", opacity: 0.06, speed: -1.8, salt: 41 },
];
const Haze: React.FC<{ t: number; seed: number; zone: (typeof ZONES)[number] }> = ({ t, seed, zone }) => {
  const s = (seed + zone.salt) % 97;
  const url = useBakedImage(`haze-${s}`, HAZE_W, HAZE_H, () => fbmBytes(HAZE_W, HAZE_H, s));
  if (!url) return null;
  return (
    <AbsoluteFill style={{ pointerEvents: "none", opacity: zone.opacity, mixBlendMode: "screen", maskImage: zone.mask,
                           WebkitMaskImage: zone.mask, overflow: "hidden" }}>
      <img src={url} alt="" style={{ position: "absolute", left: 0, top: 0, width: HAZE_W * 3, height: HAZE_H * 4,
                                      transform: `translateX(${zone.speed * t}px)`, filter: "contrast(1.6)" }} />
    </AbsoluteFill>
  );
};
const Drift: React.FC<{ t: number; seed: number }> = ({ t, seed }) => (
  <>{ZONES.map((z, i) => <Haze key={i} t={t} seed={seed} zone={z} />)}</>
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
  const finish = finishingFor(v);
  const base = <Base project={project} t={t} src={src} artwork={artwork} finish={finish} onBroken={() => setBroken(true)} />;
  const lyrics = <Lyrics project={project} t={t} finish={finish} />;
  const drift = <Drift t={t} seed={project.seed} />;
  const rain = v.weather === "rain";
  // a deep, ultra-low-contrast backdrop: lighter behind the lyric zone, where the drops need tone to bend
  const bg = "radial-gradient(ellipse 75% 95% at 30% 45%, #0E1117 0%, #07080A 100%)";
  return (
    <AbsoluteFill style={{ background: bg, overflow: "hidden" }}>
     <CinemaFinishingPass config={finish}>
      {rain ? (
        // looking through wet glass: the background and the object are refracted; the lyrics stay sharp above
        <RainLens seed={project.seed} preset={RAIN.editorial}>
          <AbsoluteFill style={{ background: bg }}>{drift}{base}</AbsoluteFill>
        </RainLens>
      ) : <AbsoluteFill style={{ background: bg }}>{drift}{base}</AbsoluteFill>}
      {lyrics}
      <Reflection t={t} seed={project.seed}>{base}{lyrics}</Reflection>
      <Texture seed={project.seed} t={t} />
      {rain ? <RainSpecular seed={project.seed} preset={RAIN.editorial} /> : null}
      {v.crimson ? <Wash color="#B3121F" t={t} /> : null}
     </CinemaFinishingPass>
    </AbsoluteFill>
  );
};
