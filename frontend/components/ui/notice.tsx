import { CircleAlert, Info, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

const tones = {
  info: { icon: Info, box: "bg-accent" },
  warning: { icon: TriangleAlert, box: "bg-warning-soft" },
  error: { icon: CircleAlert, box: "bg-destructive-soft" },
};

export function Notice({
  tone = "info",
  children,
  action,
  className,
}: {
  tone?: keyof typeof tones;
  children: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  const { icon: Icon, box } = tones[tone];
  return (
    <div
      role={tone === "error" ? "alert" : undefined}
      className={cn("flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg px-4 py-3 text-sm", box, className)}
    >
      <div className="flex min-w-0 flex-1 basis-64 gap-3">
        <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
        <div className="min-w-0">{children}</div>
      </div>
      {action}
    </div>
  );
}
