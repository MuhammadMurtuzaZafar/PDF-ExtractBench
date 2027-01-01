"use client";

import * as RadioGroup from "@radix-ui/react-radio-group";
import type { Config, Mode } from "@/lib/types";

const ORDER: Mode[] = ["text", "markdown", "json", "tables", "images", "ocr", "structured"];

export function ModePicker({ modes, value, onChange }: { modes: Config["modes"]; value: Mode; onChange: (mode: Mode) => void }) {
  return (
    <RadioGroup.Root
      value={value}
      onValueChange={(mode) => onChange(mode as Mode)}
      aria-label="What to extract"
      className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4"
    >
      {ORDER.map((mode) => (
        <RadioGroup.Item
          key={mode}
          value={mode}
          className="rounded-lg border bg-card p-3 text-left hover:border-input data-[state=checked]:border-primary data-[state=checked]:bg-accent data-[state=checked]:ring-1 data-[state=checked]:ring-primary"
        >
          <span className="block text-sm font-semibold">{modes[mode].label}</span>
          <span className="mt-0.5 block text-sm text-muted-foreground">{modes[mode].description}</span>
        </RadioGroup.Item>
      ))}
    </RadioGroup.Root>
  );
}
