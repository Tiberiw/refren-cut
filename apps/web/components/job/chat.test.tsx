import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/api", () => ({
  API_BASE: "http://api.test",
  downloadUrl: (j: string, c: string) => `http://api.test/${j}/${c}`,
  sendChat: vi.fn(),
  restoreVersion: vi.fn(async () => ({})),
}));

import * as api from "@/lib/api";
import type { ChatResponse, ClipView, JobView } from "@/lib/api";
import { ChatPanel } from "./ChatPanel";
import { ClipCard } from "./ClipCard";

function clip(id: string, over: Partial<ClipView> = {}): ClipView {
  return {
    clip_id: id, status: "ready", video_url: `http://api.test/${id}.mp4`, part: "chorus", length: 30,
    ai_pick: false, score: null, reason: "", tiktok_caption: "", variant_of: null, ...over,
  };
}

const JOB: JobView = {
  id: "j", status: "done", error: null, steps: [], log: [], song: null, shots: [], moments: [], sorted: true,
  clips: [clip("c1", { score: 6 }), clip("c2", { score: 9 }), clip("c1-v1", { variant_of: "c1" })],
  caption_style: { font: "Poppins ExtraBold", highlight: "#FFE500", text: "#FFFFFF", outline: "#000000" },
  looks: {},
};

const REPLY: ChatResponse = {
  reply: "Done: #1 is calmer and warmer.",
  results: [{ clip_id: "c2", version: 1, previous_version: 0, applied: ["style → calm", "look → warm"],
              failed: ["swap_shot: no unused crowd shots left that fit"] }],
};

const send = vi.mocked(api.sendChat);
const restore = vi.mocked(api.restoreVersion);

function type(text: string) {
  const input = screen.getByRole("textbox", { name: "Ask for a change" });
  fireEvent.change(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: "Enter" });
}

beforeEach(() => {
  localStorage.clear();
  send.mockReset();
  restore.mockClear();
  send.mockResolvedValue(REPLY);
});

