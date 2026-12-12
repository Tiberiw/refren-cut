// Music visualizer (tasks/visualizer.md): live lyric phrases, impact words, one beat pop per beat, raindrops
// in front, style-specific layers. Same component in the editor Player and in the MP4 render.
import React, { useMemo } from "react";
import { AbsoluteFill, Img, useCurrentFrame, useVideoConfig } from "remotion";
import { fontEntry, useFont } from "../fonts";
import type { Project } from "../types";
import { beatPulse, impactWords, livePhrases, phraseOpacity, toPhrases, type LivePhrase } from "./lyrics";
import { makeRain, streakY } from "./rain";
import { aspectOf, STYLES, type StylePreset } from "./styles";
import { accentColor, fitSize } from "./fit";
import { defaultPlacement, lyricZoneFor, symbolBox, symbolMotion, type Placement } from "./symbol";
import { Grain, MonoBackdrop, ObjectLayer, Streaks, Wash } from "./LayerViews";
import { LyricColumn } from "./LyricColumn";
import { GlassScene } from "./GlassScene";
import { blockState, buildBlocks } from "./reveal";

const POP_S = 0.25; // an impact word pops for this long after it is sung
const LYRIC_SCALE = 1.6; // the lyrics are the centre of a visualizer: bigger than captions
export const POP = 0.08; // an impact word grows this much as it is sung…
export const WORD_GAP = 0.45; // …and words sit this far apart (× the base size), so the pop never touches a neighbour

function wordPop(t: number, start: number): number {
  const d = t - start;
  if (d < 0 || d > POP_S) return 0;
  return Math.sin((d / POP_S) * Math.PI); // up and back down
}

const Phrase: React.FC<{
  live: LivePhrase; style: StylePreset; t: number; width: number; height: number; pulse: number; beatIndex: number;
  fit: number; onDark: boolean; zoneW: number; seed: number;
}> = ({ live, style, t, width, height, pulse, fit, onDark, zoneW, seed }) => {
  const k = (Math.min(width, height) / 1080) * fit; // the shorter side: landscape type isn't 1.8× bigger
  const words = live.phrase.words;
  const impact = impactWords(words.map((w) => w.w));
  // every word fits the zone (judge/user: words ran off the screen); the popped impact word too
  const base = fitSize(fontEntry(style.font).size * k * style.size * LYRIC_SCALE, words.map((w) => w.w), zoneW);
  const impactSize = fitSize(fontEntry(style.impactFont).size * k * style.size * LYRIC_SCALE * 1.35,
                             words.filter((_, j) => impact[j]).map((w) => w.w), zoneW / 1.25);
  const accent = accentColor(style, seed, live.index);
  const { enter, exit } = live;
  const y = (1 - enter) * 0.08 * height - exit * 0.22 * height; // new phrase rises in, old one moves up and out
  const opacity = phraseOpacity(enter, exit, onDark);
  const scale = (0.92 + 0.08 * enter) * (1 - 0.12 * exit);
  return (
    <div
      style={{
        position: "absolute", left: 0, right: 0, top: 0, display: "flex", flexWrap: "wrap",
        justifyContent: "center", alignItems: "baseline", columnGap: WORD_GAP * base, rowGap: 0.05 * base,
        transform: `translateY(calc(-50% + ${y}px)) scale(${scale})`, opacity, lineHeight: 1.05,
      }}
    >
      {words.map((w, j) => {
        const sung = t >= w.start;
        const isImpact = impact[j];
        const pop = isImpact ? wordPop(t, w.start) : 0;
        const colour = isImpact ? accent : sung ? style.sung : style.text;
        const glow = isImpact && style.glow ? (style.glow * k) * (0.7 + 0.6 * pulse) : 0;
        return (
          <span
            key={j}
            style={{
              fontFamily: `"${isImpact ? style.impactFont : style.font}"`,
              fontSize: isImpact ? impactSize : base,
              color: colour,
              textTransform: style.caps && !(isImpact && style.impactFont !== style.font) ? "uppercase" : "none",
              display: "inline-block",
              whiteSpace: "nowrap", // "Lasă-mă" never breaks at its hyphen
              transform: `scale(${1 + POP * pop})`,
              textShadow: glow ? `0 0 ${glow}px ${colour}, 0 0 ${glow * 2}px ${colour}` : undefined,
              transition: "none",
            }}
          >
            {w.w}
          </span>
        );
      })}
    </div>
  );
};

