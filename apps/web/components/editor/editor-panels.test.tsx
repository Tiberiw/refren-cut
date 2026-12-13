import type { Project } from "@composition/types";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import fixture from "../../../../services/api/tests/fixtures/project.json";

vi.mock("@/lib/api", () => ({
  API_BASE: "http://api.test",
  getFonts: vi.fn(async () => [{ family: "Anton", file: "Anton-Regular.ttf", size: 100, moods: [] },
                               { family: "Poppins ExtraBold", file: "Poppins-ExtraBold.ttf", size: 88, moods: [] }]),
  getProject: vi.fn(),
  saveProject: vi.fn(),
  runAction: vi.fn(async () => structuredClone(fixture)),
  makeVariant: vi.fn(),
  fontUrl: (f: string) => f,
}));

import * as api from "@/lib/api";
import type { JobView } from "@/lib/api";
import { editorStore } from "@/lib/editor-store";
import { AdjustDrawer } from "./drawers/AdjustDrawer";
import { AudioDrawer } from "./drawers/AudioDrawer";
import { EffectsDrawer } from "./drawers/EffectsDrawer";
import { MediaDrawer } from "./drawers/MediaDrawer";
import { SpeedDrawer } from "./drawers/SpeedDrawer";
import { TextDrawer } from "./drawers/TextDrawer";
import { TransitionsDrawer } from "./drawers/TransitionsDrawer";
import { CaptionInspector } from "./inspector/CaptionInspector";
import { EffectInspector } from "./inspector/EffectInspector";
import { ShotInspector } from "./inspector/ShotInspector";
import { TrackText } from "./TrackText";

const base = () => structuredClone(fixture) as unknown as Project;
const project = () => editorStore.getState().project!;

const job: JobView = {
  id: "fixture", status: "done", error: null, steps: [], log: [], song: null, sorted: true, clips: [],
  caption_style: base().caption_style,
  shots: [
    { id: "clip-1", thumb_url: "t1.jpg", score: 0.5, tags: ["crowd"], footage: "clip.mp4", start: 1, end: 3 },
    { id: "clip-3", thumb_url: "t3.jpg", score: 0.7, tags: ["artist_face"], footage: "clip.mp4", start: 6, end: 8 },
    { id: "clip-5", thumb_url: "t5.jpg", score: 0.9, tags: ["crowd", "closeup"], footage: "clip.mp4", start: 4, end: 6 },
    { id: "clip-7", thumb_url: "t7.jpg", score: 0.6, tags: ["studio"], footage: "clip.mp4", start: 8, end: 9.5 },
  ],
  moments: [{ start: 47.21, part: "chorus", lyric: "Ține-mă aproape", energy: 0.8 },
            { start: 98.4, part: "chorus", lyric: "Nu-mi da drumul", energy: 0.9 }],
  looks: { warm: { exposure: 0.05, contrast: 0.1, saturation: 0.15, temperature: 0.25, vignette: 0.2, grain: 0.1 },
           cold: { exposure: 0, contrast: 0.2, saturation: -0.1, temperature: -0.25, vignette: 0.25, grain: 0.05 } },
};

beforeEach(() => {
  vi.mocked(api.runAction).mockClear();
  editorStore.setState({ jobId: "fixture", clipId: "c1", project: base(), past: [], future: [], dirty: false,
                         error: null, selection: { kind: null, id: null }, safeZone: false });
});

describe("Media drawer", () => {
  it("sorts by score and filters by tag pill", () => {
    render(<MediaDrawer job={job} />);
    const order = () => screen.getAllByTestId("media-shot").map((el) => el.getAttribute("data-shot"));
    expect(order()).toEqual(["clip-5", "clip-3", "clip-7", "clip-1"]);
    fireEvent.click(screen.getByRole("button", { name: "crowd" }));
    expect(order()).toEqual(["clip-5", "clip-1"]);
    fireEvent.click(screen.getByRole("button", { name: "All" }));
    expect(order()).toHaveLength(4);
  });

  it("clicking a shot swaps it into the selected slot", () => {
    editorStore.getState().select({ kind: "shot", id: "s1" });
    render(<MediaDrawer job={job} />);
    fireEvent.click(screen.getByRole("button", { name: /clip-5/ }));
    expect(project().shots[0]).toMatchObject({ shot_ref: "clip-5", footage: "proxies/clip.mp4", footage_start: 4,
                                               footage_duration: 10 });
  });

  it("a shot already in the clip is marked and cannot be swapped in twice", () => {
    editorStore.getState().select({ kind: "shot", id: "s1" });
    render(<MediaDrawer job={job} />);
    const used = screen.getByRole("button", { name: /clip-3/ });
    expect(within(used).getByText("in clip")).toBeTruthy();
    fireEvent.click(used);
    expect(project().shots[0].shot_ref).toBe("clip-1");
  });
});