describe("ChatPanel", () => {
  it("scrolls to the end without returning the browser's scroll Promise from the effect", async () => {
    // Newer Chrome returns a Promise from scrollIntoView; an effect must return nothing or a cleanup.
    const proto = Element.prototype as unknown as { scrollIntoView?: unknown };
    const old = proto.scrollIntoView;
    proto.scrollIntoView = () => Promise.resolve();
    const err = vi.spyOn(console, "error").mockImplementation(() => {});
    try {
      render(<ChatPanel job={JOB} pausedAt={{}} />);
      await act(async () => type("make #2 calmer"));
      const bad = err.mock.calls.filter((c) => String(c[0]).includes("useEffect must not return"));
      expect(bad).toEqual([]);
    } finally {
      err.mockRestore();
      proto.scrollIntoView = old;
    }
  });

  it("keeps a separate conversation per target", async () => {
    render(<ChatPanel job={JOB} pausedAt={{}} />);
    fireEvent.click(screen.getByRole("button", { name: "#1" }));
    await act(async () => type("make it calmer"));
    expect(screen.getByText("make it calmer")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "#2" }));
    expect(screen.queryByText("make it calmer")).toBeNull();
    await act(async () => type("no flashes"));
    expect(send).toHaveBeenLastCalledWith("j", { message: "no flashes", target: "c1", history: [] });
    fireEvent.click(screen.getByRole("button", { name: "#1" }));
    expect(screen.getByText("make it calmer")).toBeTruthy();
    expect(screen.queryByText("no flashes")).toBeNull();
  });

  it("remembers the conversations after a reload", async () => {
    const { unmount } = render(<ChatPanel job={JOB} pausedAt={{}} />);
    await act(async () => type("make it calmer"));
    unmount();
    render(<ChatPanel job={JOB} pausedAt={{}} />);
    expect(screen.getByText("make it calmer")).toBeTruthy();
    expect(screen.getByText(REPLY.reply)).toBeTruthy();
  });

  it("labels targets by rank and variants after their original", () => {
    render(<ChatPanel job={JOB} pausedAt={{}} />);
    const pills = screen.getAllByRole("button", { pressed: false }).map((b) => b.textContent);
    expect(pills).toEqual(expect.arrayContaining(["#1", "#2", "#2 v1"]));
    expect(screen.getByRole("button", { name: "All clips" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("sends the message with the target and the history", async () => {
    render(<ChatPanel job={JOB} pausedAt={{}} />);
    fireEvent.click(screen.getByRole("button", { name: "#1" }));
    await act(async () => type("make it calmer"));
    expect(send).toHaveBeenCalledWith("j", { message: "make it calmer", target: "c2", history: [] });
    await act(async () => type("and shorter"));
    expect(send).toHaveBeenLastCalledWith("j", {
      message: "and shorter", target: "c2",
      history: [{ role: "user", text: "make it calmer" }, { role: "ai", text: REPLY.reply }],
    });
  });

  it("shows applied chips and failed labels", async () => {
    render(<ChatPanel job={JOB} pausedAt={{}} />);
    await act(async () => type("calmer"));
    expect(screen.getByText(REPLY.reply)).toBeTruthy();
    expect(screen.getByText("#1 · style → calm · look → warm")).toBeTruthy();
    expect(screen.getByText(/no unused crowd shots left/)).toBeTruthy();
  });

  it("undo restores the previous version once", async () => {
    const changed = vi.fn();
    render(<ChatPanel job={JOB} pausedAt={{}} onChanged={changed} />);
    await act(async () => type("calmer"));
    const undo = screen.getByRole("button", { name: "Undo #1" });
    await act(async () => fireEvent.click(undo));
    expect(restore).toHaveBeenCalledWith("j", "c2", 0);
    expect((undo as HTMLButtonElement).disabled).toBe(true);
    await act(async () => fireEvent.click(undo));
    expect(restore).toHaveBeenCalledTimes(1);
    expect(changed).toHaveBeenCalled();
  });

  it("a paused target clip adds a removable 'at' chip that is sent", async () => {
    render(<ChatPanel job={JOB} pausedAt={{ c2: 5.24 }} />);
    expect(screen.queryByText("at 0:05.2")).toBeNull(); // target is All
    fireEvent.click(screen.getByRole("button", { name: "#1" }));
    expect(screen.getByText("at 0:05.2")).toBeTruthy();
    await act(async () => type("swap this shot"));
    expect(send).toHaveBeenCalledWith("j", { message: "swap this shot", target: "c2", history: [], at: 5.24 });
    fireEvent.click(screen.getByRole("button", { name: "Remove time" }));
    await act(async () => type("again"));
    expect(send.mock.calls[1][1]).not.toHaveProperty("at");
  });

  it("disables input while waiting and shows that it is thinking", async () => {
    send.mockReturnValue(new Promise(() => {}));
    render(<ChatPanel job={JOB} pausedAt={{}} />);
    await act(async () => type("calmer"));
    expect(screen.getByText("Thinking…")).toBeTruthy();
    expect((screen.getByRole("textbox", { name: "Ask for a change" }) as HTMLTextAreaElement).disabled).toBe(true);
  });

  it("shows an API error as a reply", async () => {
    send.mockRejectedValue(new Error("Still working on the last message"));
    render(<ChatPanel job={JOB} pausedAt={{}} />);
    await act(async () => type("calmer"));
    expect(screen.getByText("Still working on the last message")).toBeTruthy();
  });
});

describe("ClipCard paused time", () => {
  it("reports where the video was paused, and null when it plays", () => {
    const paused = vi.fn();
    render(<ClipCard jobId="j" clip={clip("c2")} rank={1} onEdit={() => {}} onVariant={() => {}}
                     onPausedAt={paused} />);
    const video = document.querySelector("video")!;
    Object.defineProperty(video, "currentTime", { value: 4.5, configurable: true });
    fireEvent.pause(video);
    expect(paused).toHaveBeenLastCalledWith("c2", 4.5);
    fireEvent.play(video);
    expect(paused).toHaveBeenLastCalledWith("c2", null);
  });
});
