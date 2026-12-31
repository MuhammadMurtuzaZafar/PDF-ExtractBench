import type { Metadata } from "next";
import { AnalyticsDashboard } from "@/components/analytics";

export const metadata: Metadata = { title: "Analytics" };

export default function AnalyticsPage() {
  return (
    <>
      <h1 className="text-3xl font-semibold tracking-tight">Analytics</h1>
      <p className="mt-2 mb-8 max-w-2xl text-muted-foreground">
        How the models behave across all benchmarks on this server.
      </p>
      <AnalyticsDashboard />
    </>
  );
}
