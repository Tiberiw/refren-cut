"use client";

import { CtaButton } from "@/components/ds/CtaButton";
import { AppMark, Header } from "@/components/ds/Header";
import { useEditor } from "@/lib/editor-store";
import { PART_LABEL } from "@/lib/format";

const ICON_BTN = "grid h-8 w-8 place-items-center rounded-lg bg-control text-primary transition hover:bg-subtle disabled:text-muted";

type Props = { clipNumber: number | null; backHref: string; onExport: () => void; exporting: boolean };

export function EditorHeader({ clipNumber, backHref, onExport, exporting }: Props) {
  const project = useEditor((s) => s.project);
  const canUndo = useEditor((s) => s.past.length > 0);
  const canRedo = useEditor((s) => s.future.length > 0);
  const undo = useEditor((s) => s.undo);
  const redo = useEditor((s) => s.redo);
  const save = useEditor((s) => s.save);
  const dirty = useEditor((s) => s.dirty);
  const busy = useEditor((s) => s.busy);
  return (
    <Header
      left={
        <>
          <AppMark />
          <a href={backHref} className="text-xs text-muted hover:text-primary">← Results</a>
          <div className="ml-2 flex gap-1.5">
            <button type="button" aria-label="Undo" title="Undo (Ctrl+Z)" className={ICON_BTN} disabled={!canUndo}
                    onClick={undo}>↶</button>
            <button type="button" aria-label="Redo" title="Redo (Ctrl+Shift+Z)" className={ICON_BTN} disabled={!canRedo}
                    onClick={redo}>↷</button>
          </div>
        </>
      }
      center={
        project && (
          <>
            <span className="font-semibold uppercase tracking-wide text-primary">
              Clip {clipNumber ? `#${clipNumber}` : project.clip_id} · {PART_LABEL[project.part]}
            </span>
            <span className="rounded-md bg-control px-2 py-0.5 text-xs text-muted">1080p · 30fps</span>
            {dirty && <span className="text-xs text-muted">unsaved</span>}
          </>
        )
      }
      right={
        <>
          <button type="button" className="h-8 rounded-lg bg-control px-3 text-xs text-primary hover:bg-subtle
                                           disabled:text-muted" disabled={!dirty || busy} onClick={() => void save()}
                  title="Save (Ctrl+S)">
            Save
          </button>
          <CtaButton disabled={busy || exporting || !project} onClick={onExport}>
            {exporting ? "Rendering…" : "Export"}
          </CtaButton>
        </>
      }
    />
  );
}
