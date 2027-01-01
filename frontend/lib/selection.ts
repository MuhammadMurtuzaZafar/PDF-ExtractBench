import type { Mode, Model, PageSelection } from "./types.ts";

export type ModelFilter = "all" | "lightweight" | "high-accuracy" | "cpu" | "gpu";

export function matchesFilter(model: Model, filter: ModelFilter): boolean {
  if (filter === "all") return true;
  if (filter === "cpu") return model.cpu;
  if (filter === "gpu") return model.gpu;
  return model.tags.includes(filter);
}

export function usable(model: Model, mode: Mode): boolean {
  return model.available && model.modes.includes(mode);
}

/** Keeps the models that still fit the mode. Suggests two when none of them do. */
export function modelsForMode(models: Model[], selected: string[], mode: Mode): string[] {
  const fitting = models.filter((m) => usable(m, mode)).map((m) => m.id);
  const kept = selected.filter((id) => fitting.includes(id));
  return kept.length ? kept : fitting.slice(0, 2);
}

/** Counts the chosen pages, or returns null while the text is not a valid selection. */
export function countPages(selection: PageSelection, pageCount: number): number | null {
  if (selection.kind === "all") return pageCount;
  if (selection.kind === "first") {
    const first = selection.first ?? 0;
    return first >= 1 ? Math.min(first, pageCount) : null;
  }
  const pages = new Set<number>();
  for (const part of (selection.ranges ?? "").split(",").map((p) => p.trim())) {
    if (!part) continue;
    const match = /^(\d{1,6})(?:\s*-\s*(\d{1,6}))?$/.exec(part);
    if (!match) return null;
    const low = Number(match[1]);
    const high = Number(match[2] ?? match[1]);
    if (low < 1 || high > pageCount || low > high) return null;
    for (let page = low; page <= high; page++) pages.add(page);
  }
  return pages.size || null;
}