describe("Speed drawer", () => {
  it("speed slider is 0.5–2 and shows the badge while dragging", () => {
    editorStore.getState().select({ kind: "shot", id: "s1" });
    render(<SpeedDrawer />);
    const slider = screen.getByRole("slider", { name: "Speed" });
    expect(slider.getAttribute("min")).toBe("0.5");
    expect(slider.getAttribute("max")).toBe("2");
    fireEvent.change(slider, { target: { value: "1.5" } });
    fireEvent.pointerDown(slider);
    expect(screen.getAllByText("1.5×").some((el) => el.className.includes("bg-yellow"))).toBe(true);
    expect(project().shots[0].speed).toBe(1.5);
  });

  it("asks to select a shot first", () => {
    render(<SpeedDrawer />);
    expect(screen.getByText(/Select a shot/)).toBeTruthy();
  });
});

describe("Adjust drawer", () => {
  it("sliders use the adjustment limits and a look pill applies the job's look", () => {
    render(<AdjustDrawer job={job} />);
    const vignette = screen.getByRole("slider", { name: "Vignette" });
    expect(vignette.getAttribute("min")).toBe("0");
    expect(vignette.getAttribute("max")).toBe("1");
    const exposure = screen.getByRole("slider", { name: "Exposure" });
    expect(exposure.getAttribute("min")).toBe("-1");
    fireEvent.change(exposure, { target: { value: "0.3" } });
    expect(project().adjustment.exposure).toBeCloseTo(0.3);
    fireEvent.click(screen.getByRole("button", { name: "Cold" }));
    expect(project().look).toBe("cold");
    expect(project().adjustment.temperature).toBe(-0.25);
  });
});

describe("Caption inspector", () => {
  it("editing a word updates the TEXT row", () => {
    editorStore.getState().select({ kind: "caption", id: "l1" });
    render(<><CaptionInspector /><TrackText project={project()} pxPerSec={100} /></>);
    fireEvent.change(screen.getByLabelText("Word 1 text"), { target: { value: "ȚINE-MĂ!" } });
    expect(project().captions[0].words[0].w).toBe("ȚINE-MĂ!");
  });

  it("word timing is kept inside its neighbours", () => {
    editorStore.getState().select({ kind: "caption", id: "l1" });
    render(<CaptionInspector />);
    fireEvent.change(screen.getByLabelText("Word 1 end"), { target: { value: "1.2" } });
    expect(project().captions[0].words[0].end).toBeLessThanOrEqual(0.8);
  });
});

describe("Effects drawer", () => {
  it("toggling a type flips effects_enabled", () => {
    render(<EffectsDrawer />);
    fireEvent.click(screen.getByRole("switch", { name: "Flash" }));
    expect(project().effects_enabled.flash).toBe(false);
  });

  it("style change on an AI project runs right away", async () => {
    render(<EffectsDrawer />);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Hype" })));
    expect(api.runAction).toHaveBeenCalledWith("fixture", "c1", "set_style", "hype");
  });

  it("style change with hand edits asks first", async () => {
    editorStore.getState().apply((p) => ({ ...p, audio: { ...p.audio, fade_in: 0.5 } }));
    render(<EffectsDrawer />);
    fireEvent.click(screen.getByRole("button", { name: "Hype" }));
    const dialog = screen.getByRole("dialog");
    expect(dialog.textContent).toContain("This replaces your hand edits to cuts and effects");
    expect(api.runAction).not.toHaveBeenCalled();
    await act(async () => fireEvent.click(within(dialog).getByRole("button", { name: "Change style" })));
    expect(api.runAction).toHaveBeenCalledWith("fixture", "c1", "set_style", "hype");
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("Transitions drawer", () => {
  it("sets the transition of a cut", () => {
    render(<TransitionsDrawer />);
    fireEvent.click(within(screen.getByTestId("cut-s2")).getByRole("button", { name: "Whip" }));
    expect(project().shots[1].transition_in).toBe("whip");
  });
});

describe("Audio drawer", () => {
  it("moves the moment to another candidate and toggles the fade-in", async () => {
    render(<AudioDrawer job={job} />);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Nu-mi da drumul/ })));
    expect(api.runAction).toHaveBeenCalledWith("fixture", "c1", "move_moment", 98.4);
    fireEvent.click(screen.getByRole("switch", { name: "Fade in" }));
    expect(project().audio.fade_in).toBeGreaterThan(0);
  });

  it("length is 20–40 for a user clip and applies through the server", async () => {
    render(<AudioDrawer job={job} />);
    const slider = screen.getByRole("slider", { name: "Length" });
    expect(slider.getAttribute("min")).toBe("20");
    expect(slider.getAttribute("max")).toBe("40");
    fireEvent.change(slider, { target: { value: "35" } });
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Apply length" })));
    expect(api.runAction).toHaveBeenCalledWith("fixture", "c1", "set_length", 35);
  });
});

