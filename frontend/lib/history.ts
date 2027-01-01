// Kept in this browser only: recent benchmarks, and the tokens that let the uploader delete files.

export interface RecentRun {
  id: string;
  documentId: string;
  filename: string;
  createdAt: string;
}

const RUNS = "extractbench.runs";
const TOKENS = "extractbench.tokens";

function read<T>(key: string, fallback: T): T {
  try {
    return JSON.parse(localStorage.getItem(key) ?? "") as T;
  } catch {
    return fallback;
  }
}

function write(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage can be full or blocked. History is a convenience, so carry on without it.
  }
}

export const recentRuns = () => read<RecentRun[]>(RUNS, []);
export const rememberRun = (run: RecentRun) =>
  write(RUNS, [run, ...recentRuns().filter((r) => r.id !== run.id)].slice(0, 20));
export const forgetDocument = (documentId: string) => {
  write(RUNS, recentRuns().filter((r) => r.documentId !== documentId));
  const { [documentId]: _, ...rest } = read<Record<string, string>>(TOKENS, {});
  write(TOKENS, rest);
};
export const tokenFor = (documentId: string): string | undefined =>
  read<Record<string, string>>(TOKENS, {})[documentId];
export const rememberToken = (documentId: string, token: string) =>
  write(TOKENS, { ...read<Record<string, string>>(TOKENS, {}), [documentId]: token });
