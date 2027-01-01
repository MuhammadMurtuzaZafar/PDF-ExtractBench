"""Request and response shapes. frontend/lib/types.ts mirrors these."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Mode = Literal["text", "markdown", "json", "tables", "images", "ocr", "structured"]


class DocumentOut(BaseModel):
    id: str
    filename: str
    size_bytes: int
    page_count: int
    category: str
    info: dict
    reference_kind: str | None
    files_deleted: bool
    created_at: datetime
    expires_at: datetime


class DocumentCreated(DocumentOut):
    delete_token: str  # returned once, only to the uploader


class PageSelection(BaseModel):
    kind: Literal["all", "first", "range"] = "all"
    first: int | None = None
    ranges: str = Field("", max_length=500)


class RunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(max_length=32)
    mode: Mode
    models: list[str] = Field(min_length=1, max_length=50)
    pages: PageSelection = PageSelection()
    dpi: int = Field(150, ge=36)
    image_format: Literal["png", "jpeg"] = "png"
    document_type: str = Field("unspecified", max_length=32)


class EstimateIn(BaseModel):
    mode: Mode
    models: list[str] = Field(max_length=50)
    page_count: int = Field(ge=1, le=100000)


class ResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    model_id: str
    model_name: str
    status: str
    phase: str | None
    pages_done: int
    model_version: str | None
    device: str | None
    load_seconds: float | None
    preprocess_seconds: float | None
    extract_seconds: float | None
    processing_seconds: float | None
    total_seconds: float | None
    seconds_per_page: float | None
    peak_ram_mb: float | None
    cpu_seconds: float | None
    cpu_percent: float | None
    gpu_percent: float | None
    peak_vram_mb: float | None
    vram_source: str | None
    samples: list | None
    output_bytes: int | None
    output_chars: int | None
    table_count: int | None
    accuracy: float | None
    accuracy_detail: dict | None
    artifacts: list | None
    warnings: list | None
    error: str | None


class RunOut(BaseModel):
    id: str
    status: str
    mode: str
    pages: list[int]
    options: dict
    document_type: str
    hardware: dict | None
    error: str | None
    queue_position: int | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    document: DocumentOut
    results: list[ResultOut]
    winners: dict[str, str]
    accuracy_note: str | None
