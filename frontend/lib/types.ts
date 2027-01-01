// Mirrors backend/app/schemas/__init__.py

export type Mode = "text" | "markdown" | "json" | "tables" | "images" | "ocr" | "structured";

export interface ModeInfo {
  label: string;
  description: string;
  formats: string[];
}

export interface Config {
  limits: {
    max_pages: number;
    max_document_pages: number;
    max_file_size_mb: number;
    max_models_per_run: number;
    max_image_dpi: number;
    model_timeout_seconds: number;
    retention_hours: number;
  };
  modes: Record<Mode, ModeInfo>;
  document_types: string[];
}

export interface Model {
  id: string;
  name: string;
  vendor: string;
  description: string;
  modes: Mode[];
  license: string;
  license_note: string | null;
  cpu: boolean;
  gpu: boolean;
  tags: string[];
  hardware: string;
  expected_ram: string;
  model_size: string;
  url: string;
  note: string | null;
  available: boolean;
  reason: string | null;
  version: string | null;
}

export interface Hardware {
  cpu: string;
  cores: number;
  ram_gb: number;
  gpus: { name: string; vram_gb: number }[];
  device: "cpu" | "gpu";
  os: string;
}

export interface PdfDocument {
  id: string;
  filename: string;
  size_bytes: number;
  page_count: number;
  category: "digital" | "scanned" | "mixed";
  info: {
    has_text_layer?: boolean;
    has_scripts?: boolean;
    pdf_version?: string | null;
    first_page_size_pt?: [number, number];
    metadata?: Record<string, string>;
  };
  reference_kind: "text" | "tables" | null;
  files_deleted: boolean;
  created_at: string;
  expires_at: string;
}

export interface Artifact {
  name: string;
  kind: "text" | "markdown" | "json" | "tables" | "images";
  format: "txt" | "md" | "json" | "csv" | "png" | "jpeg";
  size: number;
  page?: number;
  /** For images, from models that recognise them: the kind of image, and the words in it. */
  label?: string;
  text?: string;
  description?: string;
}

export interface Sample {
  t: number;
  ram_mb: number;
  cpu_percent: number;
  gpu_percent?: number;
  vram_mb?: number;
}

export type ResultStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "timeout"
  | "cancelled";

export interface Result {
  model_id: string;
  model_name: string;
  status: ResultStatus;
  phase: string | null;
  pages_done: number;
  model_version: string | null;
  device: string | null;
  load_seconds: number | null;
  preprocess_seconds: number | null;
  extract_seconds: number | null;
  processing_seconds: number | null;
  total_seconds: number | null;
  seconds_per_page: number | null;
  peak_ram_mb: number | null;
  cpu_seconds: number | null;
  cpu_percent: number | null;
  gpu_percent: number | null;
  peak_vram_mb: number | null;
  vram_source: "process" | "device" | null;
  samples: Sample[] | null;
  output_bytes: number | null;
  output_chars: number | null;
  table_count: number | null;
  accuracy: number | null;
  accuracy_detail: Record<string, number | string> | null;
  artifacts: Artifact[] | null;
  warnings: string[] | null;
  error: string | null;
}

export interface Run {
  id: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  mode: Mode;
  pages: number[];
  options: { dpi: number; image_format: string };
  document_type: string;
  hardware: Hardware | null;
  error: string | null;
  queue_position: number | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  document: PdfDocument;
  results: Result[];
  winners: { fastest?: string; lowest_memory?: string; most_accurate?: string };
  accuracy_note: string | null;
}

export interface PageSelection {
  kind: "all" | "first" | "range";
  first?: number;
  ranges?: string;
}

export interface Estimate {
  models: Record<string, number | null>;
  total_seconds: number | null;
  complete: boolean;
}

export interface ModelStats {
  model: string;
  name: string;
  runs: number;
  completed: number;
  failed: number;
  success_rate: number;
  seconds_per_page: number | null;
  load_seconds: number | null;
  peak_ram_mb: number | null;
  cpu_percent: number | null;
  gpu_percent: number | null;
  peak_vram_mb: number | null;
  accuracy: number | null;
  accuracy_runs: number;
}

export interface Analytics {
  records: number;
  completed: number;
  models: ModelStats[];
  categories: {
    category: string;
    model: string;
    name: string;
    runs: number;
    seconds_per_page: number | null;
  }[];
  points: { model: string; name: string; pages: number; size_mb: number; processing_seconds: number }[];
}

export interface FilterOptions {
  models: { id: string; name: string }[];
  categories: string[];
  document_types: string[];
  modes: Mode[];
  hardware: string[];
}
