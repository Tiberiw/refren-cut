import React from "react";
import { Composition, type CalculateMetadataFunction } from "remotion";
import fixture from "../../../services/api/tests/fixtures/project.json";
import { Clip } from "./Clip";
import type { ClipProps, Project } from "./types";

// Remotion wants props as a record; ClipProps is an interface (shared contract), so widen it here.
type Props = ClipProps & Record<string, unknown>;

export const calculateMetadata: CalculateMetadataFunction<Props> = ({ props }) => ({
  durationInFrames: Math.max(1, Math.round(props.project.length * props.project.fps)),
  fps: props.project.fps,
  width: props.project.width,
  height: props.project.height,
});

// Defaults for Remotion Studio: the shared fixture project, served by the API on :8000.
const defaultProps: Props = {
  project: fixture as Project,
  assetBase: "http://localhost:8000/files/fixture",
  fontBase: "http://localhost:8000/fonts",
};

export const Root: React.FC = () => (
  <Composition
    id="Clip"
    component={Clip as React.FC<Props>}
    durationInFrames={120}
    fps={30}
    width={1080}
    height={1920}
    defaultProps={defaultProps}
    calculateMetadata={calculateMetadata}
  />
);
