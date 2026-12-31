import type { Metadata } from "next";
import { Leaderboard } from "@/components/leaderboard";

export const metadata: Metadata = { title: "Model leaderboard" };

export default function LeaderboardPage() {
  return (
    <>
      <h1 className="text-3xl font-semibold tracking-tight">Model leaderboard</h1>
      <p className="mt-2 mb-8 max-w-2xl text-muted-foreground">
        Measured on this server, from benchmarks people ran on their own PDFs.
      </p>
      <Leaderboard />
    </>
  );
}
