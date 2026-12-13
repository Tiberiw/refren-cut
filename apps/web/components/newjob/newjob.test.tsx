import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

let clipSeconds = 60;
vi.mock("@/lib/media", () => ({ readDuration: vi.fn(async () => clipSeconds) }));

vi.mock("@/lib/api", () => ({
  API_BASE: "http://api.test",
  getFonts: vi.fn(async () => [
    { family: "Anton", file: "Anton-Regular.ttf", size: 100, moods: [] },
    { family: "Poppins ExtraBold", file: "Poppins-ExtraBold.ttf", size: 88, moods: [] },
  ]),
  createJob: vi.fn(),
  getLibrary: vi.fn(async () => ({ songs: ["si-scuze.wav"], lyrics: ["si-scuze.txt"], footage: ["a.mp4", "b.mp4"],
                                   footage_seconds: { "a.mp4": 30, "b.mp4": 30 } })),
  getLibraryLyrics: vi.fn(async () => "Și scuze că te-am sunat"),
  getDemo: vi.fn(async () => ({ job_id: null })),
  startBenchmark: vi.fn(async (query: string) => ({ id: "b1", status: "scanning", message: "Fetching the top TikToks",
                                                     query, country: "RO", brief: null })),
  getBenchmark: vi.fn(async () => ({ id: "b1", status: "watching", message: "Watching 48 TikToks", query: "q",
                                      country: "RO", brief: null })),
  ApiError: class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  },
}));

import * as api from "@/lib/api";
import { NewJobForm } from "./NewJobForm";

const song = new File(["RIFF"], "song.wav", { type: "audio/wav" });
const clip = new File(["x"], "clip.mp4", { type: "video/mp4" });

function drop(testId: string, files: File[]) {
  fireEvent.drop(screen.getByTestId(testId), { dataTransfer: { files } });
}

async function setup(onCreated = vi.fn()) {
  render(<NewJobForm onCreated={onCreated} />);
  await screen.findByRole("option", { name: "Anton" });
  return onCreated;
}

function fillAll() {
  drop("drop-song", [song]);
  fireEvent.change(screen.getByLabelText("Lyrics"), { target: { value: "Ține-mă aproape" } });
  drop("drop-footage", [clip]);
}

describe("New job", () => {
  beforeEach(() => {
    vi.mocked(api.createJob).mockReset();
  });

  it("Generate needs a song and lyrics; footage is optional (none makes a music visualizer)", async () => {
    await setup();
    const generate = screen.getByRole("button", { name: /Generate/ });
    expect(generate).toHaveProperty("disabled", true);
    drop("drop-song", [song]);
    fireEvent.change(screen.getByLabelText("Lyrics"), { target: { value: "la la" } });
    expect(generate).toHaveProperty("disabled", false);
    expect(screen.getByText(/No footage: Refrencut makes a music visualizer/)).toBeTruthy();
    drop("drop-footage", [clip]);
    expect(generate).toHaveProperty("disabled", false);
    expect(screen.queryByText(/No footage: Refrencut makes a music visualizer/)).toBeNull();
  });

  it("clip length slider is 20–40 s, default 30", async () => {
    await setup();
    const slider = screen.getByRole("slider", { name: "Clip length" });
    expect(slider.getAttribute("min")).toBe("20");
    expect(slider.getAttribute("max")).toBe("40");
    expect((slider as HTMLInputElement).value).toBe("30");
  });

  it("defaults to Poppins ExtraBold and the Classic colours", async () => {
    await setup();
    expect((screen.getByLabelText("Font") as HTMLSelectElement).value).toBe("Poppins ExtraBold");
    expect(screen.getByTestId("preview-word-0").style.color).toBe("rgb(255, 229, 0)");
  });

  it("preset Neon sets all three colours", async () => {
    await setup();
    fireEvent.click(screen.getByRole("button", { name: "Neon" }));
    expect(screen.getByTestId("preview-word-0").style.color).toBe("rgb(57, 255, 20)");
    expect(screen.getByTestId("preview-word-1").style.color).toBe("rgb(255, 255, 255)");
    expect(screen.getByRole("button", { name: "Neon" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("preview shows the Romanian sample with the first word highlighted", async () => {
    await setup();
    expect(screen.getByTestId("preview-word-0").textContent).toBe("ȚINE-MĂ");
    expect(screen.getByTestId("preview-word-1").textContent).toBe("APROAPE");
  });

  it("dropping a .txt fills the lyrics box", async () => {
    await setup();
    const txt = new File(["Ţara mea"], "lyrics.txt", { type: "text/plain" });
    await act(async () => drop("drop-lyrics", [txt]));
    await waitFor(() => expect((screen.getByLabelText("Lyrics") as HTMLTextAreaElement).value).toBe("Ţara mea"));
  });

  it("sends the form and calls onCreated with the job id", async () => {
    vi.mocked(api.createJob).mockResolvedValue({ job_id: "abc123" });
    const onCreated = await setup();
    fillAll();
    fireEvent.click(screen.getByRole("button", { name: "Neon" }));
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Generate/ })));
    const form = vi.mocked(api.createJob).mock.calls[0][0];
    expect(form.song).toBe(song);
    expect(form.footage).toEqual([clip]);
    expect(form.clipLength).toBe(30);
    expect(form.captionStyle).toEqual({ font: "Poppins ExtraBold", highlight: "#39FF14", text: "#FFFFFF",
                                        outline: "#000000" });
    expect(onCreated).toHaveBeenCalledWith("abc123");
  });

  it("shows a clear message when a job is already running", async () => {
    vi.mocked(api.createJob).mockImplementation(async () => {
      throw new api.ApiError(409, "A job is already running. Wait for it to finish.");
    });
    await setup();
    fillAll();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Generate/ })));
    expect(await screen.findByText(/A job is already running/)).toBeTruthy();
  });

  it("removes a footage file", async () => {
    await setup();
    drop("drop-footage", [clip, new File(["y"], "b.mov")]);
    fireEvent.click(screen.getByRole("button", { name: "Remove clip.mp4" }));
    expect(screen.queryByText("clip.mp4")).toBeNull();
    expect(screen.getByText("b.mov")).toBeTruthy();
  });
});

