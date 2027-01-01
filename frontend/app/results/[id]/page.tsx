import type { Metadata } from "next";
import { RunView } from "@/components/results/run-view";

export const metadata: Metadata = { title: "Benchmark results", robots: { index: false } };

export default async function ResultsPage({ params }: { params: Promise<{ id: string }> }) {
  return <RunView id={(await params).id} />;
}
