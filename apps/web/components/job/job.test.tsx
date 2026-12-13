import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ClipView, JobView } from "@/lib/api";
import { fakeJobAt } from "@/lib/fake-job";
import { ClipCard } from "./ClipCard";
import { JobScreen } from "./JobScreen";
import { ResultsGrid } from "./ResultsGrid";

// The live preview is the Remotion Player (no canvas/video decoding in jsdom): stand it in.
vi.mock("./LivePreview", () => ({
  LivePreview: ({ clipId, version }: { clipId: string; version: number }) =>
    <div data-testid="live-preview">{`${clipId} v${version}`}</div>,
}));

function clip(id: string, over: Partial<ClipView> = {}): ClipView {
  return {
    clip_id: id, status: "ready", video_url: `http://api.test/files/j/${id}/clip.mp4?v=0`, part: "chorus",
    length: 30, ai_pick: false, score: null, reason: `reason ${id}`, tiktok_caption: `caption ${id}`,
    variant_of: null, ...over,
  };
}

function job(over: Partial<JobView> = {}): JobView {
  return {
    id: "j", status: "rendering", error: null, steps: [], log: [], song: null, shots: [], moments: [],
    clips: [], sorted: false, caption_style: { font: "Poppins ExtraBold", highlight: "#FFE500", text: "#FFFFFF",
                                               outline: "#000000" },
    looks: {}, ...over,
  };
}

const noop = () => {};

function cardIds() {
  return screen.getAllByTestId("clip-card").map((el) => el.getAttribute("data-clip"));
}