describe("Load demo", () => {
  beforeEach(() => {
    vi.mocked(api.createJob).mockReset();
  });

  it("opens the finished demo job (the AI reels) when there is one", async () => {
    vi.mocked(api.getDemo).mockResolvedValueOnce({ job_id: "demo42" });
    vi.mocked(api.getLibrary).mockClear();
    const onCreated = await setup();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Load demo" })));
    expect(onCreated).toHaveBeenCalledWith("demo42");
    expect(api.getLibrary).not.toHaveBeenCalled();
    expect(api.createJob).not.toHaveBeenCalled();
  });

  it("fills song, matching lyrics and all footage from the library and enables Generate", async () => {
    vi.mocked(api.createJob).mockResolvedValue({ job_id: "demo1" });
    const onCreated = await setup();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Load demo" })));
    expect(await screen.findByText("si-scuze.wav")).toBeTruthy();
    expect((screen.getByLabelText("Lyrics") as HTMLTextAreaElement).value).toBe("Și scuze că te-am sunat");
    expect(api.getLibraryLyrics).toHaveBeenCalledWith("si-scuze.txt");
    expect(screen.getByText("a.mp4")).toBeTruthy();
    expect(screen.getByText("b.mp4")).toBeTruthy();
    const generate = screen.getByRole("button", { name: /Generate/ });
    expect(generate).toHaveProperty("disabled", false);
    await act(async () => fireEvent.click(generate));
    const form = vi.mocked(api.createJob).mock.calls[0][0];
    expect(form.song).toBe("si-scuze.wav");
    expect(form.footage).toEqual(["a.mp4", "b.mp4"]);
    expect(onCreated).toHaveBeenCalledWith("demo1");
  });

  it("without a matching lyrics file leaves the box empty and says so", async () => {
    vi.mocked(api.getLibrary).mockResolvedValueOnce({ songs: ["x.wav"], lyrics: [], footage: ["a.mp4"] });
    await setup();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Load demo" })));
    expect(await screen.findByText(/No lyrics for x in library\/lyrics/)).toBeTruthy();
    expect(screen.getByRole("button", { name: /Generate/ })).toHaveProperty("disabled", true);
  });
});