describe("Text drawer", () => {
  it("a preset changes the caption colours and the safe zone toggles", async () => {
    render(<TextDrawer />);
    await screen.findByRole("option", { name: "Anton" });
    fireEvent.click(screen.getByRole("button", { name: /Neon/ }));
    expect(project().caption_style.highlight).toBe("#39FF14");
    fireEvent.click(screen.getByRole("switch", { name: "Safe zone" }));
    expect(editorStore.getState().safeZone).toBe(true);
  });
});

describe("Shot inspector", () => {
  it("moves the crop, sets punch within limits, and nudges the cut by a beat", () => {
    editorStore.getState().select({ kind: "shot", id: "s1" });
    render(<ShotInspector />);
    fireEvent.change(screen.getByRole("slider", { name: "Crop X" }), { target: { value: "0.2" } });
    expect(project().shots[0].crop_x).toBeCloseTo(0.2);
    expect(screen.getByRole("slider", { name: "Punch-in" }).getAttribute("max")).toBe("0.15");
    fireEvent.click(screen.getByRole("button", { name: "Cut after +1 beat" }));
    expect(project().shots[1].clip_t).toBeCloseTo(2.5);
  });
});

describe("Shot inspector on a cut with a transition", () => {
  it("disables Punch-in and says why (the transition replaces it; one hit per cut)", () => {
    const p = base();
    p.shots[1].transition_in = "whip";
    editorStore.setState({ project: p });
    editorStore.getState().select({ kind: "shot", id: p.shots[1].id });
    render(<ShotInspector />);
    expect((screen.getByRole("slider", { name: "Punch-in" }) as HTMLInputElement).disabled).toBe(true);
    expect(screen.getByText(/whip transition replaces the punch-in/i)).toBeTruthy();
  });

  it("keeps Punch-in active on a cut without a transition", () => {
    editorStore.getState().select({ kind: "shot", id: "s1" });
    render(<ShotInspector />);
    expect((screen.getByRole("slider", { name: "Punch-in" }) as HTMLInputElement).disabled).toBe(false);
  });
});

describe("Effect inspector", () => {
  it("clamps duration to the type's range and deletes", () => {
    editorStore.getState().select({ kind: "effect", id: "e2" });
    render(<EffectInspector />);
    const duration = screen.getByRole("slider", { name: "Duration" });
    expect(duration.getAttribute("min")).toBe("0.2");
    expect(duration.getAttribute("max")).toBe("0.4");
    fireEvent.click(screen.getByRole("button", { name: "Delete effect" }));
    expect(project().effects.map((e) => e.id)).toEqual(["e1"]);
    expect(editorStore.getState().selection.kind).toBe(null);
  });
});

