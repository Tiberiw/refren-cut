// Client for the FastAPI backend. Types mirror services/api/models.py.
import type { Adjustment, CaptionStyle, LookId, Part, Project, Section } from "@composition/types";

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export interface FontEntry {
  family: string;
  file: string;
  size: number;
  moods: string[];
}

export type StepState = "pending" | "active" | "done" | "skipped";
export type ClipStatus = "planned" | "rendering" | "ready" | "updating" | "failed";

export interface ClipView {
  clip_id: string;
  status: ClipStatus;
  video_url: string | null;
  part: Part;
  length: number;
  ai_pick: boolean;
  score: number | null;
  reason: string;
  tiktok_caption: string;
  variant_of: string | null;
  trend?: boolean; // a TikTok trend version (clips 4-5 when the job has a benchmark)
  trend_fit?: string | null; // "3/4": winning patterns it shares
  trend_notes?: string[];
  width?: number; // the video's size: 1920x1080 for the generated visualizer
  height?: number;
  edited?: boolean; // a person (editor or chat) changed it after the AI made it
  version?: number; // its project.json version; while "updating" the MP4 is still being rendered
}

export interface TrendRule {
  text: string;
  winners: string;
  others: string;
}

export interface TrendBrief {
  query: string;
  country: string;
  scanned_at: string;
  n_videos: number;
  n_watched: number;
  rules: TrendRule[];
  hashtags: string[];
  top: { url: string; author: string; cover_url: string; views: number; engagement: number }[];
}

export interface BenchmarkView {
  id: string;
  status: "scanning" | "watching" | "done" | "failed";
  message: string;
  query: string;
  country: string;
  brief: TrendBrief | null;
}

export interface JobView {
  id: string;
  status: "analysing" | "planning" | "rendering" | "judging" | "done" | "failed";
  error: string | null;
  steps: { key: "trends" | "song" | "lyrics" | "footage" | "plan" | "render" | "judge"; label: string; state: StepState }[];
  log: { t: number; msg: string }[];
  song: { duration: number; peaks: number[]; beats: number[]; sections: Section[] } | null;
  shots: { id: string; thumb_url: string; score: number; tags: string[]; footage: string; start: number; end: number }[];
  moments: { start: number; part: Part; lyric: string; energy: number }[];
  clips: ClipView[];
  sorted: boolean;
  caption_style: CaptionStyle;
  looks: Partial<Record<LookId, Adjustment>>;
  benchmark?: BenchmarkView | null;
}

export interface ChatTurn {
  role: "user" | "ai";
  text: string;
}

export interface ChatClipResult {
  clip_id: string;
  version: number | null;
  previous_version: number | null;
  applied: string[];
  failed: string[];
}

export interface ChatResponse {
  reply: string;
  results: ChatClipResult[];
}

export interface ChatBody {
  message: string;
  target: string; // "all" or a clip id
  history: ChatTurn[];
  at?: number; // the paused time of the target clip
}

export interface NewJobForm {
  song: File | string; // string = a name in library/songs
  lyrics: string;
  footage: (File | string)[]; // string = a name in library/footage
  clipLength: number;
  captionStyle: CaptionStyle;
  visualStyles?: string[]; // no footage: styles the drafts take turns through
  symbolPlacement?: "auto" | "beside" | "behind";
  benchmarkId?: string | null; // a TikTok benchmark scan (POST /benchmark)
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const body = await res.json();
      msg = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

export async function getFonts(): Promise<FontEntry[]> {
  return (await request<{ fonts: FontEntry[] }>("/fonts.json")).fonts;
}

export function fontUrl(file: string): string {
  return `${API_BASE}/fonts/${file}`;
}

export async function createJob(form: NewJobForm): Promise<{ job_id: string }> {
  const fd = new FormData();
  if (typeof form.song === "string") fd.append("library_song", form.song);
  else fd.append("song", form.song);
  fd.append("lyrics", form.lyrics);
  for (const f of form.footage) {
    if (typeof f === "string") fd.append("library_footage", f);
    else fd.append("footage", f);
  }
  fd.append("clip_length", String(form.clipLength));
  fd.append("caption_style", JSON.stringify(form.captionStyle));
  if (form.visualStyles?.length) fd.append("visual_styles", form.visualStyles.join(","));
  if (form.symbolPlacement) fd.append("symbol_placement", form.symbolPlacement);
  if (form.benchmarkId) fd.append("benchmark_id", form.benchmarkId);
  return request("/jobs", { method: "POST", body: fd });
}

/** Start (or reuse) a TikTok benchmark scan; `force` scans again even when a fresh one is cached. */
export function startBenchmark(query: string, force = false): Promise<BenchmarkView> {
  return request("/benchmark", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, country: "RO", force }),
  });
}

export function getBenchmark(id: string): Promise<BenchmarkView> {
  return request(`/benchmark/${id}`);
}

export function getJob(id: string): Promise<JobView> {
  return request(`/jobs/${id}`);
}

/** The finished demo job (scripts/demo-job.sh), or the finished visualizer demo (scripts/demo-visualizer-job.sh),
 *  or null if there is none. */
export function getDemo(kind?: "visualizer"): Promise<{ job_id: string | null }> {
  return request(kind ? `/demo?kind=${kind}` : "/demo");
}

export function getLibrary(): Promise<{ songs: string[]; lyrics: string[]; footage: string[];
                                       footage_seconds?: Record<string, number> }> {
  return request("/library");
}

export function downloadUrl(jobId: string, clipId: string): string {
  return `${API_BASE}/jobs/${jobId}/clips/${clipId}/download`;
}

export function getProject(jobId: string, clipId: string): Promise<Project> {
  return request(`/jobs/${jobId}/clips/${clipId}/project`);
}

export function makeVariant(jobId: string, clipId: string): Promise<{ clip_id: string }> {
  return request(`/jobs/${jobId}/clips/${clipId}/variant`, { method: "POST" });
}

export function saveProject(jobId: string, clipId: string, project: Project): Promise<Project> {
  return request(`/jobs/${jobId}/clips/${clipId}/project`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(project),
  });
}

export function runAction(jobId: string, clipId: string, name: string, value: unknown): Promise<Project> {
  return request(`/jobs/${jobId}/clips/${clipId}/actions/${name}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ value }),
  });
}

export function sendChat(jobId: string, body: ChatBody): Promise<ChatResponse> {
  return request(`/jobs/${jobId}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

/** Undo a chat edit: version `version` is saved again on top and re-rendered. */
export function restoreVersion(jobId: string, clipId: string, version: number): Promise<Project> {
  return runAction(jobId, clipId, "restore", version);
}

export async function getLibraryLyrics(name: string): Promise<string> {
  return (await request<{ name: string; text: string }>(`/library/lyrics/${encodeURIComponent(name)}`)).text;
}
