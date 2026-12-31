"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/field";
import { ApiError, api } from "@/lib/api";
import { capitalize, plural } from "@/lib/format";
import { tokenFor } from "@/lib/history";
import type { Config, Mode, PageSelection, PdfDocument } from "@/lib/types";

const KINDS: { kind: PageSelection["kind"]; label: string }[] = [
  { kind: "all", label: "Whole file" },
  { kind: "first", label: "First pages" },
  { kind: "range", label: "Choose pages" },
];

export function PagePicker({
  document,
  limit,
  value,
  count,
  onChange,
}: {
  document: PdfDocument;
  limit: number;
  value: PageSelection;
  count: number | null;
  onChange: (value: PageSelection) => void;
}) {
  const problem =
    count === null
      ? value.kind === "range"
        ? `Enter pages between 1 and ${document.page_count}, such as 1-3, 7.`
        : "Enter how many pages to test."
      : count > limit
        ? `That is ${plural(count, "page")}. The limit here is ${limit} per benchmark.`
        : null;
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-semibold">Pages to test</legend>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
        {KINDS.map(({ kind, label }) => (
          <label key={kind} className="flex min-h-10 cursor-pointer items-center gap-2 text-sm">
            <input
              type="radio"
              name="pages"
              className="size-4 accent-primary"
              checked={value.kind === kind}
              onChange={() => onChange({ first: Math.min(limit, document.page_count), ranges: "", ...value, kind })}
            />
            {label}
          </label>
        ))}
        {value.kind === "first" && (
          <Input
            type="number"
            min={1}
            max={Math.min(limit, document.page_count)}
            aria-label="Number of pages"
            aria-invalid={!!problem}
            aria-describedby="pages-problem"
            className="w-24"
            value={value.first || ""}
            onChange={(event) => onChange({ ...value, first: event.target.valueAsNumber || 0 })}
          />
        )}
        {value.kind === "range" && (
          <Input
            aria-label="Pages"
            placeholder="1-3, 7"
            aria-invalid={!!problem}
            aria-describedby="pages-problem"
            className="w-40"
            value={value.ranges}
            onChange={(event) => onChange({ ...value, ranges: event.target.value })}
          />
        )}
      </div>
      <p id="pages-problem" className="mt-1 text-sm text-destructive empty:hidden" aria-live="polite">
        {problem}
      </p>
    </fieldset>
  );
}

export function ImageOptions({
  dpi,
  format,
  maxDpi,
  onDpi,
  onFormat,
}: {
  dpi: number;
  format: "png" | "jpeg";
  maxDpi: number;
  onDpi: (dpi: number) => void;
  onFormat: (format: "png" | "jpeg") => void;
}) {
  const choices = [72, 100, 150, 200, 300, 600].filter((value) => value <= maxDpi);
  return (
    <div className="flex flex-wrap gap-4 text-sm">
      <label className="grid gap-1 font-semibold">
        Image format
        <Select value={format} onChange={(event) => onFormat(event.target.value as "png" | "jpeg")}>
          <option value="png">PNG</option>
          <option value="jpeg">JPEG</option>
        </Select>
      </label>
      <label className="grid gap-1 font-semibold">
        Resolution
        <Select value={dpi} onChange={(event) => onDpi(Number(event.target.value))}>
          {choices.map((value) => (
            <option key={value} value={value}>
              {value} DPI
            </option>
          ))}
        </Select>
      </label>
    </div>
  );
}

export function MoreOptions({
  config,
  document,
  mode,
  documentType,
  onDocumentType,
  onDocument,
}: {
  config: Config;
  document: PdfDocument;
  mode: Mode;
  documentType: string;
  onDocumentType: (type: string) => void;
  onDocument: (document: PdfDocument) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const token = tokenFor(document.id);

  const send = async (file: File) => {
    setBusy(true);
    setError(undefined);
    try {
      onDocument(await api.uploadReference(document.id, token ?? "", file));
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "The reference file could not be used.");
    }
    setBusy(false);
  };

  return (
    <details className="rounded-xl border bg-card">
      <summary className="min-h-11 cursor-pointer px-4 py-3 text-sm font-semibold">
        More options: measure accuracy, document type
      </summary>
      <div className="grid gap-5 border-t p-4 text-sm">
        <div>
          <p className="font-semibold">Reference file for accuracy</p>
          <p className="mt-1 max-w-prose text-muted-foreground">
            Accuracy needs the correct answer to compare with. Add the exact text of the pages you test as TXT or
            Markdown, or the correct tables as CSV or JSON for {config.modes.tables.label}.
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <Button variant="outline" size="sm" disabled={busy} onClick={() => input.current?.click()}>
              {document.reference_kind ? "Replace reference file" : "Add reference file"}
            </Button>
            {document.reference_kind && (
              <span role="status">
                {document.reference_kind === "text" ? "Text reference added." : "Table reference added."}
                {(document.reference_kind === "tables") !== (mode === "tables") || mode === "images"
                  ? " It does not fit the extraction you selected, so accuracy will not be measured."
                  : ""}
              </span>
            )}
          </div>
          {error && (
            <p role="alert" className="mt-2 text-destructive">
              {error}
            </p>
          )}
          <input
            ref={input}
            type="file"
            accept=".txt,.md,.csv,.json"
            className="sr-only"
            tabIndex={-1}
            aria-label="Reference file"
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file) send(file);
            }}
          />
        </div>
        <label className="grid w-fit gap-1 font-semibold">
          Document type
          <Select value={documentType} onChange={(event) => onDocumentType(event.target.value)}>
            {config.document_types.map((type) => (
              <option key={type} value={type}>
                {type === "unspecified" ? "Not specified" : capitalize(type)}
              </option>
            ))}
          </Select>
        </label>
      </div>
    </details>
  );
}