describe("Visual drawer (music visualizer)", () => {
  const visualizer = () => {
    const p = base();
    p.shots = [];
    p.visual = { style: "A", mode: "visualizer", rain: 0.75, symbol: "symbol.png", placement: null };
    return p;
  };

  it("shows all six styles, with F disabled and marked as pending", async () => {
    const { VisualDrawer } = await import("./drawers/VisualDrawer");
    editorStore.setState({ project: visualizer() });
    render(<VisualDrawer />);
    for (const id of ["A", "B", "C", "D", "E"]) {
      expect(screen.getByRole("button", { name: new RegExp(`^${id}\\b`) })).toHaveProperty("disabled", false);
    }
    const f = screen.getByRole("button", { name: /^F\b/ });
    expect(f).toHaveProperty("disabled", true);
    expect(f.textContent).toMatch(/Reference pending/);
  });

  it("picks a style, a placement and the rain", async () => {
    const { VisualDrawer } = await import("./drawers/VisualDrawer");
    editorStore.setState({ project: visualizer() });
    render(<VisualDrawer />);
    fireEvent.click(screen.getByRole("button", { name: /^E\b/ })); // E places the symbol freely
    expect(project().visual!.style).toBe("E");
    fireEvent.click(screen.getByRole("button", { name: "Beside" }));
    expect(project().visual!.placement).toBe("beside");
    expect(editorStore.getState().dirty).toBe(true);
  });

  it("explains how a style uses the symbol instead of offering placement it ignores", async () => {
    const { VisualDrawer } = await import("./drawers/VisualDrawer");
    const p = visualizer();
    p.visual!.style = "D";
    editorStore.setState({ project: p });
    render(<VisualDrawer />);
    expect(screen.getByText(/the symbol is the CD's artwork/i)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Beside" })).toBeNull();
  });

  it("says so when the song has no symbol", async () => {
    const { VisualDrawer } = await import("./drawers/VisualDrawer");
    const p = visualizer();
    p.visual!.symbol = null;
    editorStore.setState({ project: p });
    render(<VisualDrawer />);
    expect(screen.getByText(/No symbol for this song/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Beside" })).toBeNull();
  });
});

describe("Tool rail on a visualizer reel", () => {
  it("shows Visual and hides the footage tools", async () => {
    const { ToolRail } = await import("./ToolRail");
    const p = base();
    p.shots = [];
    p.visual = { style: "A", mode: "visualizer", rain: 0.75, symbol: null, placement: null };
    editorStore.setState({ project: p });
    render(<ToolRail drawer={null} />);
    expect(screen.getByRole("button", { name: /Visual/ })).toBeTruthy();
    for (const name of [/Media/, /Trans\./, /Speed/]) expect(screen.queryByRole("button", { name })).toBeNull();
  });

  it("a footage reel keeps its tools and has no Visual item", async () => {
    const { ToolRail } = await import("./ToolRail");
    render(<ToolRail drawer={null} />);
    expect(screen.getByRole("button", { name: /Media/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Visual/ })).toBeNull();
  });
});

describe("Tool rail on a collage or overlay reel", () => {
  it("keeps the footage tools and adds Visual", async () => {
    const { ToolRail } = await import("./ToolRail");
    const p = base();
    p.visual = { style: "B", mode: "overlay", rain: 0, symbol: null, placement: null };
    editorStore.setState({ project: p });
    render(<ToolRail drawer={null} />);
    expect(screen.getByRole("button", { name: /Media/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Visual/ })).toBeTruthy();
  });
});

describe("Visual drawer on a generated 16:9 visualizer", () => {
  const gen = () => {
    const p = base();
    p.width = 1920; p.height = 1080; p.shots = [];
    p.visual = { style: "A", mode: "visualizer", rain: 0, symbol: "symbol.png", typography: "serif", object: "colour",
                 weather: "rain", crimson: false, grain: false, accent_style: "neon", neon: "#38B6FF" };
    return p;
  };
  it("offers the tree: object, accent, weather and the crimson opening", async () => {
    const { VisualDrawer } = await import("./drawers/VisualDrawer");
    editorStore.setState({ project: gen() });
    render(<VisualDrawer />);
    for (const name of ["Colour image", "Black & white", "CD case", "Neon script", "Off-white script", "Rain", "Dry"])
      expect(screen.getByRole("button", { name })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Caps" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "CD case" }));
    fireEvent.click(screen.getByRole("button", { name: "Off-white script" }));
    fireEvent.click(screen.getByRole("button", { name: "Dry" }));
    fireEvent.click(screen.getByRole("switch", { name: "Crimson opening" }));
    expect(project().visual).toMatchObject({ object: "cd", accent_style: "plain", weather: "dry", crimson: true });
  });
  it("turning the neon accent on gives it a neon colour", async () => {
    const { VisualDrawer } = await import("./drawers/VisualDrawer");
    const p = gen(); p.visual!.accent_style = "plain"; p.visual!.neon = null;
    editorStore.setState({ project: p });
    render(<VisualDrawer />);
    fireEvent.click(screen.getByRole("button", { name: "Neon script" }));
    expect(project().visual!.neon).toMatch(/^#[0-9A-F]{6}$/i);
  });
});

