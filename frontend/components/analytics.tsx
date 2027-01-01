"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Bars, ChartCard, Points } from "@/components/charts";
import { CATEGORIES, Filters } from "@/components/filters";
import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { api } from "@/lib/api";
import { accuracy, capitalize, megabytes, percent, plural, seconds } from "@/lib/format";
import { type RecentRun, recentRuns } from "@/lib/history";
import type { ModelStats } from "@/lib/types";
import { useLoad } from "@/lib/use-load";

type Measure = "seconds_per_page" | "peak_ram_mb" | "peak_vram_mb" | "cpu_percent" | "gpu_percent" | "success_rate";

export function AnalyticsDashboard() {
  const [filters, setFilters] = useState<Record<string, string>>({});
  const [runs, setRuns] = useState<RecentRun[]>([]);
  useEffect(() => setRuns(recentRuns()), []);
  const options = useLoad(() => Promise.all([api.filters(), api.config()]));
  const stats = useLoad(() => api.analytics(filters), JSON.stringify(filters));
  const [available, config] = options.data ?? [];
  const data = stats.data;
  const error = options.error ?? stats.error;

  if (error) return <Notice tone="error">{error.message}</Notice>;
  if (!available || !config || !data) return <p role="status">Loading analytics</p>;
  if (!available.models.length) {
    return (
      <div>
        <p>No benchmark has finished on this server yet. These charts show real runs only.</p>
        <Button asChild className="mt-4">
          <Link href="/">Run the first benchmark</Link>
        </Button>
      </div>
    );
  }

  const bars = (measure: Measure, factor = 1, order = 1) =>
    data.models
      .flatMap((m: ModelStats) => {
        const value = m[measure];
        return value === null
          ? []
          : [{ name: m.name, value: value * factor, detail: [["Runs", String(m.runs)]] as [string, string][] }];
      })
      .sort((a, b) => order * (a.value - b.value));
  const gpu = bars("gpu_percent");
  const vram = bars("peak_vram_mb");
  const categories = [...new Set(data.categories.map((c) => c.category))];

  return (
    <div className="grid gap-6 [&>*]:min-w-0">
      <Filters
        values={filters}
        onChange={setFilters}
        filters={[
          {
            key: "mode",
            label: "Extraction",
            all: "All extraction types",
            options: available.modes.map((m) => ({ value: m, label: config.modes[m].label })),
          },
          {
            key: "model",
            label: "Model",
            all: "All models",
            options: available.models.map((m) => ({ value: m.id, label: m.name })),
          },
          {
            key: "category",
            label: "PDF kind",
            all: "All kinds",
            options: available.categories.map((c) => ({ value: c, label: CATEGORIES[c] })),
          },
          {
            key: "document_type",
            label: "Document type",
            all: "All types",
            options: available.document_types.map((t) => ({
              value: t,
              label: t === "unspecified" ? "Not specified" : capitalize(t),
            })),
          },
          {
            key: "hardware",
            label: "Hardware",
            all: "All hardware",
            options: available.hardware.map((h) => ({ value: h, label: h })),
          },
          {
            key: "run",
            label: "Your benchmarks",
            all: "Everyone’s runs",
            options: runs.map((r) => ({ value: r.id, label: `${r.filename}, ${new Date(r.createdAt).toLocaleString()}` })),
          },
        ]}
      />
      <p aria-live="polite">
        {data.records
          ? `${plural(data.records, "model run")}, ${data.completed.toLocaleString("en")} completed. Values are medians.${vram.length ? "" : " None of them used a GPU."}`
          : "No runs match these filters."}
      </p>
      {data.records > 0 && (
        <div className="grid gap-4 md:grid-cols-2">
          <ChartCard title="Time per page" note="Shorter is better.">
            <Bars rows={bars("seconds_per_page")} format={seconds} />
          </ChartCard>
          <ChartCard title="Success rate" note="Completed runs, out of completed, failed and timed out.">
            <Bars rows={bars("success_rate", 100, -1)} format={percent} max={100} />
          </ChartCard>
          <ChartCard title="Peak RAM">
            <Bars rows={bars("peak_ram_mb")} format={megabytes} />
          </ChartCard>
          <ChartCard title="CPU use" note="Relative to one core.">
            <Bars rows={bars("cpu_percent")} format={percent} />
          </ChartCard>
          {vram.length > 0 && (
            <ChartCard title="Peak VRAM">
              <Bars rows={vram} format={megabytes} />
            </ChartCard>
          )}
          {gpu.length > 0 && (
            <ChartCard title="GPU use">
              <Bars rows={gpu} format={percent} max={100} />
            </ChartCard>
          )}
          <ChartCard title="Accuracy and speed" note="Models that were tested with a reference file. Top left is best.">
            <Points
              labels
              points={data.models.flatMap((m) =>
                m.accuracy === null || m.seconds_per_page === null
                  ? []
                  : [{ name: m.name, x: m.seconds_per_page, y: m.accuracy }],
              )}
              x={{ name: "Time per page", format: seconds }}
              y={{ name: "Accuracy", format: (value) => (value === 1 || value === 0 ? percent(value * 100) : accuracy(value)), domain: [0, 1] }}
            />
          </ChartCard>
          <ChartCard title="File size and processing time" note="One dot per model run. Filter by model to compare fairly.">
            <Points
              points={data.points.map((p) => ({ name: `${p.name}, ${plural(p.pages, "page")}`, x: p.size_mb, y: p.processing_seconds }))}
              x={{ name: "File size", format: megabytes }}
              y={{ name: "Processing time", format: seconds }}
            />
          </ChartCard>
          {categories.map((category) => (
            <ChartCard key={category} title={`${CATEGORIES[category]} PDFs`} note="Time per page.">
              <Bars
                rows={data.categories
                  .filter((c) => c.category === category && c.seconds_per_page !== null)
                  .map((c) => ({
                    name: c.name,
                    value: c.seconds_per_page as number,
                    detail: [["Runs", String(c.runs)]] as [string, string][],
                  }))
                  .sort((a, b) => a.value - b.value)}
                format={seconds}
              />
            </ChartCard>
          ))}
        </div>
      )}
    </div>
  );
}
