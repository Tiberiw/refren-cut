"use client";

import * as Popover from "@radix-ui/react-popover";
import { useState } from "react";
import { CtaButton } from "@/components/ds/CtaButton";
import { AppMark, Header } from "@/components/ds/Header";
import { useEditor } from "@/lib/editor-store";
import { PART_LABEL } from "@/lib/format";

const ICON_BTN = "grid h-8 w-8 place-items-center rounded-lg bg-control text-primary transition hover:bg-subtle disabled:text-muted";

type Props = {
  clipNumber: number | null; backHref: string; onExport: () => void; exporting: boolean; onVariant: () => void;
};

const ITEM = "flex w-full items-center justify-between rounded-md px-2.5 py-1.5 text-left text-xs text-primary hover:bg-control disabled:text-muted";

/** File menu: Save, Export, Make another version, Reset to AI version. */
function FileMenu({ onExport, onVariant }: { onExport: () => void; onVariant: () => void }) {
  const [open, setOpen] = useState(false);
  const save = useEditor((s) => s.save);
  const runAction = useEditor((s) => s.runAction);
  const busy = useEditor((s) => s.busy);
  const run = (fn: () => void) => () => {
    setOpen(false);
    fn();
  };
  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger asChild>
        <button type="button" className="h-8 rounded-lg px-2.5 text-xs text-muted hover:bg-control hover:text-primary">File</button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content align="start" sideOffset={6}
                         className="z-50 flex w-56 flex-col gap-0.5 rounded-xl border border-subtle bg-surface p-1.5 shadow-xl">
          <button type="button" className={ITEM} disabled={busy} onClick={run(() => void save())}>
            Save <span className="text-muted">Ctrl+S</span>
          </button>
          <button type="button" className={ITEM} disabled={busy} onClick={run(onExport)}>Export</button>
          <button type="button" className={ITEM} disabled={busy} onClick={run(onVariant)}>Make another version</button>
          <button type="button" className={ITEM} disabled={busy} onClick={run(() => void runAction("reset", null))}>
            Reset to AI version
          </button>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

export function EditorHeader({ clipNumber, backHref, onExport, exporting, onVariant }: Props) {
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
          <FileMenu onExport={onExport} onVariant={onVariant} />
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
