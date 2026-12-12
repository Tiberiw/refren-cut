// Scripted JobView sequence for building the screens without the API: open /jobs/<anything>?fake=1.
import type { ClipView, JobView, StepState } from "./api";

const DURATION = 192;
const BPM = 124;
const SECTIONS = [
  { start: 0, end: 14.5, label: "intro" },
  { start: 14.5, end: 37.7, label: "verse" },
  { start: 37.7, end: 47.4, label: "prechorus" },
  { start: 47.4, end: 70.6, label: "chorus" },
  { start: 70.6, end: 97.7, label: "verse" },
  { start: 97.7, end: 107.4, label: "prechorus" },
  { start: 107.4, end: 130.6, label: "chorus" },
  { start: 130.6, end: 145.1, label: "bridge" },
  { start: 145.1, end: 176.1, label: "chorus" },
  { start: 176.1, end: 192, label: "outro" },
];

function rng(seed: number) {
  return () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
}

const r = rng(7);
const PEAKS = Array.from({ length: 400 }, (_, i) => {
  const t = (i / 400) * DURATION;
  const chorus = SECTIONS.some((s) => s.label === "chorus" && t >= s.start && t < s.end);
  return Math.min(1, (chorus ? 0.75 : 0.4) + r() * 0.3);
});
const BEATS = Array.from({ length: Math.floor((DURATION * BPM) / 60) }, (_, i) => +(0.4 + (i * 60) / BPM).toFixed(2));

const STEP_KEYS = ["song", "lyrics", "footage", "plan", "render", "judge"] as const;
const STEP_LABELS = ["Analysing song", "Timing lyrics", "Watching footage", "Planning clips", "Rendering", "Judging"];
// When (seconds) each step finishes; steps 0–2 run in parallel.
const STEP_DONE = [6, 8, 9, 12, 26, 30];
const STEP_START = [0, 0, 0, 9, 12, 16];

const LOG: [number, string][] = [
  [0.5, "Saved song.wav, lyrics and 3 footage files"],
  [1.5, "Splitting concert.mp4 into 23 shots"],
  [3, "Lyrics: 42 lines, 211 words"],
  [5, "Tempo 124 BPM, 396 beats"],
  [6, "Chorus found at 0:47"],
  [8, "Lyrics timed: 203 of 211 words"],
  [9, "Footage scored: 41 shots, best: concert-3 (crowd, artist_face)"],
  [11, "Plan 1: normal, first chorus at 0:47"],
  [11.3, "Plan 2: hype, last chorus at 2:25"],
  [11.6, "Plan 3: calm, pre-chorus + chorus at 0:37"],
  [11.9, "Plan 4 (AI's pick): bridge into chorus, 42s"],
  [16, "Clip 1 rendered"],
  [19, "Clip 2 rendered"],
  [22, "Clip 3 rendered"],
  [26, "Clip 4 rendered"],
  [30, "Judged all 4 clips; sorted by score"],
];

const SHOTS = Array.from({ length: 18 }, (_, i) => ({
  id: `concert-${i + 1}`,
  thumb_url: `https://picsum.photos/seed/refrencut${i}/320/180`,
  score: +(0.35 + r() * 0.6).toFixed(2),
  tags: [["crowd", "stage"], ["artist_face", "closeup"], ["backstage"], ["studio", "artist_full"]][i % 4],
  footage: ["concert.mp4", "studio.mp4", "vlog.mov"][i % 3],
  start: i * 3,
  end: i * 3 + 2.5,
}));

type FakeClip = Pick<ClipView, "clip_id" | "part" | "length" | "ai_pick" | "reason" | "tiktok_caption"> & {
  readyAt: number;
  score_: number;
};

const CLIPS: (ClipView & { readyAt: number; score_: number })[] = ([
  { clip_id: "c1", part: "chorus", length: 30, ai_pick: false, score_: 7.4, readyAt: 16,
    reason: "Opens right on the first chorus line with the crowd singing along.",
    tiktok_caption: "„Ține-mă aproape” 🔥 #muzica #fyp #romania #newmusic" },
  { clip_id: "c2", part: "chorus", length: 30, ai_pick: false, score_: 8.6, readyAt: 19,
    reason: "The last chorus has the most energy; fast cuts on every half bar.",
    tiktok_caption: "Refrenul care nu-ți iese din cap #muzica #fyp #romania" },
  { clip_id: "c3", part: "prechorus_chorus", length: 30, ai_pick: false, score_: 6.9, readyAt: 22,
    reason: "Builds through the pre-chorus and lands the drop on a close-up.",
    tiktok_caption: "Așteaptă refrenul… #muzica #fyp #newmusic" },
  { clip_id: "c4", part: "bridge", length: 42, ai_pick: true, score_: 8.1, readyAt: 26,
    reason: "The bridge into the final chorus tells a small story; the length follows the section.",
    tiktok_caption: "Partea mea preferată 💜 #muzica #romania #fyp" },
] satisfies FakeClip[]).map((c) => ({ ...c, status: "planned" as const, video_url: null, score: null, variant_of: null }));

/** The fake job `ms` milliseconds after it started. */
export function fakeJobAt(ms: number): JobView {
  const t = ms / 1000;
  const steps = STEP_KEYS.map((key, i) => {
    const state: StepState = t >= STEP_DONE[i] ? "done" : t >= STEP_START[i] ? "active" : "pending";
    return { key, label: STEP_LABELS[i], state };
  });
  const done = t >= STEP_DONE[5];
  const status: JobView["status"] = done ? "done" : t >= 16 ? "judging" : t >= 12 ? "rendering"
    : t >= 9 ? "planning" : "analysing";
  const clips = t < 12 ? [] : CLIPS.map(({ readyAt, score_, ...c }) => ({
    ...c,
    status: t >= readyAt ? ("ready" as const) : ("rendering" as const),
    score: t >= readyAt + 3 ? score_ : null,
  }));
  return {
    id: "fake",
    status,
    error: null,
    steps,
    log: LOG.filter(([at]) => at <= t).map(([at, msg]) => ({ t: at, msg })),
    song: t >= 5 ? { duration: DURATION, peaks: PEAKS, beats: t >= 6 ? BEATS : [], sections: t >= 6 ? SECTIONS : [] } : null,
    shots: SHOTS.slice(0, Math.max(0, Math.min(SHOTS.length, Math.floor((t - 1.5) * 2.5)))),
    moments: [],
    clips,
    sorted: done,
    caption_style: { font: "Poppins ExtraBold", highlight: "#FFE500", text: "#FFFFFF", outline: "#000000" },
    looks: {},
  };
}