const Stage: React.FC<{ project: Project; style: StylePreset; t: number; pulse: number; beatIndex: number;
                         placement: Placement | null; onDark?: boolean }> = (
  { project, style, t, pulse, beatIndex, placement, onDark = true },
) => {
  const { width, height } = useVideoConfig();
  const phrases = useMemo(() => toPhrases(project.captions), [project.captions]);
  const base = style.zone[aspectOf(width, height)];
  const zone = placement ? lyricZoneFor(placement, base) : base;
  const live = livePhrases(phrases, t);
  return (
    <div style={{ position: "absolute", left: zone.x * width, width: zone.w * width, top: zone.y * height }}>
      {live.map((l) => (
        <Phrase key={l.index} live={l} style={style} t={t} width={width} height={height} pulse={pulse}
                beatIndex={beatIndex} fit={Math.min(1, zone.w / base.w)} onDark={onDark} zoneW={zone.w * width}
                seed={project.seed} />
      ))}
    </div>
  );
};

/** Style A: rippled vertical mirror of the lyrics, shown in the lower band (70-100% of the height). */
const REFLECT_AT = 0.86; // where the mirrored lyrics sit, fraction of height
const Reflection: React.FC<{ children: React.ReactNode; t: number; seed: number; zoneY: number }> = (
  { children, t, seed, zoneY },
) => {
  const { height } = useVideoConfig();
  const id = `ripple-${seed}`;
  const band = 0.7 * height;
  const fade = "linear-gradient(to bottom, rgba(0,0,0,0.9) 0%, rgba(0,0,0,0.55) 45%, rgba(0,0,0,0) 100%)";
  return (
    <AbsoluteFill style={{ top: band, height: height - band, overflow: "hidden", maskImage: fade, WebkitMaskImage: fade }}>
      <svg width="0" height="0" style={{ position: "absolute" }}>
        <filter id={id}>
          <feTurbulence type="fractalNoise" baseFrequency={`0.004 ${0.05 + 0.01 * Math.sin(t * 1.7)}`}
                        numOctaves={2} seed={seed % 100} result="n" />
          <feDisplacementMap in="SourceGraphic" in2="n" scale={22 + 8 * Math.sin(t * 2.3)} />
        </filter>
      </svg>
      <div
        style={{
          position: "absolute", left: 0, right: 0, top: -band, height,
          transform: `translateY(${(REFLECT_AT - zoneY) * height}px) scaleY(-1)`,
          transformOrigin: `50% ${zoneY * height}px`, filter: `url(#${id}) blur(1.5px)`, opacity: 0.45,
        }}
      >
        {children}
      </div>
      <AbsoluteFill style={{ background: "linear-gradient(to bottom, rgba(56,182,255,0.08), rgba(0,0,0,0.4))" }} />
    </AbsoluteFill>
  );
};

