"use client";

import type { Project } from "@composition/types";
import { createStore, useStore } from "zustand";
import { getProject, runAction as apiRunAction, saveProject } from "./api";

export type RailItem = "media" | "audio" | "text" | "transitions" | "effects" | "speed" | "adjust" | "visual";
export type Selection = { kind: "shot" | "caption" | "effect" | null; id: string | null };
export type ActionName = "move_moment" | "set_length" | "set_style" | "reset";

export interface EditorApi {
  getProject(jobId: string, clipId: string): Promise<Project>;
  saveProject(jobId: string, clipId: string, p: Project): Promise<Project>;
  runAction(jobId: string, clipId: string, name: ActionName, value: unknown): Promise<Project>;
}

export interface EditorState {
  jobId: string | null;
  clipId: string | null;
  project: Project | null;
  past: Project[];
  future: Project[];
  selection: Selection;
  snap: boolean;
  safeZone: boolean;
  tool: RailItem;
  dirty: boolean;
  busy: boolean;
  error: string | null;
  load(jobId: string, clipId: string): Promise<void>;
  apply(fn: (p: Project) => Project): void;
  undo(): void;
  redo(): void;
  select(sel: Selection): void;
  setSnap(on: boolean): void;
  setSafeZone(on: boolean): void;
  setTool(tool: RailItem): void;
  save(): Promise<Project | null>;
  runAction(name: ActionName, value: unknown): Promise<void>;
}

const HISTORY = 100;
const message = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function createEditorStore(api: EditorApi) {
  return createStore<EditorState>()((set, get) => {
    /** Record `next` as a new undoable state. */
    const commit = (next: Project) => {
      const { project, past } = get();
      if (!project || next === project) return;
      set({ project: next, past: [...past, project].slice(-HISTORY), future: [], dirty: true, error: null });
    };

    return {
      jobId: null,
      clipId: null,
      project: null,
      past: [],
      future: [],
      selection: { kind: null, id: null },
      snap: true,
      safeZone: false,
      tool: "media",
      dirty: false,
      busy: false,
      error: null,

      async load(jobId, clipId) {
        set({ jobId, clipId, busy: true, error: null });
        try {
          const project = await api.getProject(jobId, clipId);
          set({ project, past: [], future: [], dirty: false, busy: false, selection: { kind: null, id: null } });
        } catch (e) {
          set({ busy: false, error: message(e) });
        }
      },

      apply(fn) {
        const { project } = get();
        if (project) commit(fn(project));
      },

      undo() {
        const { project, past, future } = get();
        if (!project || !past.length) return;
        set({ project: past[past.length - 1], past: past.slice(0, -1), future: [project, ...future], dirty: true });
      },

      redo() {
        const { project, past, future } = get();
        if (!project || !future.length) return;
        set({ project: future[0], past: [...past, project], future: future.slice(1), dirty: true });
      },

      select: (selection) => set({ selection }),
      setSnap: (snap) => set({ snap }),
      setSafeZone: (safeZone) => set({ safeZone }),
      setTool: (tool) => set({ tool }),

      async save() {
        const { project, jobId, clipId } = get();
        if (!project || !jobId || !clipId) return null;
        set({ busy: true, error: null });
        try {
          const saved = await api.saveProject(jobId, clipId, project);
          set({ project: saved, dirty: false, busy: false });
          return saved;
        } catch (e) {
          set({ busy: false, error: `Couldn't save: ${message(e)}` });
          return null;
        }
      },

      async runAction(name, value) {
        const { jobId, clipId } = get();
        if (!jobId || !clipId) return;
        set({ busy: true, error: null });
        try {
          const next = await api.runAction(jobId, clipId, name, value);
          set({ busy: false });
          commit(next);
        } catch (e) {
          set({ busy: false, error: message(e) });
        }
      },
    };
  });
}

export const editorStore = createEditorStore({ getProject, saveProject, runAction: apiRunAction });

export function useEditor<T>(selector: (s: EditorState) => T): T {
  return useStore(editorStore, selector);
}
