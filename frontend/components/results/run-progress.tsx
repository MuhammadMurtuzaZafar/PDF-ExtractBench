"use client";

import { Check, CircleDashed, LoaderCircle, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { api } from "@/lib/api";
import { plural } from "@/lib/format";
import type { Result, Run } from "@/lib/types";

const PHASES: Record<string, string> = {
  starting: "Starting",
  loading: "Loading model",
  extracting: "Extracting",
  saving: "Saving output",
  scoring: "Saving output",
};
const STATUS: Record<Result["status"], string> = {
  pending: "Waiting",
  running: "Running",
  completed: "Completed",
  failed: "Failed",
  timeout: "Timed out",
  cancelled: "Cancelled",
};

function StatusIcon({ status }: { status: Result["status"] }) {
  const props = { className: "size-5 shrink-0", "aria-hidden": true };
  if (status === "completed") return <Check {...props} />;
  if (status === "running") return <LoaderCircle {...props} className="size-5 shrink-0 animate-spin text-primary" />;
  if (status === "pending") return <CircleDashed {...props} className="size-5 shrink-0 text-muted-foreground" />;
  return <X {...props} className="size-5 shrink-0 text-destructive" />;
}

export function describe(result: Result, pages: number): string {
  if (result.status !== "running") return STATUS[result.status];
  const phase = PHASES[result.phase ?? ""] ?? "Running";
  return result.phase === "extracting" && result.pages_done
    ? `${phase}, ${result.pages_done} of ${plural(pages, "page")}`
    : phase;
}

function share(result: Result, pages: number): number {
  if (result.status === "pending") return 0;
  if (result.status !== "running") return 1;
  const base = { starting: 0.02, loading: 0.05, extracting: 0.15 }[result.phase ?? ""] ?? 0.95;
  return result.phase === "extracting" ? base + (0.8 * result.pages_done) / pages : base;
}

export function RunProgress({ run, onChange }: { run: Run; onChange: (run: Run) => void }) {
  const [error, setError] = useState<string>();
  const [cancelling, setCancelling] = useState(false);
  const done = run.results.reduce((sum, result) => sum + share(result, run.pages.length), 0) / run.results.length;

  const cancel = async () => {
    setCancelling(true);
    setError(undefined);
    try {
      onChange(await api.cancelRun(run.id));
    } catch (problem) {
      setError((problem as Error).message);
      setCancelling(false);
    }
  };

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold" aria-live="polite">
          {run.status === "queued"
            ? run.queue_position
              ? `Waiting for ${plural(run.queue_position, "benchmark")} ahead of yours`
              : "Waiting for a worker"
            : "Benchmark running"}
        </h2>
        <Button variant="outline" onClick={cancel} disabled={cancelling}>
          {cancelling ? "Cancelling" : "Cancel benchmark"}
        </Button>
      </div>
      <Progress value={done} label="Benchmark progress" className="mt-4" />
      <ul className="mt-5 grid gap-3">
        {run.results.map((result) => (
          <li key={result.model_id} className="flex items-center gap-3">
            <StatusIcon status={result.status} />
            <span className="font-medium">{result.model_name}</span>
            <span className="text-sm text-muted-foreground tabular-nums">{describe(result, run.pages.length)}</span>
          </li>
        ))}
      </ul>
      <p className="mt-5 text-sm text-muted-foreground">
        Models run one after another, so they do not compete for memory and processor time. You can close this page and
        return to the same address later.
      </p>
      {error && (
        <p role="alert" className="mt-2 text-sm text-destructive">
          {error}
        </p>
      )}
    </Card>
  );
}
