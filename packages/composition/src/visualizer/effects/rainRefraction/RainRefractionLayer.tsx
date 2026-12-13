// Refraction rain (tasks/rain-refraction.md, Option A): the base scene seen through wet glass. A per-frame
// displacement map (drawn on a hidden canvas from the seeded droplet engine) drives an SVG <feDisplacementMap>;
// a 1.2 px defocus makes the glass damp. A separate specular pass draws each drop's rim highlight and contact
// shadow. The lyrics go between the two (unrefracted, for sharpness). Deterministic: a pure function of frame.
import React, { useLayoutEffect, useRef, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, useCurrentFrame, useVideoConfig } from "remotion";
import { buildDisplacement } from "./displacementCanvas";
import { dropPaint, rainState, splitByDepth, type RainState, type Teardrop } from "./dropletEngine";
import type { RainPreset } from "./rainPresets";

const MAP_W = 960; // half resolution, scaled into the 1920×1080 filter region
const MAP_H = 540;

function useRain(seed: number, preset: RainPreset): RainState {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return rainState(seed, frame / fps, preset);
}

/** The base scene (background + object), refracted through the drops on the glass. */
export const RainLens: React.FC<{ seed: number; preset: RainPreset; children: React.ReactNode }> = ({ seed, preset, children }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const state = useRain(seed, preset);
  const [map, setMap] = useState<{ frame: number; url: string } | null>(null);
  const pending = useRef<number | null>(null);
  const id = `rain-lens-${seed}`;

  useLayoutEffect(() => {
    // build this frame's map and hold the frame until the image is decoded (preview == MP4)
    const handle = delayRender(`rain map ${frame}`);
    pending.current = handle;
    const canvas = document.createElement("canvas");
    canvas.width = MAP_W;
    canvas.height = MAP_H;
    canvas.getContext("2d")!.putImageData(new ImageData(buildDisplacement(MAP_W, MAP_H, state, width), MAP_W, MAP_H), 0, 0);
    const url = canvas.toDataURL("image/png");
    const img = new Image();
    let alive = true;
    img.onload = () => { if (alive) setMap({ frame, url }); };
    img.onerror = () => { if (alive) setMap({ frame, url: "" }); };
    img.src = url;
    return () => {
      alive = false;
      if (pending.current === handle) { continueRender(handle); pending.current = null; }
    };
    // `state` is a pure function of frame and seed
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [frame, seed, width]);

  useLayoutEffect(() => {
    if (map && map.frame === frame && pending.current !== null) {
      continueRender(pending.current);
      pending.current = null;
    }
  }, [map, frame]);

  const ready = map && map.frame === frame && map.url;
  return (
    <AbsoluteFill>
      <svg width="0" height="0" style={{ position: "absolute" }}>
        <filter id={id} filterUnits="userSpaceOnUse" primitiveUnits="userSpaceOnUse" x={0} y={0} width={width} height={height}
                colorInterpolationFilters="sRGB">
          {ready ? <feImage href={map.url} x={0} y={0} width={width} height={height} preserveAspectRatio="none" result="map" /> : null}
          {ready ? (
            <feDisplacementMap in="SourceGraphic" in2="map" scale={preset.scale} xChannelSelector="R" yChannelSelector="G" />
          ) : <feOffset dx={0} dy={0} />}
        </filter>
      </svg>
      <AbsoluteFill style={{ filter: `blur(${preset.defocus}px) url(#${id})` }}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

function drawSpecular(hi: CanvasRenderingContext2D, sh: CanvasRenderingContext2D, drops: Teardrop[], k: number,
                      w: number, h: number, blur: string): void {
  hi.filter = blur;
  sh.filter = blur;
  for (const d of drops) {
    const cx = d.x * w, cy = d.y * h, rx = (d.w * k) / 2, ry = (d.h * k) / 2;
    if (rx < 1.2) continue;
    const p = dropPaint(d.strength);
    // a nearly clear body
    hi.fillStyle = `rgba(255,255,255,${p.body})`;
    hi.beginPath();
    hi.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
    hi.fill();
    // light from above, flipped by the drop's lens: a soft glow filling the lower half (never a thin arc + dot,
    // which reads as a smiley face)
    hi.save();
    hi.beginPath();
    hi.ellipse(cx, cy, rx * 0.92, ry * 0.92, 0, 0, Math.PI * 2);
    hi.clip();
    const low = hi.createRadialGradient(cx, cy + ry * 0.55, 0, cx, cy + ry * 0.55, rx * 1.05);
    low.addColorStop(0, `rgba(255,255,255,${p.crescent})`);
    low.addColorStop(1, "rgba(255,255,255,0)");
    hi.fillStyle = low;
    hi.fillRect(cx - rx, cy - ry, 2 * rx, 2 * ry);
    hi.restore();
    // the catch-light: a short curved highlight along the upper-left edge
    hi.strokeStyle = `rgba(255,255,255,${p.glint})`;
    hi.lineWidth = Math.max(0.6, rx * 0.1);
    hi.lineCap = "round";
    hi.beginPath();
    hi.ellipse(cx, cy, rx * 0.72, ry * 0.74, 0, Math.PI * 1.12, Math.PI * 1.38);
    hi.stroke();
    // the dark outline, heavier at the top where the drop bends the light away
    sh.strokeStyle = `rgba(0,0,0,${p.edge})`;
    sh.lineWidth = Math.max(0.8, rx * 0.14);
    sh.beginPath();
    sh.ellipse(cx, cy, rx * 0.95, ry * 0.95, 0, 0, Math.PI * 2);
    sh.stroke();
    sh.lineWidth = Math.max(0.8, rx * 0.12);
    sh.beginPath();
    sh.ellipse(cx, cy, rx * 0.85, ry * 0.85, 0, Math.PI * 1.15, Math.PI * 1.85);
    sh.stroke();
  }
}

/** The glass on top: each drop's clear body, soft lower glow, edge highlight (screen) and dark outline (dropPaint), drawn every frame. Small drops
 *  and trail beads sit behind the glass, blurred for depth of field (tasks/visual-remediation-2.md). */
export const RainSpecular: React.FC<{ seed: number; preset: RainPreset }> = ({ seed, preset }) => {
  const { width, height } = useVideoConfig();
  const state = useRain(seed, preset);
  const hiRef = useRef<HTMLCanvasElement>(null);
  const shRef = useRef<HTMLCanvasElement>(null);
  const W = width / 2, H = height / 2;
  useLayoutEffect(() => {
    const hi = hiRef.current?.getContext("2d"), sh = shRef.current?.getContext("2d");
    if (!hi || !sh) return;
    const split = splitByDepth(state);
    hi.clearRect(0, 0, W, H);
    sh.clearRect(0, 0, W, H);
    // blur per draw (only each drop's bounds), never a full-frame CSS blur: those cost seconds per frame headless
    const k = W / width;
    drawSpecular(hi, sh, split.near, k, W, H, `blur(${1.0 * k}px)`);
    drawSpecular(hi, sh, split.far, k, W, H, `blur(${1.6 * k}px)`);
  });
  const style: React.CSSProperties = { position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" };
  return (
    <>
      <canvas ref={shRef} width={W} height={H} style={style} />
      <canvas ref={hiRef} width={W} height={H} style={{ ...style, mixBlendMode: "screen" }} />
    </>
  );
};
