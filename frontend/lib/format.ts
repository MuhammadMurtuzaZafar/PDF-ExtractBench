export const NOT_MEASURED = "–";

export function bytes(value: number | null | undefined): string {
  if (value == null) return NOT_MEASURED;
  if (value < 1024) return `${value} B`;
  const units = ["KB", "MB", "GB"];
  let size = value;
  let unit = -1;
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024;
    unit += 1;
  }
  return `${size.toFixed(size < 10 ? 1 : 0)} ${units[unit]}`;
}

export function megabytes(value: number | null | undefined): string {
  return value == null ? NOT_MEASURED : bytes(Math.round(value * 1024 * 1024));
}

export function seconds(value: number | null | undefined): string {
  if (value == null) return NOT_MEASURED;
  if (value === 0) return "0 s";
  if (value < 1) return `${Math.max(value * 1000, 0.1).toFixed(value < 0.01 ? 1 : 0)} ms`;
  if (value < 60) return `${value.toFixed(value < 10 ? 2 : 1)} s`;
  const whole = Math.round(value);
  return `${Math.floor(whole / 60)} min ${whole % 60} s`;
}

export function percent(value: number | null | undefined): string {
  return value == null ? NOT_MEASURED : `${Math.round(value)}%`;
}

/** Accuracy arrives as 0 to 1. Rounds down so that only a perfect score shows as 100%. */
export function accuracy(value: number | null | undefined): string {
  return value == null ? NOT_MEASURED : `${(Math.floor(value * 1000) / 10).toFixed(1)}%`;
}

export function plural(count: number, noun: string): string {
  return `${count.toLocaleString("en")} ${noun}${count === 1 ? "" : "s"}`;
}

/** [1,2,3,7] becomes "1–3, 7" */
export function pageList(pages: number[]): string {
  const parts: string[] = [];
  for (let i = 0; i < pages.length; i++) {
    const start = pages[i];
    while (pages[i + 1] === pages[i] + 1) i++;
    parts.push(start === pages[i] ? `${start}` : `${start}–${pages[i]}`);
  }
  return parts.join(", ");
}

export function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}