const Rain: React.FC<{ amount: number; seed: number; t: number }> = ({ amount, seed, t }) => {
  const { width, height } = useVideoConfig();
  const rain = useMemo(() => makeRain(seed, amount), [seed, amount]);
  if (!amount) return null;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <svg width={width} height={height}>
        <defs>
          <radialGradient id="bead" cx="35%" cy="30%" r="70%">
            <stop offset="0%" stopColor="#ffffff" stopOpacity="0.9" />
            <stop offset="45%" stopColor="#9fb6c8" stopOpacity="0.25" />
            <stop offset="100%" stopColor="#000000" stopOpacity="0.35" />
          </radialGradient>
        </defs>
        {rain.beads.map((b, i) => (
          <circle key={`b${i}`} cx={b.x * width} cy={b.y * height} r={b.r * width} fill="url(#bead)" opacity={b.a} />
        ))}
        {rain.streaks.map((s, i) => {
          const y = streakY(s, t) * height;
          return (
            <line key={`s${i}`} x1={s.x * width} y1={y} x2={s.x * width - 0.004 * width} y2={y + s.len * height}
                  stroke="#cfe3f2" strokeOpacity={s.a} strokeWidth={Math.max(1, width / 900)} strokeLinecap="round" />
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};

const Specks: React.FC<{ amount: number; seed: number; t: number }> = ({ amount, seed, t }) => {
  const { width, height } = useVideoConfig();
  const pts = useMemo(() => makeRain(seed + 101, amount).beads, [seed, amount]);
  if (!amount) return null;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <svg width={width} height={height}>
        {pts.map((p, i) => (
          <circle key={i} cx={((p.x + 0.004 * Math.sin(t * 0.3 + i)) % 1) * width}
                  cy={((p.y - 0.006 * t + 1) % 1) * height} r={Math.max(1, p.r * width * 0.35)}
                  fill="#ffffff" opacity={0.08 + p.a * 0.2} />
        ))}
      </svg>
    </AbsoluteFill>
  );
};

/** The lyric-derived object: subdued, slow ambient motion, feathered edges, blended into the dark scene
 *  (the image is drawn on near-black, so no rectangle shows). A missing image just hides the layer. */
const SymbolLayer: React.FC<{ src: string; placement: Placement; t: number }> = ({ src, placement, t }) => {
  const { width, height } = useVideoConfig();
  const [broken, setBroken] = React.useState(false);
  if (broken) return null;
  const b = symbolBox(placement, aspectOf(width, height));
  const m = symbolMotion(t);
  const side = Math.min(b.w * width, b.h * height); // the object is square: fit it in its box
  const feather = "radial-gradient(ellipse at center, rgba(0,0,0,1) 55%, rgba(0,0,0,0) 74%)";
  const behind = placement === "behind";
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {/* crush the image's near-black background to true black, so the lighten blend removes it entirely */}
      <svg width="0" height="0" style={{ position: "absolute" }}>
        <filter id="symbol-crush">
          <feComponentTransfer>
            <feFuncR type="linear" slope={1.45} intercept={-0.13} />
            <feFuncG type="linear" slope={1.45} intercept={-0.13} />
            <feFuncB type="linear" slope={1.45} intercept={-0.13} />
          </feComponentTransfer>
        </filter>
      </svg>
      <div
        style={{
          position: "absolute", left: (b.x + b.w / 2) * width - side / 2,
          top: (b.y + b.h / 2 + m.dy) * height - side / 2, width: side, height: side,
          transform: `scale(${m.scale})`, mixBlendMode: "lighten",
          opacity: behind ? 0.6 : 0.95,
          filter: `url(#symbol-crush) ${behind ? "saturate(0.7)" : "saturate(0.85) brightness(1.25)"}`,
          maskImage: feather, WebkitMaskImage: feather,
        }}
      >
        <Img src={src} onError={() => setBroken(true)}
             style={{ width: "100%", height: "100%", objectFit: "contain", transform: `scale(${behind ? 1.3 : 1.8})` }} />
        <div style={{ position: "absolute", inset: 0, mixBlendMode: "soft-light", opacity: 0.35,
                      background: `radial-gradient(circle at ${30 + 40 * m.light}% 35%, rgba(255,255,255,0.5), rgba(0,0,0,0) 55%)` }} />
      </div>
    </AbsoluteFill>
  );
};

/** Style F (or any style without a spec): an explicit placeholder, never an aliased look. */
const Pending: React.FC<{ name: string }> = ({ name }) => (
  <AbsoluteFill style={{ backgroundColor: "#000", alignItems: "center", justifyContent: "center", color: "#8A8A98",
                         fontFamily: "sans-serif", fontSize: 40, textAlign: "center", padding: 80 }}>
    {name}: reference pending
  </AbsoluteFill>
);

export const Visualizer: React.FC<{ project: Project; fontBase: string; assetBase: string }> = (
  { project, fontBase, assetBase },
) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = frame / fps;
  const style = STYLES[project.visual?.style ?? "A"];
  useFont(style.font, fontBase);
  useFont(style.impactFont, fontBase);
  if (!style.ready) return <Pending name={style.name} />;
  const { beats, downbeats } = project.markers;
  const pulse = beatPulse(beats, downbeats, t);
  const beatIndex = beats.filter((b) => b <= t).length;
  const rain = project.visual?.rain ?? style.rain;
  const L = style.layers;
  if (width > height && project.visual?.object)
    return <GlassScene project={project} fontBase={fontBase} assetBase={assetBase} />;
  if (width > height) return <Scene16x9 project={project} style={style} t={t} pulse={pulse} assetBase={assetBase} />;
  const symbol = project.visual?.symbol ?? null;
  const symbolUrl = symbol ? `${assetBase}/${symbol}` : null;
  // the lyric symbol: placed freely (beside/behind), used as an object's artwork or backdrop, or hidden
  const freeSymbol = (L.symbol ?? "free") === "free" && !L.object && !L.backdrop;
  const placement: Placement | null = symbol && freeSymbol
    ? project.visual?.placement ?? defaultPlacement(aspectOf(width, height))
    : null;
  const zoneY = style.zone[aspectOf(width, height)].y;
  // motion streaks while a phrase switches (strongest as it lands, gone once it is in)
  const live = livePhrases(toPhrases(project.captions), t);
  const switching = Math.max(0, ...live.filter((l) => l.enter < 1).map((l) => 1 - l.enter));
  const stage = <Stage project={project} style={style} t={t} pulse={pulse} beatIndex={beatIndex} placement={placement} />;
  return (
    <AbsoluteFill style={{ backgroundColor: style.background, overflow: "hidden" }}>
      {L.backdrop ? <MonoBackdrop src={symbolUrl} t={t} /> : null}
      {style.specks ? <Specks amount={style.specks} seed={project.seed} t={t} /> : null}
      {L.object ? <ObjectLayer kind={L.object} t={t} artwork={L.symbol === "artwork" ? symbolUrl : null} /> : null}
      {symbolUrl && placement ? <SymbolLayer src={symbolUrl} placement={placement} t={t} /> : null}
      {L.streaks ? <Streaks strength={switching} cy={zoneY} /> : null}
      {/* one beat pop: the lyric stage breathes on the beat (no shake/flash/strobe stacked on top) */}
      <AbsoluteFill style={{ transform: `scale(${1 + 0.035 * pulse})` }}>{stage}</AbsoluteFill>
      {L.reflection ? <Reflection t={t} seed={project.seed} zoneY={zoneY}>{stage}</Reflection> : null}
      {L.grain ? <Grain amount={L.grain} /> : null}
      {L.wash ? <Wash color={L.wash} t={t} /> : null}
      <Rain amount={rain} seed={project.seed} t={t} />
    </AbsoluteFill>
  );
};

/** The visualizer's live lyrics over footage (slow collage, or the overlay on a normal edit): phrases, impact
 *  words and the beat pop in the style's typography, on a soft scrim for readability. No background, objects
 *  or rain: the footage is the picture. */
export const VisualizerLyrics: React.FC<{ project: Project; fontBase: string }> = ({ project, fontBase }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = frame / fps;
  const style = STYLES[project.visual?.style ?? "A"];
  useFont(style.font, fontBase);
  useFont(style.impactFont, fontBase);
  if (!style.ready) return null;
  const { beats, downbeats } = project.markers;
  const pulse = beatPulse(beats, downbeats, t);
  const beatIndex = beats.filter((b) => b <= t).length;
  const y = style.zone[aspectOf(width, height)].y;
  const scrim = `linear-gradient(180deg, rgba(0,0,0,0) ${Math.max(0, y - 0.22) * 100}%, rgba(0,0,0,0.45) ${y * 100}%, rgba(0,0,0,0) ${Math.min(1, y + 0.22) * 100}%)`;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <AbsoluteFill style={{ background: scrim }} />
      <AbsoluteFill style={{ transform: `scale(${1 + 0.035 * pulse})` }}>
        <Stage project={project} style={style} t={t} pulse={pulse} beatIndex={beatIndex} placement={null} onDark={false} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/** The generated 16:9 visualizer (tasks/visualizer.md): the lyric column on the left (8-58%), one object on the
 *  right (62-95%): the generated scene image (its object already sits on the right), the film reel, or the
 *  jewel case with the generated artwork. A soft dark backing keeps the column readable. */
const Scene16x9: React.FC<{ project: Project; style: StylePreset; t: number; pulse: number; assetBase: string }> = (
  { project, style, t, pulse, assetBase },
) => {
  const { width } = useVideoConfig();
  const [broken, setBroken] = React.useState(false); // a missing image hides itself, never fails the render
  const blocks = useMemo(() => buildBlocks(project.captions), [project.captions]);
  const L = style.layers;
  const v = project.visual;
  const scene = v?.symbol && !broken ? `${assetBase}/${v.symbol}` : null;
  const artwork = v?.artwork ? `${assetBase}/${v.artwork}` : scene;
  const behind = v?.placement === "behind";
  const showScene = scene && !L.object; // the reel or the case is this style's one object
  const m = symbolMotion(t);
  const column = <LyricColumn project={project} style={style} t={t} pulse={pulse} />;
  return (
    <AbsoluteFill style={{ backgroundColor: style.background, overflow: "hidden" }}>
      {showScene ? (
        <AbsoluteFill style={{ opacity: behind ? 0.4 : 1, transform: `translateX(${behind ? -0.32 * width : 0}px) scale(${m.scale})`,
                               filter: L.backdrop ? "grayscale(1) contrast(1.5) brightness(0.85)" : undefined }}>
          <Img src={scene} onError={() => setBroken(true)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </AbsoluteFill>
      ) : null}
      {style.specks ? <Specks amount={style.specks} seed={project.seed} t={t} /> : null}
      {L.object ? <ObjectLayer kind={L.object} t={t} artwork={L.symbol === "artwork" ? artwork : null} /> : null}
      {/* soft dark backing behind the column, fading out before the object */}
      <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(0,0,0,0.72) 0%, rgba(0,0,0,0.55) 45%, rgba(0,0,0,0) 62%)" }} />
      {L.streaks ? (
        <Streaks strength={Math.max(0, ...blocks.map((_, i) => blockState(blocks, i, t)).filter((b) => b.phase === "clearing")
          .map((b) => 1 - Math.abs(0.5 - b.wipe) * 2))} cy={style.zone.landscape.y} />
      ) : null}
      <AbsoluteFill>{column}</AbsoluteFill>
      {L.reflection ? <Reflection t={t} seed={project.seed} zoneY={style.zone.landscape.y}>{column}</Reflection> : null}
      {L.grain ? <Grain amount={L.grain} /> : null}
      {L.wash ? <Wash color={L.wash} t={t} /> : null}
      <Rain amount={v?.rain ?? style.rain} seed={project.seed} t={t} />
    </AbsoluteFill>
  );
};
