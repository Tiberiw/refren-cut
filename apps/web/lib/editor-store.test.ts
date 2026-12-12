import { setSpeed } from "@composition/edits";
import type { Project } from "@composition/types";
import { beforeEach, describe, expect, it, vi } from "vitest";
import fixture from "../../../services/api/tests/fixtures/project.json";
import { createEditorStore, type EditorApi } from "./editor-store";

const base = () => structuredClone(fixture) as unknown as Project;

function fakeApi(): EditorApi & { saved: Project[] } {
  const saved: Project[] = [];
  return {
    saved,
    getProject: vi.fn(async () => base()),
    saveProject: vi.fn(async (_j: string, _c: string, p: Project) => {
      saved.push(p);
      return { ...structuredClone(p), version: p.version + 1, meta: { ...p.meta, edited_by: "human" as const } };
    }),
    runAction: vi.fn(async (_j: string, _c: string, name: string, value: unknown) => ({
      ...base(), length: name === "set_length" ? Number(value) : base().length, style: "hype" as const,
    })),
  };
}

describe("editor store", () => {
  let api: ReturnType<typeof fakeApi>;
  let store: ReturnType<typeof createEditorStore>;

  beforeEach(async () => {
    api = fakeApi();
    store = createEditorStore(api);
    await store.getState().load("fixture", "c1");
  });

  it("load fetches the project with empty history", () => {
    const s = store.getState();
    expect(s.project?.clip_id).toBe("c1");
    expect(s.past).toEqual([]);
    expect(s.future).toEqual([]);
    expect(s.dirty).toBe(false);
  });

  it("apply pushes to past, clears future and marks dirty", () => {
    store.getState().apply((p) => setSpeed(p, "s1", 1.5));
    store.getState().undo();
    expect(store.getState().future).toHaveLength(1);
    store.getState().apply((p) => setSpeed(p, "s1", 0.5));
    const s = store.getState();
    expect(s.project?.shots[0].speed).toBe(0.5);
    expect(s.past).toHaveLength(1);
    expect(s.future).toEqual([]);
    expect(s.dirty).toBe(true);
  });

  it("an edit that returns the same project is not recorded", () => {
    store.getState().apply((p) => p);
    expect(store.getState().past).toEqual([]);
  });

  it("undo and redo restore exactly", () => {
    const original = store.getState().project;
    store.getState().apply((p) => setSpeed(p, "s1", 1.5));
    const edited = store.getState().project;
    store.getState().undo();
    expect(store.getState().project).toEqual(original);
    store.getState().redo();
    expect(store.getState().project).toEqual(edited);
    store.getState().redo(); // nothing left: no-op
    expect(store.getState().project).toEqual(edited);
  });

  it("runAction replaces the project with the server's and is undoable", async () => {
    await store.getState().runAction("set_length", 35);
    expect(api.runAction).toHaveBeenCalledWith("fixture", "c1", "set_length", 35);
    expect(store.getState().project?.length).toBe(35);
    store.getState().undo();
    expect(store.getState().project?.length).toBe(4);
  });

  it("save sends the current project and takes the server's validated version", async () => {
    store.getState().apply((p) => setSpeed(p, "s1", 1.5));
    await store.getState().save();
    expect(api.saved[0].shots[0].speed).toBe(1.5);
    const s = store.getState();
    expect(s.project?.version).toBe(1);
    expect(s.project?.meta.edited_by).toBe("human");
    expect(s.dirty).toBe(false);
  });

  it("a failed save keeps the edits and reports the error", async () => {
    vi.mocked(api.saveProject).mockImplementation(async () => {
      throw new Error("Render service is down");
    });
    store.getState().apply((p) => setSpeed(p, "s1", 1.5));
    await store.getState().save();
    expect(store.getState().error).toContain("Render service is down");
    expect(store.getState().project?.shots[0].speed).toBe(1.5);
    expect(store.getState().dirty).toBe(true);
  });

  it("select, snap, safe zone and tool are plain UI state", () => {
    store.getState().select({ kind: "shot", id: "s2" });
    store.getState().setSnap(false);
    store.getState().setSafeZone(true);
    store.getState().setTool("adjust");
    const s = store.getState();
    expect(s.selection).toEqual({ kind: "shot", id: "s2" });
    expect(s.snap).toBe(false);
    expect(s.safeZone).toBe(true);
    expect(s.tool).toBe("adjust");
  });
});