describe("Visualizer demo", () => {
  beforeEach(() => {
    vi.mocked(api.createJob).mockReset();
    vi.mocked(api.getDemo).mockClear();
  });

  it("opens the finished visualizer demo job when there is one", async () => {
    vi.mocked(api.getDemo).mockResolvedValueOnce({ job_id: "vis7" });
    const onCreated = await setup();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Visualizer demo" })));
    expect(api.getDemo).toHaveBeenCalledWith("visualizer");
    expect(onCreated).toHaveBeenCalledWith("vis7");
    expect(api.createJob).not.toHaveBeenCalled();
  });

  it("without one, fills the song and lyrics with no footage, so Generate makes a visualizer", async () => {
    vi.mocked(api.createJob).mockResolvedValue({ job_id: "v1" });
    const onCreated = await setup();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Visualizer demo" })));
    expect(await screen.findByText("si-scuze.wav")).toBeTruthy();
    expect(screen.queryByText("a.mp4")).toBeNull();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Generate/ })));
    const form = vi.mocked(api.createJob).mock.calls[0][0];
    expect(form.song).toBe("si-scuze.wav");
    expect(form.footage).toEqual([]);
    expect(onCreated).toHaveBeenCalledWith("v1");
  });
});

describe("Footage length rules", () => {
  beforeEach(() => {
    clipSeconds = 60;
    vi.mocked(api.createJob).mockReset();
    vi.mocked(api.createJob).mockResolvedValue({ job_id: "x" });
  });

  async function withClip(seconds: number) {
    clipSeconds = seconds;
    await setup();
    drop("drop-song", [song]);
    fireEvent.change(screen.getByLabelText("Lyrics"), { target: { value: "la la" } });
    await act(async () => drop("drop-footage", [clip]));
  }

  it("under 20 s warns that Generate makes a 16:9 visualizer (the 4 drafts are spread automatically)", async () => {
    await withClip(12);
    expect(await screen.findByText(/Less than 20 s of footage/)).toBeTruthy();
    expect(screen.getByText(/16:9/)).toBeTruthy();
    expect(screen.queryByRole("group", { name: "Visualizer styles" })).toBeNull();
    expect(screen.getByRole("button", { name: /Generate/ })).toHaveProperty("disabled", false);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Generate/ })));
    expect(vi.mocked(api.createJob).mock.calls[0][0].visualStyles).toBeUndefined();
  });

  it("20-40 s says it will make a slow collage, no style picker", async () => {
    await withClip(30);
    expect(await screen.findByText(/slow collage/)).toBeTruthy();
    expect(screen.queryByText(/Less than 20 s of footage/)).toBeNull();
    expect(screen.queryByRole("group", { name: "Visualizer styles" })).toBeNull();
  });

  it("40 s or more shows neither", async () => {
    await withClip(60);
    await waitFor(() => expect(screen.queryByText(/slow collage/)).toBeNull());
    expect(screen.queryByText(/Less than 20 s of footage/)).toBeNull();
    expect(screen.queryByRole("group", { name: "Visualizer styles" })).toBeNull();
  });
});

describe("TikTok benchmark", () => {
  beforeEach(() => {
    vi.mocked(api.createJob).mockReset();
    vi.mocked(api.startBenchmark).mockClear();
  });

  it("ticking it starts a scan with the Romanian pop query and shows its status", async () => {
    await setup();
    await act(async () => fireEvent.click(screen.getByRole("switch", { name: "Benchmark against TikTok" })));
    expect(api.startBenchmark).toHaveBeenCalledWith("#muzicaromaneasca #popromanesc #muzicanoua", false);
    expect(await screen.findByText(/Fetching the top TikToks/)).toBeTruthy();
  });

  it("Generate sends no scan id when it is off", async () => {
    vi.mocked(api.createJob).mockResolvedValue({ job_id: "j1" });
    await setup();
    fillAll();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Generate/ })));
    expect(vi.mocked(api.createJob).mock.calls[0][0].benchmarkId ?? null).toBeNull();
  });

  it("Generate sends the scan id when it is on", async () => {
    vi.mocked(api.createJob).mockResolvedValue({ job_id: "j1" });
    await setup();
    fillAll();
    await act(async () => fireEvent.click(screen.getByRole("switch", { name: "Benchmark against TikTok" })));
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Generate/ })));
    expect(vi.mocked(api.createJob).mock.calls[0][0].benchmarkId).toBe("b1");
  });

  it("Scan now forces a fresh scan of the edited query", async () => {
    await setup();
    await act(async () => fireEvent.click(screen.getByRole("switch", { name: "Benchmark against TikTok" })));
    fireEvent.change(screen.getByLabelText("TikTok search"), { target: { value: "#manele @artist" } });
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Scan now" })));
    expect(api.startBenchmark).toHaveBeenLastCalledWith("#manele @artist", true);
  });
});
