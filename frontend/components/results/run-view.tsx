"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ComparisonTable, Winners } from "@/components/results/comparison";
import { Outputs } from "@/components/results/outputs";
import { RunProgress } from "@/components/results/run-progress";
import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { ApiError, api } from "@/lib/api";
import { bytes, pageList, plural } from "@/lib/format";
import { forgetDocument, tokenFor } from "@/lib/history";
import type { Run } from "@/lib/types";

const MODES: Record<Run["mode"], string> = {
  text: "PDF to Text",
  markdown: "PDF to Markdown",
  json: "PDF to JSON",
  tables: "PDF to Tables",
  images: "PDF to Images",
  ocr: "OCR",
  structured: "Everything",
};

export function RunView({ id }: { id: string }) {
  const [run, setRun] = useState<Run>();
  const [error, setError] = useState<ApiError>();
  const [owner, setOwner] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const active = !run || run.status === "queued" || run.status === "running";

  useEffect(() => {
    if (!active) return;
    let timer: ReturnType<typeof setTimeout>;
    let current = true;
    const poll = async () => {
      try {
        const next = await api.run(id);
        if (!current) return;
        setRun(next);
        setError(undefined);
      } catch (problem) {
        if (!current) return;
        setError(problem as ApiError);
        if ((problem as ApiError).status === 404) return;
      }
      timer = setTimeout(poll, document.hidden ? 5000 : 1000);
    };
    poll();
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [id, active]);

  const documentId = run?.document.id;
  useEffect(() => setOwner(!!documentId && !!tokenFor(documentId)), [documentId]);

  if (error?.status === 404) {
    return (
      <div className="py-12">
        <h1 className="text-2xl font-semibold">This benchmark does not exist</h1>
        <p className="mt-2 text-muted-foreground">Check the address, or start a new benchmark.</p>
        <Button asChild className="mt-6">
          <Link href="/">Test a PDF</Link>
        </Button>
      </div>
    );
  }
  if (!run) {
    return error ? <Notice tone="error">{error.message}</Notice> : <p role="status">Loading benchmark</p>;
  }

  const remove = async () => {
    if (!window.confirm("Delete the PDF and all outputs from the server? This cannot be undone.")) return;
    setDeleting(true);
    try {
      await api.deleteDocument(run.document.id, tokenFor(run.document.id) ?? "");
      forgetDocument(run.document.id);
      setRun(await api.run(id));
    } catch (problem) {
      setError(problem as ApiError);
    }
    setDeleting(false);
  };

  const { document: file, hardware } = run;
  const facts = [
    MODES[run.mode],
    `${run.pages.length === 1 ? "page" : "pages"} ${pageList(run.pages)} of ${file.page_count}`,
    ...(file.files_deleted ? [] : [bytes(file.size_bytes)]),
  ];

  return (
    <div className="grid gap-8 [&>*]:min-w-0">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight break-words sm:text-3xl">
            {file.files_deleted ? "Benchmark results" : file.filename}
          </h1>
          <p className="mt-1 text-muted-foreground">{facts.join(", ")}</p>
          {hardware && (
            <p className="mt-1 text-sm text-muted-foreground">
              Measured on {hardware.cpu}, {plural(hardware.cores, "core")}, {Math.round(hardware.ram_gb)} GB RAM
              {hardware.device === "gpu" && hardware.gpus[0] ? `, ${hardware.gpus[0].name}` : ", no GPU"}
            </p>
          )}
        </div>
        <Button asChild variant="outline">
          <Link href="/">Test another PDF</Link>
        </Button>
      </div>

      {error && <Notice tone="error">{error.message}</Notice>}
      {active ? (
        <RunProgress run={run} onChange={setRun} />
      ) : (
        <>
          {run.status === "cancelled" && (
            <Notice>This benchmark was cancelled. Models that finished before that are shown below.</Notice>
          )}
          {run.status === "failed" && <Notice tone="error">{run.error ?? "No model could process this PDF."}</Notice>}
          <Winners run={run} />
          <ComparisonTable run={run} />
          {run.accuracy_note && <p className="max-w-prose text-sm">{run.accuracy_note}</p>}
          {run.results.some((r) => r.error) && (
            <div className="grid gap-2">
              {run.results.map(
                (r) =>
                  r.error && (
                    <Notice key={r.model_id} tone="error">
                      <strong>{r.model_name}:</strong> <span className="break-words">{r.error}</span>
                    </Notice>
                  ),
              )}
            </div>
          )}
          {file.files_deleted ? (
            <Notice>The PDF and the extracted files have been deleted. The measurements remain.</Notice>
          ) : (
            <Outputs run={run} />
          )}

          <section aria-labelledby="download" className="border-t pt-6">
            <h2 id="download" className="text-lg font-semibold">
              Download the report
            </h2>
            <div className="mt-3 flex flex-wrap gap-3">
              <Button asChild>
                <a href={api.bundleUrl(run.id)}>{file.files_deleted ? "Reports (ZIP)" : "Report and all outputs (ZIP)"}</a>
              </Button>
              <Button asChild variant="outline">
                <a href={api.reportUrl(run.id, "md")}>Report as Markdown</a>
              </Button>
              <Button asChild variant="outline">
                <a href={api.reportUrl(run.id, "json")}>Report as JSON</a>
              </Button>
            </div>
            {!file.files_deleted && (
              <div className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-muted-foreground">
                <p>
                  Anyone with this address can see the PDF and the results. Files are deleted on{" "}
                  {new Date(file.expires_at).toLocaleString()}.
                </p>
                {owner && (
                  <Button variant="outline" size="sm" disabled={deleting} onClick={remove}>
                    {deleting ? "Deleting" : "Delete files now"}
                  </Button>
                )}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
