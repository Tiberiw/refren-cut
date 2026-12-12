"use client";

import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { EditorHeader } from "@/components/editor/EditorHeader";
import { Inspector } from "@/components/editor/Inspector";
import { PlayerPreview } from "@/components/editor/PlayerPreview";
import { Stage } from "@/components/editor/Stage";
import { Timeline } from "@/components/editor/Timeline";
import { ToolRail } from "@/components/editor/ToolRail";
import { Drawer, SelectionInspector } from "@/components/editor/Drawer";
import { orderClips } from "@/components/job/ResultsGrid";
import { ApiError, downloadUrl, getJob, type JobView, makeVariant } from "@/lib/api";
import { editorStore, useEditor } from "@/lib/editor-store";
import { fakeJobAt } from "@/lib/fake-job";
import { fakeProject } from "@/lib/fake-project";
import { usePlayhead } from "@/lib/playhead";

function isTyping(e: KeyboardEvent) {
  const el = e.target as HTMLElement | null;
  return !!el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable);
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

function EditorPage() {
  const { id, clip } = useParams<{ id: string; clip: string }>();
  const fake = useSearchParams().get("fake") === "1";
  const project = useEditor((s) => s.project);
  const error = useEditor((s) => s.error);
  const [job, setJob] = useState<JobView | null>(null);
  const [exporting, setExporting] = useState(false);
  const router = useRouter();
  const resultsHref = `/jobs/${id}${fake ? "?fake=1" : ""}`;

  async function onVariant() {
    try {
      await makeVariant(id, clip);
      router.push(resultsHref);
    } catch (e) {
      editorStore.setState({ error: e instanceof ApiError ? e.message : "Couldn't make another version." });
    }
  }

  useEffect(() => {
    usePlayhead.setState({ t: 0, playing: false });
    if (fake) {
      editorStore.setState({ jobId: id, clipId: clip, project: fakeProject(), past: [], future: [], dirty: false,
                             error: null, selection: { kind: null, id: null } });
      setJob(fakeJobAt(60_000));
      return;
    }
    void editorStore.getState().load(id, clip);
    getJob(id).then(setJob).catch(() => setJob(null));
  }, [id, clip, fake]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (isTyping(e)) return;
      const mod = e.ctrlKey || e.metaKey;
      const s = editorStore.getState();
      if (e.code === "Space") {
        e.preventDefault();
        const p = usePlayhead.getState();
        p.setPlaying(!p.playing);
      } else if (mod && e.key.toLowerCase() === "z") {
        e.preventDefault();
        if (e.shiftKey) s.redo();
        else s.undo();
      } else if (mod && e.key.toLowerCase() === "s") {
        e.preventDefault();
        void s.save();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  async function onExport() {
    setExporting(true);
    const s = editorStore.getState();
    if (s.dirty && !(await s.save())) {
      setExporting(false);
      return;
    }
    // Wait for the re-render to finish (the card leaves "updating"), then download the latest MP4.
    for (let i = 0; i < 120; i++) {
      try {
        const j = await getJob(id);
        const c = j.clips.find((x) => x.clip_id === clip);
        if (c?.status === "ready") break;
        if (c?.status === "failed") {
          editorStore.setState({ error: "The render failed. Try Export again." });
          setExporting(false);
          return;
        }
      } catch {
        /* keep waiting */
      }
      await sleep(2000);
    }
    window.location.href = downloadUrl(id, clip);
    setExporting(false);
  }

  const rank = job ? orderClips(job).find((x) => x.clip.clip_id === clip)?.rank ?? null : null;

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <EditorHeader clipNumber={rank} backHref={resultsHref} onExport={onExport} exporting={exporting}
                    onVariant={onVariant} />
      {error && <p role="alert" className="border-b border-subtle bg-panel px-4 py-2 text-xs text-primary">{error}</p>}
      <div className="flex min-h-0 flex-1">
        <ToolRail drawer={<Drawer job={job} />} />
        {project ? (fake ? <Stage /> : <Stage Preview={PlayerPreview} previewDrivesTime />) : <div className="grid flex-1 place-items-center bg-void text-sm text-muted">Loading…</div>}
        <Inspector>{project && <SelectionInspector />}</Inspector>
      </div>
      <Timeline song={job?.song ?? null} />
    </div>
  );
}

export default function Page() {
  return (
    <Suspense>
      <EditorPage />
    </Suspense>
  );
}
