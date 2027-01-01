"use client";

import { Select } from "@/components/ui/field";

export interface Filter {
  key: string;
  label: string;
  all: string;
  options: { value: string; label: string }[];
}

export function Filters({
  filters,
  values,
  onChange,
}: {
  filters: Filter[];
  values: Record<string, string>;
  onChange: (values: Record<string, string>) => void;
}) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:flex sm:flex-wrap">
      {filters.map(({ key, label, all, options }) => (
        <label key={key} className="grid min-w-0 max-w-full gap-1 text-sm text-muted-foreground">
          {label}
          <Select
            className="w-full text-foreground sm:max-w-64"
            value={values[key] ?? ""}
            onChange={(event) => onChange({ ...values, [key]: event.target.value })}
          >
            {all && <option value="">{all}</option>}
            {options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </label>
      ))}
    </div>
  );
}

export const CATEGORIES: Record<string, string> = { digital: "Digital", scanned: "Scanned", mixed: "Mixed" };
