// Draws one project.json. Used by the editor's Player and by the render service.
import React from "react";
import { AbsoluteFill, Audio, useCurrentFrame, useVideoConfig } from "remotion";
import { useAspects } from "./aspects";
import { Captions } from "./Captions";
import { GradeOverlay } from "./Grade";
import { ShotLayer, transformCss } from "./ShotLayer";
import { Visualizer, VisualizerLyrics } from "./visualizer/Visualizer";
import { audioVolume, effectTransform, gradeFilter } from "./timing";
import type { ClipProps, Visual } from "./types";

/** Which lyrics a footage reel draws: the visualizer's live lyrics on collage/overlay reels, else captions. */
export function lyricsLayer(visual: Visual | null | undefined): "captions" | "visualizer" {
  return visual && (visual.mode === "collage" || visual.mode === "overlay") ? "visualizer" : "captions";
}

export const Clip: React.FC<ClipProps> = (props) =>
  props.project.visual?.mode === "visualizer" ? <VisualizerClip {...props} /> : <FootageClip {...props} />;

/** No footage: the music visualizer plus the song. */
const VisualizerClip: React.FC<ClipProps> = ({ project, assetBase, fontBase }) => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <Visualizer project={project} fontBase={fontBase} assetBase={assetBase} />
      <Audio
        src={`${assetBase}/${project.audio.src}`}
        trimBefore={Math.round(project.song_start * fps)}
        volume={(f) => audioVolume(f / fps, project.length, project.audio.fade_in, project.audio.fade_out)}
      />
    </AbsoluteFill>
  );
};

const FootageClip: React.FC<ClipProps> = ({ project, assetBase, fontBase }) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const t = frame / fps;
  const aspects = useAspects(project.shots.map((s) => `${assetBase}/${s.footage}`));
  const fx = effectTransform(project.effects, t, project.effects_enabled, project.seed);
  const filter = gradeFilter(project.adjustment);
  return (
    <AbsoluteFill style={{ backgroundColor: "black", overflow: "hidden" }}>
      <AbsoluteFill style={{ filter: filter === "none" ? undefined : filter }}>
        <AbsoluteFill style={{ ...transformCss(fx, width), transformOrigin: "50% 50%" }}>
          <ShotLayer shots={project.shots} assetBase={assetBase} aspects={aspects} />
        </AbsoluteFill>
        {fx.flashOpacity > 0 ? <AbsoluteFill style={{ backgroundColor: "white", opacity: fx.flashOpacity }} /> : null}
      </AbsoluteFill>
      <GradeOverlay adjustment={project.adjustment} seed={project.seed} />
      {lyricsLayer(project.visual) === "visualizer"
        ? <VisualizerLyrics project={project} fontBase={fontBase} />
        : <Captions lines={project.captions} style={project.caption_style} fontBase={fontBase} />}
      <Audio
        src={`${assetBase}/${project.audio.src}`}
        trimBefore={Math.round(project.song_start * fps)}
        volume={(f) => audioVolume(f / fps, project.length, project.audio.fade_in, project.audio.fade_out)}
      />
    </AbsoluteFill>
  );
};
