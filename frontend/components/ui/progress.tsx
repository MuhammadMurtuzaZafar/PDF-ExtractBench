"use client";

import * as ProgressPrimitive from "@radix-ui/react-progress";
import { cn } from "@/lib/utils";

/** `value` runs from 0 to 1. */
export function Progress({ value, label, className }: { value: number; label: string; className?: string }) {
  const share = Math.round(Math.min(Math.max(value, 0), 1) * 100);
  return (
    <ProgressPrimitive.Root
      value={share}
      aria-label={label}
      className={cn("h-2 overflow-hidden rounded-full bg-muted", className)}
    >
      <ProgressPrimitive.Indicator
        className="h-full rounded-full bg-primary transition-[width] duration-300"
        style={{ width: `${share}%` }}
      />
    </ProgressPrimitive.Root>
  );
}
