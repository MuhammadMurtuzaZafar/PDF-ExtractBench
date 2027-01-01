import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

const control =
  "min-h-10 rounded-lg border border-input bg-card px-3 text-sm disabled:opacity-50 aria-invalid:border-destructive";

export function Input({ className, ...props }: ComponentProps<"input">) {
  return <input className={cn(control, className)} {...props} />;
}

export function Select({ className, ...props }: ComponentProps<"select">) {
  return <select className={cn(control, "max-w-full pr-8", className)} {...props} />;
}
