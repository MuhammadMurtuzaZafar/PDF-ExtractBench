"use client";

import type { ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Line,
  LineChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card } from "@/components/ui/card";

const tick = { fill: "var(--muted-foreground)", fontSize: 12 };
const axis = { tick, tickLine: false, axisLine: { stroke: "var(--grid)" } };

export function ChartCard({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  return (
    <Card className="min-w-0 p-4">
      <h3 className="font-semibold">{title}</h3>
      {note && <p className="mt-0.5 text-sm text-muted-foreground">{note}</p>}
      <div className="mt-4">{children}</div>
    </Card>
  );
}

function Tip({ title, rows }: { title: string; rows: [string, string][] }) {
  return (
    <div className="rounded-lg border bg-card px-3 py-2 text-sm shadow-md">
      <p className="font-semibold">{title}</p>
      {rows.map(([name, value]) => (
        <p key={name} className="tabular-nums">
          <span className="text-muted-foreground">{name}</span> {value}
        </p>
      ))}
    </div>
  );
}

export interface BarRow {
  name: string;
  value: number;
  detail?: [string, string][];
}

/** One measure, one colour: the row label says which model it is. */
export function Bars({ rows, format, max }: { rows: BarRow[]; format: (value: number) => string; max?: number }) {
  if (!rows.length) return <p className="py-6 text-sm text-muted-foreground">Nothing was measured yet.</p>;
  const labelled = rows.map((row) => ({ ...row, label: format(row.value) }));
  return (
    <ResponsiveContainer width="100%" height={rows.length * 40 + 16}>
      <BarChart data={labelled} layout="vertical" margin={{ left: 0, right: 72, top: 0, bottom: 0 }}>
        <XAxis type="number" hide domain={[0, max ?? "dataMax"]} />
        <YAxis type="category" dataKey="name" width={132} {...axis} />
        <Tooltip
          cursor={{ fill: "var(--muted)" }}
          content={({ active, payload }) => {
            const row = payload?.[0]?.payload as (BarRow & { label: string }) | undefined;
            return active && row ? <Tip title={row.name} rows={[["Value", row.label], ...(row.detail ?? [])]} /> : null;
          }}
        />
        <Bar dataKey="value" fill="var(--series)" barSize={18} radius={[0, 4, 4, 0]} minPointSize={2} isAnimationActive={false}>
          <LabelList dataKey="label" position="right" fill="var(--foreground)" fontSize={12} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export interface Point {
  name: string;
  x: number;
  y: number;
}

export function Points({
  points,
  x,
  y,
  labels,
}: {
  points: Point[];
  x: { name: string; format: (value: number) => string };
  y: { name: string; format: (value: number) => string; domain?: [number, number] };
  labels?: boolean;
}) {
  if (!points.length) return <p className="py-6 text-sm text-muted-foreground">Nothing was measured yet.</p>;
  const widest = Math.max(...points.map((point) => point.x));
  return (
    <>
      <p className="text-xs text-muted-foreground">{y.name}</p>
      <ResponsiveContainer width="100%" height={260}>
        <ScatterChart margin={{ left: 0, right: 20, top: 16, bottom: 4 }}>
          <CartesianGrid stroke="var(--grid)" />
          <XAxis type="number" dataKey="x" tickFormatter={x.format} {...axis} />
          <YAxis type="number" dataKey="y" width={64} tickFormatter={y.format} domain={y.domain ?? [0, "auto"]} {...axis} />
          <Tooltip
            content={({ active, payload }) => {
              const point = payload?.[0]?.payload as Point | undefined;
              return active && point ? (
                <Tip title={point.name} rows={[[x.name, x.format(point.x)], [y.name, y.format(point.y)]]} />
              ) : null;
            }}
          />
          <Scatter
            data={points}
            isAnimationActive={false}
            shape={({ cx = 0, cy = 0, payload }: { cx?: number; cy?: number; payload?: Point }) => {
              const left = (payload?.x ?? 0) > widest / 2; // keep the name inside the plot
              return (
                <g>
                  <circle cx={cx} cy={cy} r={5} fill="var(--series)" stroke="var(--card)" strokeWidth={2} />
                  {labels && (
                    <text x={cx + (left ? -10 : 10)} y={cy + 4} textAnchor={left ? "end" : "start"} fontSize={12} fill="var(--foreground)">
                      {payload?.name}
                    </text>
                  )}
                </g>
              );
            }}
          />
        </ScatterChart>
      </ResponsiveContainer>
      <p className="text-right text-xs text-muted-foreground">{x.name}</p>
    </>
  );
}

export function Timeline({
  data,
  field,
  name,
  format,
}: {
  data: { t: number }[];
  field: string;
  name: string;
  format: (value: number) => string;
}) {
  return (
    <ResponsiveContainer width="100%" height={150}>
      <LineChart data={data} margin={{ left: 0, right: 12, top: 8, bottom: 0 }}>
        <CartesianGrid stroke="var(--grid)" vertical={false} />
        <XAxis type="number" dataKey="t" domain={[0, "dataMax"]} tickFormatter={(t) => `${t} s`} {...axis} />
        <YAxis width={64} tickFormatter={format} {...axis} />
        <Tooltip
          content={({ active, payload, label }) =>
            active && payload?.length ? (
              <Tip title={`${label} s`} rows={[[name, format(Number(payload[0].value))]]} />
            ) : null
          }
        />
        <Line dataKey={field} stroke="var(--series)" strokeWidth={2} dot={false} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}