describe("ResultsGrid", () => {
  it("keeps arrival order while not sorted", () => {
    const clips = [clip("c1", { score: 6 }), clip("c2", { score: 9 }), clip("c3", { status: "rendering" })];
    render(<ResultsGrid job={job({ clips })} onEdit={noop} onVariant={noop} />);
    expect(cardIds()).toEqual(["c1", "c2", "c3"]);
  });

  it("once sorted orders by score desc with ranks #1…", () => {
    const clips = [clip("c1", { score: 6.2 }), clip("c2", { score: 8.6 }), clip("c3", { score: 7.4 }),
                   clip("c4", { score: null })];
    render(<ResultsGrid job={job({ clips, sorted: true, status: "done" })} onEdit={noop} onVariant={noop} />);
    expect(cardIds()).toEqual(["c2", "c3", "c1", "c4"]);
    const first = screen.getAllByTestId("clip-card")[0];
    expect(within(first).getByText("#1 · 8.6")).toBeTruthy();
    expect(within(screen.getAllByTestId("clip-card")[3]).getByText("#4")).toBeTruthy();
  });

  it("puts a variant right after its original and labels it with the original's rank", () => {
    const clips = [clip("c1", { score: 6 }), clip("c2", { score: 9 }), clip("c1-v1", { variant_of: "c1" })];
    render(<ResultsGrid job={job({ clips, sorted: true, status: "done" })} onEdit={noop} onVariant={noop} />);
    expect(cardIds()).toEqual(["c2", "c1", "c1-v1"]);
    const variant = screen.getAllByTestId("clip-card")[2];
    expect(within(variant).getByText("variant of #2")).toBeTruthy();
    expect(within(variant).queryByText(/^#\d/)).toBeNull();
  });
});

describe("ClipCard", () => {
  it("AI's pick shows the yellow pill with its length", () => {
    render(<ClipCard jobId="j" clip={clip("c4", { ai_pick: true, length: 42.2 })} rank={1} onEdit={noop} onVariant={noop} />);
    const pill = screen.getByText("AI's pick · 42s");
    expect(pill.className).toContain("bg-yellow");
    expect(pill.className).toContain("text-void");
  });

  it("while the MP4 re-renders, plays the edit live instead of an Updating… cover", () => {
    render(<ClipCard jobId="j" clip={clip("c1", { status: "updating", edited: true, version: 4 })} rank={1}
                     onEdit={noop} onVariant={noop} />);
    expect(screen.queryByText("Updating…")).toBeNull();
    expect(screen.getByTestId("live-preview").textContent).toBe("c1 v4");
    expect(document.querySelector("video")).toBeNull();
    const dl = screen.getByText("Preparing MP4…");
    expect(dl.getAttribute("aria-disabled")).toBe("true");
    expect(screen.getByRole("button", { name: "Edit" }).hasAttribute("disabled")).toBe(false);
  });

  it("an edited clip says so; an untouched one doesn't", () => {
    const { unmount } = render(<ClipCard jobId="j" clip={clip("c1", { edited: true, version: 2 })} rank={1}
                                         onEdit={noop} onVariant={noop} />);
    expect(screen.getByText("Edited")).toBeTruthy();
    expect(screen.getByText("Download").getAttribute("aria-disabled")).toBe("false");
    unmount();
    render(<ClipCard jobId="j" clip={clip("c2")} rank={2} onEdit={noop} onVariant={noop} />);
    expect(screen.queryByText("Edited")).toBeNull();
  });

  it("shows Rendering… and no player before the clip is ready", () => {
    render(<ClipCard jobId="j" clip={clip("c1", { status: "rendering", video_url: null })} rank={null}
                     onEdit={noop} onVariant={noop} />);
    expect(screen.getByText("Rendering…")).toBeTruthy();
    expect(document.querySelector("video")).toBeNull();
  });

  it("copy writes the TikTok caption to the clipboard", async () => {
    const writeText = vi.fn(async () => {});
    Object.assign(navigator, { clipboard: { writeText } });
    render(<ClipCard jobId="j" clip={clip("c1", { tiktok_caption: "„Ține-mă” #fyp" })} rank={1} onEdit={noop}
                     onVariant={noop} />);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Copy caption" })));
    expect(writeText).toHaveBeenCalledWith("„Ține-mă” #fyp");
    expect(screen.getByText("Copied")).toBeTruthy();
  });

  it("download links to the API download route; Edit and Make another version call back", () => {
    const onEdit = vi.fn();
    const onVariant = vi.fn();
    render(<ClipCard jobId="j" clip={clip("c2")} rank={1} onEdit={onEdit} onVariant={onVariant} />);
    expect(screen.getByRole("link", { name: "Download" }).getAttribute("href")).toMatch(/\/jobs\/j\/clips\/c2\/download$/);
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.click(screen.getByRole("button", { name: "Make another version" }));
    expect(onEdit).toHaveBeenCalledWith("c2");
    expect(onVariant).toHaveBeenCalledWith("c2");
  });

  it("shows the song part, length and English reason", () => {
    render(<ClipCard jobId="j" clip={clip("c1", { part: "prechorus_chorus", length: 30 })} rank={1} onEdit={noop}
                     onVariant={noop} />);
    expect(screen.getByText("Pre-chorus + chorus · 30s")).toBeTruthy();
    expect(screen.getByText("reason c1")).toBeTruthy();
  });
});

describe("JobScreen", () => {
  it("shows the chat only once the job is done", () => {
    const { unmount } = render(<JobScreen job={job({ status: "rendering", clips: [clip("c1")] })} onEdit={noop}
                                          onVariant={noop} />);
    expect(screen.queryByRole("textbox", { name: "Ask for a change" })).toBeNull();
    unmount();
    render(<JobScreen job={job({ status: "done", sorted: true, clips: [clip("c1", { score: 7 })] })} onEdit={noop}
                      onVariant={noop} />);
    expect(screen.getByRole("textbox", { name: "Ask for a change" })).toBeTruthy();
  });

  it("failed job shows its error", () => {
    render(<JobScreen job={job({ status: "failed", error: "Lyric timing failed: no words matched" })} onEdit={noop}
                      onVariant={noop} />);
    expect(screen.getByRole("alert").textContent).toContain("Lyric timing failed: no words matched");
  });

  it("while running shows steps, newest log line highlighted, and shot thumbnails", () => {
    render(<JobScreen job={job({
      status: "analysing",
      steps: [{ key: "song", label: "Analysing song", state: "done" },
              { key: "lyrics", label: "Timing lyrics", state: "active" },
              { key: "footage", label: "Watching footage", state: "pending" }],
      log: [{ t: 4, msg: "Tempo 124 BPM" }, { t: 21, msg: "Chorus found at 0:47" }],
      shots: [{ id: "concert-3", thumb_url: "http://api.test/t.jpg", score: 0.8, tags: ["crowd"], footage: "concert.mp4",
                start: 1, end: 3 }],
    })} onEdit={noop} onVariant={noop} />);
    expect(screen.getByText("Timing lyrics").getAttribute("aria-current")).toBe("step");
    expect(screen.getByText("Chorus found at 0:47").className).toContain("text-primary");
    expect(screen.getByText("Tempo 124 BPM").className).toContain("text-muted");
    expect(screen.getByText("0:21")).toBeTruthy();
    expect(screen.getByRole("img", { name: /concert-3/ })).toBeTruthy();
  });

  it("done job shows the results grid", () => {
    render(<JobScreen job={job({ status: "done", sorted: true, clips: [clip("c1", { score: 7 })] })} onEdit={noop}
                      onVariant={noop} />);
    expect(screen.getByText("#1 · 7.0")).toBeTruthy();
  });
});

describe("fake job", () => {
  it("scripts a run from analysing to a sorted done job", () => {
    expect(fakeJobAt(0).status).toBe("analysing");
    const end = fakeJobAt(60_000);
    expect(end.status).toBe("done");
    expect(end.sorted).toBe(true);
    expect(end.clips).toHaveLength(4);
    expect(end.clips.filter((c) => c.ai_pick)).toHaveLength(1);
  });
});

describe("needsPolling", () => {
  it("polls while running or while a clip is updating; stops when done or failed", async () => {
    const { needsPolling } = await import("@/lib/useJob");
    expect(needsPolling(null)).toBe(true);
    expect(needsPolling(job({ status: "rendering" }))).toBe(true);
    expect(needsPolling(job({ status: "failed" }))).toBe(false);
    expect(needsPolling(job({ status: "done", clips: [clip("c1")] }))).toBe(false);
    expect(needsPolling(job({ status: "done", clips: [clip("c1"), clip("c1-v1", { status: "rendering" })] }))).toBe(true);
    expect(needsPolling(job({ status: "done", clips: [clip("c1", { status: "updating" })] }))).toBe(true);
  });
});

describe("beatDots", () => {
  it("keeps every beat when sparse and thins dense beats to bars", async () => {
    const { beatDots } = await import("./LiveWaveform");
    const few = Array.from({ length: 50 }, (_, i) => i * 0.5);
    expect(beatDots(few)).toHaveLength(50);
    const many = Array.from({ length: 396 }, (_, i) => i * 0.48);
    const thinned = beatDots(many);
    expect(thinned.length).toBeLessThanOrEqual(120);
    expect(thinned[1]).toBeCloseTo(many[4]);
  });
});


describe("TrendsPanel", () => {
  const brief = {
    query: "#muzicaromaneasca", country: "RO", scanned_at: "2026-12-12T20:00:00+00:00", n_videos: 48, n_watched: 45,
    rules: [{ text: "Open on the chorus, hook or drop", winners: "90%", others: "40%" }],
    hashtags: ["#muzicaromaneasca", "#popromanesc"],
    top: [{ url: "https://www.tiktok.com/@a/video/1", author: "a", cover_url: "http://api.test/c.jpg", views: 2300000,
            engagement: 0.01 }],
  };

  it("shows the rules and top videos when the job has a benchmark", () => {
    render(<JobScreen job={job({ status: "done", benchmark: { id: "b", status: "done", message: "", query: "q",
                                                               country: "RO", brief } })}
                      onEdit={noop} onVariant={noop} />);
    expect(screen.getByText("What's winning on TikTok")).toBeTruthy();
    expect(screen.getByText("Open on the chorus, hook or drop")).toBeTruthy();
    expect(screen.getByText(/winners 90%/)).toBeTruthy();
    expect(screen.getByRole("link", { name: /@a/ }).getAttribute("href")).toBe("https://www.tiktok.com/@a/video/1");
  });

  it("shows nothing without a benchmark", () => {
    render(<JobScreen job={job({ status: "done" })} onEdit={noop} onVariant={noop} />);
    expect(screen.queryByText("What's winning on TikTok")).toBeNull();
  });
});


describe("ClipCard TikTok trend", () => {
  it("a trend version shows its pill and what it shares with the winners, no score change", () => {
    render(<ClipCard jobId="j" rank={1} onEdit={noop} onVariant={noop}
                     clip={clip("c4", { score: 7.9, ai_pick: true, length: 25, trend: true, trend_fit: "3/4",
                                        trend_notes: ["Cut pace: ours 0.5/s, winners 0.5/s"] })} />);
    expect(screen.getByText("TikTok trend · 25s")).toBeTruthy();
    expect(screen.getByText("matches 3/4 winning patterns").getAttribute("title")).toContain("Cut pace");
    expect(screen.queryByText(/AI's pick/)).toBeNull();
    expect(screen.getByText("#1 · 7.9")).toBeTruthy();
  });

  it("our-style clips show no trend tag", () => {
    render(<ClipCard jobId="j" clip={clip("c1")} rank={1} onEdit={noop} onVariant={noop} />);
    expect(screen.queryByText(/TikTok trend|winning patterns/)).toBeNull();
  });
});

describe("ClipCard video shape", () => {
  it("shows a 16:9 visualizer as landscape and a normal clip as 9:16", () => {
    const { container, unmount } = render(
      <ClipCard jobId="j" clip={{ ...clip("c1", { status: "ready" }), width: 1920, height: 1080 }} rank={1}
                onEdit={noop} onVariant={noop} />);
    expect((container.querySelector("[data-testid=clip-frame]") as HTMLElement).style.aspectRatio).toBe("1920 / 1080");
    unmount();
    const r = render(<ClipCard jobId="j" clip={clip("c2", { status: "ready" })} rank={2} onEdit={noop} onVariant={noop} />);
    expect((r.container.querySelector("[data-testid=clip-frame]") as HTMLElement).style.aspectRatio).toBe("1080 / 1920");
  });
});
