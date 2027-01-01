"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";
import { FileCard } from "@/components/playground/file-card";
import { ModePicker } from "@/components/playground/mode-picker";
import { ModelPicker } from "@/components/playground/model-picker";
import { ImageOptions, MoreOptions, PagePicker } from "@/components/playground/options";
import { UploadZone } from "@/components/playground/upload-zone";
import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { api } from "@/lib/api";
import { bytes, plural, seconds } from "@/lib/format";
import { forgetDocument, type RecentRun, recentRuns, rememberRun, rememberToken, tokenFor } from "@/lib/history";
import { countPages, modelsForMode } from "@/lib/selection";
import type { Estimate, Mode, PageSelection, PdfDocument } from "@/lib/types";
import { useLoad } from "@/lib/use-load";
import { cn } from "@/lib/utils";

function Step({ number, title, children }: { number: number; title: string; children: ReactNode }) {
  return (
    <section aria-labelledby={`step-${number}`}>
      <h2 id={`step-${number}`} className="mb-3 text-lg font-semibold">
        {number}. {title}
      </h2>
      {children}
    </section>
  );
}

export function Playground() {
  const router = useRouter();
  const setup = useLoad(() => Promise.all([api.config(), api.models()]));
  const [config, catalog] = setup.data ?? [];
  const models = catalog?.models;

  const [document, setDocument] = useState<PdfDocument>();
  const [progress, setProgress] = useState<number | null>(null);
  const [mode, setMode] = useState<Mode>("text");
  const [selected, setSelected] = useState<string[]>([]);
  const [pages, setPages] = useState<PageSelection>({ kind: "all" });
  const [dpi, setDpi] = useState(150);
  const [format, setFormat] = useState<"png" | "jpeg">("png");
  const [documentType, setDocumentType] = useState("unspecified");
  const [estimate, setEstimate] = useState<Estimate>();
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string>();
  const [recent, setRecent] = useState<RecentRun[]>([]);

  useEffect(() => setRecent(recentRuns().slice(0, 5)), []);
  // After a server start the worker takes a few seconds to report its models.
  const waiting = !!catalog && !catalog.workers.length && !setup.loading;
  useEffect(() => {
    if (!waiting) return;
    const timer = setTimeout(setup.reload, 5000);
    return () => clearTimeout(timer);
  }, [waiting, setup.reload]);
  useEffect(() => {
    if (models) setSelected((old) => modelsForMode(models, old, mode));
  }, [models]); // only when the catalogue changes: changeMode handles a new mode

  const pageCount = document ? countPages(pages, document.page_count) : null;
  const withinLimit = !!pageCount && !!config && pageCount <= config.limits.max_pages;

  useEffect(() => {
    setEstimate(undefined);
    if (!withinLimit || !pageCount || !selected.length) return;
    const abort = new AbortController();
    const timer = setTimeout(() => {
      // The estimate is a hint. Without it the page simply shows none.
      api.estimate(mode, selected, pageCount, abort.signal).then(setEstimate, () => {});
    }, 300);
    return () => {
      clearTimeout(timer);
      abort.abort();
    };
  }, [mode, selected, pageCount, withinLimit]);

  const changeMode = (next: Mode) => {
    setMode(next);
    if (models) setSelected(modelsForMode(models, selected, next));
  };

  const upload = async (file: File) => {
    setError(undefined);
    if (config && file.size > config.limits.max_file_size_mb * 1024 * 1024) {
      setError(`This file is ${bytes(file.size)}. The limit is ${config.limits.max_file_size_mb} MB.`);
      return;
    }
    setProgress(0);
    try {
      const { delete_token, ...uploaded } = await api.upload(file, setProgress);
      rememberToken(uploaded.id, delete_token);
      const limit = config?.limits.max_pages ?? uploaded.page_count;
      setPages(uploaded.page_count > limit ? { kind: "first", first: limit } : { kind: "all" });
      setDocument(uploaded);
    } catch (problem) {
      setError((problem as Error).message);
    }
    setProgress(null);
  };

  const remove = async () => {
    if (!document) return;
    setDocument(undefined);
    setError(undefined);
    const token = tokenFor(document.id);
    try {
      if (token) await api.deleteDocument(document.id, token);
      forgetDocument(document.id);
      setRecent(recentRuns().slice(0, 5));
    } catch (problem) {
      setError(`The file could not be deleted from the server now. ${(problem as Error).message}`);
    }
  };

  const start = async () => {
    if (!document) return;
    setStarting(true);
    setError(undefined);
    try {
      const run = await api.createRun({
        document_id: document.id,
        mode,
        models: selected,
        pages,
        dpi,
        image_format: format,
        document_type: documentType,
      });
      rememberRun({ id: run.id, documentId: document.id, filename: document.filename, createdAt: run.created_at });
      router.push(`/results/${run.id}`);
    } catch (problem) {
      setError((problem as Error).message);
      setStarting(false);
    }
  };

  const summary = !document
    ? "Upload a PDF to begin."
    : !selected.length
      ? "Select at least one model."
      : !withinLimit
        ? "Check the pages to test."
        : `${plural(pageCount ?? 0, "page")}, ${plural(selected.length, "model")}. ${
            estimate?.total_seconds != null
              ? `About ${estimate.total_seconds < 60 ? plural(Math.ceil(estimate.total_seconds), "second") : seconds(estimate.total_seconds)}${estimate.complete ? "" : ", not counting models without earlier runs"}.`
              : "No time estimate yet, because these models have no earlier runs here."
          }`;

  return (
    <div className="mt-8 grid gap-10">
      {setup.error && (
        <Notice tone="error" action={<Button variant="outline" size="sm" onClick={setup.reload}>Try again</Button>}>
          {setup.error.message}
        </Notice>
      )}
      {catalog && !catalog.workers.length && (
        <Notice
          tone="warning"
          action={<Button variant="outline" size="sm" onClick={setup.reload}>Check again</Button>}
        >
          No extraction worker is online, so benchmarks cannot start right now. You can still upload a file.
        </Notice>
      )}

      <Step number={1} title="Upload a PDF">
        {document ? (
          <FileCard document={document} onRemove={remove} />
        ) : (
          <UploadZone limits={config?.limits} progress={progress} onFile={upload} />
        )}
        {error && !document && (
          <Notice tone="error" className="mt-3">
            {error}
          </Notice>
        )}
      </Step>

      {config && models && (
        <>
          <Step number={2} title="Choose what to extract">
            <div className="grid gap-4">
              <ModePicker modes={config.modes} value={mode} onChange={changeMode} />
              {document?.category === "scanned" && (mode === "text" || mode === "tables") && (
                <Notice
                  action={
                    <Button variant="outline" size="sm" onClick={() => changeMode("ocr")}>
                      Switch to OCR
                    </Button>
                  }
                >
                  This PDF looks scanned. Models that only read stored text will find little or nothing in it.
                </Notice>
              )}
              {mode === "images" && (
                <ImageOptions dpi={dpi} format={format} maxDpi={config.limits.max_image_dpi} onDpi={setDpi} onFormat={setFormat} />
              )}
              {document && (
                <PagePicker
                  document={document}
                  limit={config.limits.max_pages}
                  value={pages}
                  count={pageCount}
                  onChange={setPages}
                />
              )}
            </div>
          </Step>

          <Step number={3} title="Select models">
            <ModelPicker
              models={models}
              modes={config.modes}
              mode={mode}
              selected={selected}
              limit={config.limits.max_models_per_run}
              onChange={setSelected}
            />
          </Step>

          {document && (
            <MoreOptions
              config={config}
              document={document}
              mode={mode}
              documentType={documentType}
              onDocumentType={setDocumentType}
              onDocument={setDocument}
            />
          )}

          <div
            className={cn(
              "-mx-4 border-t bg-card px-4 py-3 sm:mx-0 sm:rounded-xl sm:border",
              document && "sticky bottom-0 sm:bottom-4 sm:shadow-lg",
            )}
          >
            {error && document && (
              <Notice tone="error" className="mb-3">
                {error}
              </Notice>
            )}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="min-w-0 flex-1 basis-56 text-sm" aria-live="polite">
                {summary}
              </p>
              <Button
                size="lg"
                className="w-full sm:w-auto"
                disabled={!document || !selected.length || !withinLimit || starting}
                onClick={start}
              >
                {starting ? "Starting" : "Start benchmark"}
              </Button>
            </div>
          </div>
        </>
      )}

      {recent.length > 0 && !document && (
        <section aria-labelledby="recent">
          <h2 id="recent" className="mb-3 text-lg font-semibold">
            Your recent benchmarks
          </h2>
          <ul className="divide-y rounded-xl border bg-card text-sm">
            {recent.map((run) => (
              <li key={run.id}>
                <Link href={`/results/${run.id}`} className="flex min-h-11 flex-wrap items-center justify-between gap-x-4 px-4 py-2 hover:bg-muted">
                  <span className="min-w-0 break-words">{run.filename}</span>
                  <time dateTime={run.createdAt} className="text-muted-foreground">
                    {new Date(run.createdAt).toLocaleString()}
                  </time>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
