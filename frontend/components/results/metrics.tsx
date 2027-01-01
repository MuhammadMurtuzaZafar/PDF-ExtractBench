"use client";

import { useState } from "react";
import { Bars, ChartCard, Timeline } from "@/components/charts";
import { Select } from "@/components/ui/field";
import { accuracy, megabytes, percent, seconds } from "@/lib/format";
import type { Result, Run } from "@/lib/types";

const SCORES: Record<string, string> = {
  character_error_rate: "Character error rate",
  word_error_rate: "Word error rate",
  word_f1: "Word match (F1)",
  cell_precision: "Table cells: correct among found",
  cell_recall: "Table cells: found among expected",
};

function rows(results: Result[], field: "processing_seconds" | "load_seconds" | "peak_ram_mb" | "cpu_percent" | "peak_vram_mb") {
  return results.flatMap((r) => (r[field] === null ? [] : [{ name: r.model_name, value: r[field] }]));
}

export function Metrics({ run }: { run: Run }) {
  const measured = run.results.filter((r) => r.samples && r.samples.length > 1);
  const [chosen, setChosen] = useState(measured[0]?.model_id);
  const detail = measured.find((r) => r.model_id === chosen);
  const scored = run.results.filter((r) => r.accuracy_detail);
  const vram = rows(run.results, "peak_vram_mb");
  const names = Object.keys(SCORES).filter((key) => scored.some((r) => key in (r.accuracy_detail ?? {})));

  return (
    <div className="mt-4 grid gap-4 md:grid-cols-2">
      <ChartCard title="Processing time" note="Page preparation and extraction. Shorter is better.">
        <Bars rows={rows(run.results, "processing_seconds")} format={seconds} />
      </ChartCard>
      <ChartCard title="Model loading time" note="Spent once, before the first page.">
        <Bars rows={rows(run.results, "load_seconds")} format={seconds} />
      </ChartCard>
      <ChartCard title="Peak RAM" note="The whole model process, including Python and its libraries.">
        <Bars rows={rows(run.results, "peak_ram_mb")} format={megabytes} />
      </ChartCard>
      <ChartCard title="CPU use" note="Average, relative to one core.">
        <Bars rows={rows(run.results, "cpu_percent")} format={percent} />
      </ChartCard>
      {vram.length > 0 && (
        <ChartCard title="Peak VRAM">
          <Bars rows={vram} format={megabytes} />
        </ChartCard>
      )}
      {scored.length > 0 && (
        <ChartCard title="Accuracy against your reference file">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="py-2 pr-3 font-medium">Model</th>
                  <th className="py-2 pr-3 text-right font-medium">Accuracy</th>
                  {names.map((key) => (
                    <th key={key} className="py-2 pr-3 text-right font-medium">
                      {SCORES[key]}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {scored.map((r) => (
                  <tr key={r.model_id} className="border-b last:border-0">
                    <th scope="row" className="py-2 pr-3 text-left font-medium">
                      {r.model_name}
                    </th>
                    <td className="py-2 pr-3 text-right tabular-nums">{accuracy(r.accuracy)}</td>
                    {names.map((key) => (
                      <td key={key} className="py-2 pr-3 text-right tabular-nums">
                        {accuracy(r.accuracy_detail?.[key] as number | undefined)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </ChartCard>
      )}
      {detail && (
        <div className="md:col-span-2">
          <ChartCard title="Memory and CPU over time" note="Sampled about ten times a second while the model ran.">
            <Select aria-label="Model" value={chosen} onChange={(event) => setChosen(event.target.value)}>
              {measured.map((r) => (
                <option key={r.model_id} value={r.model_id}>
                  {r.model_name}
                </option>
              ))}
            </Select>
            <div className="mt-4 grid gap-6 md:grid-cols-2">
              <div>
                <h4 className="mb-1 text-sm font-medium">RAM</h4>
                <Timeline data={detail.samples ?? []} field="ram_mb" name="RAM" format={megabytes} />
              </div>
              <div>
                <h4 className="mb-1 text-sm font-medium">CPU</h4>
                <Timeline data={detail.samples ?? []} field="cpu_percent" name="CPU" format={percent} />
              </div>
            </div>
          </ChartCard>
        </div>
      )}
    </div>
  );
}
