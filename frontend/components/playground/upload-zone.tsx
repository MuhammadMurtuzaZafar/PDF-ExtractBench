"use client";

import { FileUp } from "lucide-react";
import { type DragEvent, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import type { Config } from "@/lib/types";
import { cn } from "@/lib/utils";

export function UploadZone({
  limits,
  progress,
  onFile,
}: {
  limits?: Config["limits"];
  progress: number | null;
  onFile: (file: File) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const busy = progress !== null;

  const drop = (event: DragEvent) => {
    event.preventDefault();
    setOver(false);
    const file = event.dataTransfer.files[0];
    if (file && !busy) onFile(file);
  };

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
      className={cn(
        "flex flex-col items-center rounded-xl border-2 border-dashed border-input bg-card px-4 py-12 text-center transition-colors sm:py-16",
        over && "border-primary bg-accent",
      )}
    >
      {busy ? (
        <div className="w-full max-w-sm" role="status">
          <p className="mb-3 font-medium">{progress < 1 ? "Uploading your PDF" : "Checking your PDF"}</p>
          <Progress value={progress} label="Upload" />
        </div>
      ) : (
        <>
          <FileUp className="mb-4 size-10 text-primary" strokeWidth={1.5} aria-hidden />
          <Button size="lg" onClick={() => input.current?.click()}>
            Browse files
          </Button>
          <p className="mt-3">or drop a PDF here</p>
          {limits && (
            <p className="mt-4 text-sm text-muted-foreground">
              PDF only, digital or scanned. Up to {limits.max_file_size_mb} MB, {limits.max_pages} pages per benchmark.
              <br />
              Files are deleted after {limits.retention_hours} hours.
            </p>
          )}
        </>
      )}
      <input
        ref={input}
        type="file"
        accept="application/pdf,.pdf"
        className="sr-only"
        tabIndex={-1}
        aria-label="PDF file"
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file) onFile(file);
        }}
      />
    </div>
  );
}
