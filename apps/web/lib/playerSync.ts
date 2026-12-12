/** The frame the Remotion Player must seek to so it shows the editor's playhead, or null to leave it.
 *  While playing, the Player drives time (its frames update the playhead), so only a real jump
 *  (more than half a second) is followed; while paused, any difference is. */
export function seekTarget({ playerFrame, t, fps, playing }:
  { playerFrame: number; t: number; fps: number; playing: boolean }): number | null {
  const frame = Math.round(t * fps);
  const off = Math.abs(playerFrame - frame);
  if (playing ? off > fps / 2 : off > 0) return frame;
  return null;
}
