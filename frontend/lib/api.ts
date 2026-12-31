import type {
  Analytics,
  Artifact,
  Config,
  Estimate,
  FilterOptions,
  Hardware,
  Mode,
  Model,
  ModelStats,
  PageSelection,
  PdfDocument,
  Run,
} from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
const BASE = `${API_URL}/api/v1`;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly code: string,
    readonly status: number,
  ) {
    super(message);
  }
}

const OFFLINE = "The benchmark server cannot be reached. Check your connection and try again.";

function toError(status: number, body: unknown): ApiError {
  const detail = (body as { detail?: { code?: string; message?: string } } | null)?.detail;
  if (detail?.message) return new ApiError(detail.message, detail.code ?? "error", status);
  return new ApiError("The server could not handle this request.", "error", status);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, init);
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new ApiError(OFFLINE, "offline", 0);
  }
  if (!response.ok) throw toError(response.status, await response.json().catch(() => null));
  return response.status === 204 ? (undefined as T) : response.json();
}

function post<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  return request(path, {
    method: "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
}

function query(values: Record<string, string>): string {
  const params = new URLSearchParams(Object.entries(values).filter(([, value]) => value));
  return params.size ? `?${params}` : "";
}

export const api = {
  config: () => request<Config>("/config"),
  models: () => request<{ models: Model[]; workers: { name: string; hardware: Hardware }[] }>("/models"),
  document: (id: string) => request<PdfDocument>(`/documents/${id}`),
  documentUrl: (id: string) => `${BASE}/documents/${id}/file`,

  /** XMLHttpRequest, because fetch cannot report upload progress. */
  upload(file: File, onProgress: (share: number) => void) {
    return new Promise<PdfDocument & { delete_token: string }>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${BASE}/documents`);
      xhr.responseType = "json";
      xhr.upload.onprogress = (event) => onProgress(event.loaded / event.total);
      xhr.onload = () =>
        xhr.status === 201 ? resolve(xhr.response) : reject(toError(xhr.status, xhr.response));
      xhr.onerror = () => reject(new ApiError(OFFLINE, "offline", 0));
      const form = new FormData();
      form.append("file", file);
      xhr.send(form);
    });
  },

  uploadReference(id: string, token: string, file: File) {
    const form = new FormData();
    form.append("file", file);
    return request<PdfDocument>(`/documents/${id}/reference`, {
      method: "POST",
      headers: { "X-Delete-Token": token },
      body: form,
    });
  },

  deleteDocument: (id: string, token: string) =>
    request<void>(`/documents/${id}`, { method: "DELETE", headers: { "X-Delete-Token": token } }),

  estimate: (mode: Mode, models: string[], pageCount: number, signal: AbortSignal) =>
    post<Estimate>("/estimates", { mode, models, page_count: pageCount }, signal),

  createRun: (body: {
    document_id: string;
    mode: Mode;
    models: string[];
    pages: PageSelection;
    dpi: number;
    image_format: "png" | "jpeg";
    document_type: string;
  }) => post<Run>("/runs", body),

  run: (id: string) => request<Run>(`/runs/${encodeURIComponent(id)}`),
  cancelRun: (id: string) => post<Run>(`/runs/${id}/cancel`),
  artifactUrl: (run: string, model: string, artifact: Artifact) =>
    `${BASE}/runs/${run}/models/${model}/files/${artifact.name}`,
  reportUrl: (run: string, kind: "json" | "md") => `${BASE}/runs/${run}/report.${kind}`,
  bundleUrl: (run: string, model?: string) => `${BASE}/runs/${run}/bundle.zip${query({ model: model ?? "" })}`,

  analytics: (filters: Record<string, string>) => request<Analytics>(`/analytics${query(filters)}`),
  filters: () => request<FilterOptions>("/analytics/filters"),
  leaderboard: (filters: Record<string, string>) =>
    request<{ records: number; models: ModelStats[] }>(`/leaderboard${query(filters)}`),
};
