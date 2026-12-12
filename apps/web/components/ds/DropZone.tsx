"use client";

import { type ReactNode, useRef, useState } from "react";
import { cn } from "@/lib/cn";

type Props = {
  accept: string;
  multiple?: boolean;
  onFiles: (files: File[]) => void;
  label: string;
  hint?: string;
  children?: ReactNode;
  testId?: string;
};

/** Panel with a dashed hairline border; turns purple on drag-over; click opens the file browser. */
export function DropZone({ accept, multiple = false, onFiles, label, hint, children, testId = "dropzone" }: Props) {
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  return (
    <div
      data-testid={testId}
      role="button"
      tabIndex={0}
      onClick={() => input.current?.click()}
      onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        const files = Array.from(e.dataTransfer?.files ?? []);
        if (files.length) onFiles(multiple ? files : files.slice(0, 1));
      }}
      className={cn(
        "flex min-h-20 cursor-pointer flex-col justify-center gap-1 rounded-xl border border-dashed bg-panel px-4 py-3 transition",
        over ? "border-purple" : "border-subtle hover:border-muted",
      )}
    >
      {children ?? (
        <>
          <span className="text-sm text-primary">{label}</span>
          {hint && <span className="text-xs text-muted">{hint}</span>}
        </>
      )}
      <input
        ref={input}
        type="file"
        accept={accept}
        multiple={multiple}
        hidden
        onChange={(e) => {
          const files = Array.from(e.target.files ?? []);
          if (files.length) onFiles(files);
          e.target.value = "";
        }}
      />
    </div>
  );
}
