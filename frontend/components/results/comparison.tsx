"use client";

import { Download } from "lucide-react";
import type { ReactNode } from "react";
import { describe } from "@/components/results/run-progress";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { accuracy, bytes, megabytes, percent, seconds } from "@/lib/format";
import type { Result, Run } from "@/lib/types";

function Marked({ on, children }: { on: boolean; children: ReactNode }) {
  return on ? (
    <mark className="rounded-sm bg-marker px-1.5 py-0.5 font-semibold text-marker-foreground">{children}</mark>
  ) : (
    children
  );
}

/** The headline: which model won, for each measure that at least two models have. */
export function Winners({ run }: { run: Run }) {
  const find = (id?: string) => run.results.find((r) => r.model_id === id);
  const lines = [
    { title: "Fastest", result: find(run.winners.fastest), value: (r: Result) => seconds(r.processing_seconds) },
    { title: "Lowest memory", result: find(run.winners.lowest_memory), value: (r: Result) => megabytes(r.peak_ram_mb) },
    { title: "Most accurate", result: find(run.winners.most_accurate), value: (r: Result) => accuracy(r.accuracy) },
  ].filter((line) => line.result);
  if (!lines.length) return null;
  return (
    <dl className="flex flex-wrap gap-x-12 gap-y-4">
      {lines.map(({ title, result, value }) => (
        <div key={title}>
          <dt className="text-sm text-muted-foreground">{title}</dt>
          <dd className="mt-0.5 text-xl font-semibold">
            <Marked on>{result?.model_name}</Marked>{" "}
            <span className="text-base font-normal tabular-nums">{result && value(result)}</span>
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function ComparisonTable({ run }: { run: Run }) {
  const gpu = run.results.some((r) => r.peak_vram_mb !== null);
  const { fastest, lowest_memory, most_accurate } = run.winners;
  const columns: { title: string; cell: (r: Result) => ReactNode }[] = [
    {
      title: "Processing time",
      cell: (r) => <Marked on={r.model_id === fastest}>{seconds(r.processing_seconds)}</Marked>,
    },
    { title: "Per page", cell: (r) => seconds(r.seconds_per_page) },
    { title: "Model loading", cell: (r) => seconds(r.load_seconds) },
    {
      title: "Peak RAM",
      cell: (r) => <Marked on={r.model_id === lowest_memory}>{megabytes(r.peak_ram_mb)}</Marked>,
    },
    { title: "CPU use", cell: (r) => percent(r.cpu_percent) },
    ...(gpu
      ? [
          { title: "GPU use", cell: (r: Result) => percent(r.gpu_percent) },
          { title: "Peak VRAM", cell: (r: Result) => megabytes(r.peak_vram_mb) },
        ]
      : []),
    { title: "Output size", cell: (r) => bytes(r.output_bytes) },
    {
      title: "Accuracy",
      cell: (r) => <Marked on={r.model_id === most_accurate}>{accuracy(r.accuracy)}</Marked>,
    },
  ];
  return (
    <div>
      <div className="relative overflow-x-auto rounded-xl border bg-card" tabIndex={0} role="region" aria-label="Comparison table">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b text-left text-muted-foreground">
              <th className="px-4 py-3 font-medium">Model</th>
              {columns.map(({ title }) => (
                <th key={title} className="px-3 py-3 text-right font-medium whitespace-nowrap">
                  {title}
                </th>
              ))}
              <th className="px-4 py-3">
                <span className="sr-only">Download</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {run.results.map((result) => (
              <tr key={result.model_id} className="border-b last:border-0">
                <th scope="row" className="px-4 py-3 text-left">
                  <span className="font-semibold whitespace-nowrap">{result.model_name}</span>
                  <span className="block font-normal text-muted-foreground">
                    {result.status === "completed" ? result.model_version : describe(result, run.pages.length)}
                  </span>
                </th>
                {columns.map(({ title, cell }) => (
                  <td key={title} className="px-3 py-3 text-right whitespace-nowrap tabular-nums">
                    {cell(result)}
                  </td>
                ))}
                <td className="px-4 py-3 text-right">
                  {!!result.artifacts?.length && (
                    <Button asChild variant="outline" size="sm">
                      <a href={api.bundleUrl(run.id, result.model_id)} aria-label={`Download the output of ${result.model_name}`}>
                        <Download aria-hidden />
                        Download
                      </a>
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-2 max-w-prose text-sm text-muted-foreground">
        Processing time does not include model loading. CPU use is relative to one core, so 200% means two busy cores.
        {gpu ? "" : " This server has no GPU, so GPU and VRAM use were not measured."}
      </p>
    </div>
  );
}
