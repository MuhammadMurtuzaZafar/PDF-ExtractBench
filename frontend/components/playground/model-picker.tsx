"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { plural } from "@/lib/format";
import { type ModelFilter, matchesFilter, usable } from "@/lib/selection";
import type { Config, Mode, Model } from "@/lib/types";
import { cn } from "@/lib/utils";

const FILTERS: { id: ModelFilter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "lightweight", label: "Lightweight" },
  { id: "high-accuracy", label: "High accuracy" },
  { id: "cpu", label: "Runs on CPU" },
  { id: "gpu", label: "Can use a GPU" },
];

export function ModelPicker({
  models,
  modes,
  mode,
  selected,
  limit,
  onChange,
}: {
  models: Model[];
  modes: Config["modes"];
  mode: Mode;
  selected: string[];
  limit: number;
  onChange: (ids: string[]) => void;
}) {
  const [filter, setFilter] = useState<ModelFilter>("all");
  const shown = models.filter((model) => matchesFilter(model, filter));
  const ready = shown.filter((model) => usable(model, mode));
  const rest = shown.filter((model) => !usable(model, mode));
  const compatible = ready.map((model) => model.id);

  const toggle = (id: string) =>
    onChange(selected.includes(id) ? selected.filter((other) => other !== id) : [...selected, id]);

  const list = (items: Model[]) => (
    <ul className="divide-y rounded-xl border bg-card">
      {items.map((model) => {
        const supported = model.modes.includes(mode);
        const enabled = usable(model, mode);
        const checked = selected.includes(model.id);
        const full = !checked && selected.length >= limit;
        const problem = !supported
          ? `Does not support ${modes[mode].label}`
          : !model.available
            ? model.reason
            : full
              ? `You can compare up to ${limit} models`
              : null;
        return (
          <li key={model.id} className="flex gap-3 p-4">
            <Checkbox
              id={`model-${model.id}`}
              checked={checked}
              disabled={!enabled || full}
              aria-describedby={`about-${model.id}`}
              onCheckedChange={() => toggle(model.id)}
              className="mt-0.5"
            />
            <div className="min-w-0 flex-1 text-sm">
              <label
                htmlFor={`model-${model.id}`}
                className={cn("text-base font-semibold", !enabled && "cursor-not-allowed text-muted-foreground")}
              >
                {model.name}
              </label>
              {problem && <span className="ml-2 rounded bg-muted px-1.5 py-0.5 text-muted-foreground">{problem}</span>}
              <p id={`about-${model.id}`} className="mt-0.5 max-w-prose text-muted-foreground">
                {model.description}
              </p>
              <details className="mt-1">
                <summary className="w-fit cursor-pointer py-1 text-primary underline-offset-4 hover:underline">
                  Model details
                </summary>
                <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
                  {(
                    [
                      ["Made by", model.vendor],
                      ["Supports", model.modes.map((m) => modes[m].label).join(", ")],
                      ["Hardware", model.hardware],
                      ["Memory need", model.expected_ram],
                      ["Model files", model.model_size],
                      ["Version", model.version],
                      ["Licence", [model.license, model.license_note].filter(Boolean).join(". ")],
                      ["Note", model.note],
                    ] as [string, string | null][]
                  ).map(
                    ([name, value]) =>
                      value && (
                        <div key={name} className="contents">
                          <dt className="text-muted-foreground">{name}</dt>
                          <dd>{value}</dd>
                        </div>
                      ),
                  )}
                </dl>
                <a href={model.url} className="mt-1 inline-block py-1 text-primary underline underline-offset-4">
                  Project page
                </a>
              </details>
            </div>
          </li>
        );
      })}
    </ul>
  );

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div role="group" aria-label="Filter models" className="flex flex-wrap gap-2">
          {FILTERS.map(({ id, label }) => (
            <button
              key={id}
              type="button"
              aria-pressed={filter === id}
              onClick={() => setFilter(id)}
              className={cn(
                "min-h-9 rounded-full border bg-card px-3 text-sm hover:border-input",
                filter === id && "border-primary bg-accent font-medium",
              )}
            >
              {label}
            </button>
          ))}
        </div>
        <Button
          variant="link"
          size="inline"
          className="min-h-9"
          disabled={!compatible.length}
          onClick={() => onChange([...new Set([...selected, ...compatible])].slice(0, limit))}
        >
          Select all compatible
        </Button>
        {selected.length > 0 && (
          <Button variant="link" size="inline" className="min-h-9" onClick={() => onChange([])}>
            Clear
          </Button>
        )}
      </div>

      {ready.length ? (
        list(ready)
      ) : (
        <p className="rounded-xl border bg-card p-4 text-sm">No model on this server can do this with the filter you chose.</p>
      )}
      {rest.length > 0 && (
        <details className="mt-3">
          <summary className="w-fit cursor-pointer py-2 text-sm font-medium text-primary underline-offset-4 hover:underline">
            {plural(rest.length, "more model")} that cannot run this here
          </summary>
          <div className="mt-2">{list(rest)}</div>
        </details>
      )}
    </div>
  );
}
