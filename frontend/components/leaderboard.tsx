"use client";

import { ArrowDown, ArrowUp } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { CATEGORIES, Filters } from "@/components/filters";
import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { api } from "@/lib/api";
import { accuracy, megabytes, percent, plural, seconds } from "@/lib/format";
import type { ModelStats } from "@/lib/types";
import { useLoad } from "@/lib/use-load";

type Column = {
  key: "seconds_per_page" | "accuracy" | "peak_ram_mb" | "cpu_percent" | "peak_vram_mb" | "success_rate" | "runs";
  title: string;
  best: "low" | "high";
  cell: (row: ModelStats) => string;
};

const COLUMNS: Column[] = [
  { key: "seconds_per_page", title: "Time per page", best: "low", cell: (r) => seconds(r.seconds_per_page) },
  {
    key: "accuracy",
    title: "Accuracy",
    best: "high",
    cell: (r) => (r.accuracy === null ? "Not measured" : `${accuracy(r.accuracy)} (${plural(r.accuracy_runs, "run")})`),
  },
  { key: "peak_ram_mb", title: "Peak RAM", best: "low", cell: (r) => megabytes(r.peak_ram_mb) },
  { key: "cpu_percent", title: "CPU use", best: "low", cell: (r) => percent(r.cpu_percent) },
  { key: "peak_vram_mb", title: "Peak VRAM", best: "low", cell: (r) => megabytes(r.peak_vram_mb) },
  { key: "success_rate", title: "Success", best: "high", cell: (r) => percent(r.success_rate * 100) },
  { key: "runs", title: "Runs", best: "high", cell: (r) => r.runs.toLocaleString("en") },
];

function sorted(rows: ModelStats[], column: Column): ModelStats[] {
  const sign = column.best === "low" ? 1 : -1;
  return [...rows].sort((a, b) => {
    const [left, right] = [a[column.key], b[column.key]];
    if (left === null || right === null) return Number(left === null) - Number(right === null);
    return sign * (left - right);
  });
}

export function Leaderboard() {
  const [filters, setFilters] = useState<Record<string, string>>({});
  const [sort, setSort] = useState<Column>(COLUMNS[0]);
  const options = useLoad(() => Promise.all([api.filters(), api.config()]));
  const [available, config] = options.data ?? [];
  const modes = available?.modes ?? [];
  // Times for different kinds of extraction cannot be ranked together, so one is always chosen.
  useEffect(() => {
    if (modes.length && !filters.mode) setFilters({ mode: modes.includes("text") ? "text" : modes[0] });
  }, [modes, filters.mode]);
  const board = useLoad(
    async () => (filters.mode ? api.leaderboard(filters) : undefined),
    JSON.stringify(filters),
  );
  const error = options.error ?? board.error;

  if (error) return <Notice tone="error">{error.message}</Notice>;
  if (!available || !config || (modes.length && !board.data)) return <p role="status">Loading leaderboard</p>;
  if (!modes.length) {
    return (
      <div>
        <p>No benchmark has finished on this server yet. The leaderboard fills up from real runs only.</p>
        <Button asChild className="mt-4">
          <Link href="/">Run the first benchmark</Link>
        </Button>
      </div>
    );
  }
  return (
    <div className="grid gap-5 [&>*]:min-w-0">
      <Filters
        values={filters}
        onChange={setFilters}
        filters={[
          {
            key: "mode",
            label: "Extraction",
            all: "",
            options: modes.map((mode) => ({ value: mode, label: config.modes[mode].label })),
          },
          {
            key: "category",
            label: "PDF kind",
            all: "All kinds",
            options: available.categories.map((c) => ({ value: c, label: CATEGORIES[c] })),
          },
          {
            key: "hardware",
            label: "Hardware",
            all: "All hardware",
            options: available.hardware.map((h) => ({ value: h, label: h })),
          },
        ]}
      />
      {board.data?.models.length ? (
        <div className="relative overflow-x-auto rounded-xl border bg-card" tabIndex={0} role="region" aria-label="Leaderboard">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left">
                <th className="px-4 py-3 font-medium text-muted-foreground">Model</th>
                {COLUMNS.map((column) => {
                  const current = sort.key === column.key;
                  const Arrow = column.best === "low" ? ArrowUp : ArrowDown;
                  return (
                    <th
                      key={column.key}
                      aria-sort={current ? (column.best === "low" ? "ascending" : "descending") : undefined}
                      className="p-0 text-right font-medium"
                    >
                      <button
                        type="button"
                        onClick={() => setSort(column)}
                        className="inline-flex min-h-11 items-center gap-1 px-3 whitespace-nowrap text-muted-foreground -outline-offset-2 hover:text-foreground aria-pressed:font-semibold aria-pressed:text-foreground"
                        aria-pressed={current}
                      >
                        {column.title}
                        {current && <Arrow className="size-3.5" aria-hidden />}
                      </button>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {sorted(board.data.models, sort).map((row) => (
                <tr key={row.model} className="border-b last:border-0">
                  <th scope="row" className="px-4 py-3 text-left font-semibold whitespace-nowrap">
                    {row.name}
                  </th>
                  {COLUMNS.map((column) => (
                    <td key={column.key} className="px-3 py-3 text-right whitespace-nowrap tabular-nums">
                      {column.cell(row)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p>No runs match these filters.</p>
      )}
      <p className="max-w-prose text-sm text-muted-foreground">
        From {plural(board.data?.records ?? 0, "model run")}. Time, memory and CPU are medians. Accuracy is the average
        of runs that had a reference file. Users test different PDFs, so read small differences with care.
      </p>
    </div>
  );
}
