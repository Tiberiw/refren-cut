"use client";

import { CtaButton } from "./CtaButton";

type Props = { title: string; message: string; confirmLabel: string; onConfirm: () => void; onCancel: () => void };

/** In-app modal (never the browser's confirm()). */
export function ConfirmDialog({ title, message, confirmLabel, onConfirm, onCancel }: Props) {
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-void/70" onClick={onCancel}>
      <div role="dialog" aria-modal="true" aria-label={title} onClick={(e) => e.stopPropagation()}
           className="flex w-80 flex-col gap-3 rounded-xl border border-subtle bg-surface p-5">
        <h2 className="text-sm font-semibold text-primary">{title}</h2>
        <p className="text-sm text-muted">{message}</p>
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onCancel}
                  className="h-9 rounded-lg bg-control px-4 text-sm text-primary hover:bg-subtle">Cancel</button>
          <CtaButton onClick={onConfirm}>{confirmLabel}</CtaButton>
        </div>
      </div>
    </div>
  );
}
