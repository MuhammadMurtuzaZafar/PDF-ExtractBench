"""Every limit and switch lives here and is set through environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Infrastructure
    database_url: str = "sqlite:///./data/pdfbench.db"
    redis_url: str = "redis://localhost:6379/0"
    queue_backend: str = Field("celery", pattern="^(celery|local)$")
    cors_origins: str = "http://localhost:3000"
    cors_origin_regex: str = ""  # e.g. https://my-app-.*\.vercel\.app for preview deployments
    trusted_proxy_hops: int = 0  # how many reverse proxies append to X-Forwarded-For
    client_hash_secret: str = ""  # keys the hash of client IPs; random per process when empty

    # Storage
    storage_backend: str = Field("local", pattern="^(local|s3)$")
    storage_dir: Path = Path("./data/storage")
    s3_bucket: str = ""
    s3_prefix: str = ""
    s3_endpoint_url: str = ""
    s3_region: str = ""

    # Limits
    max_pages: int = Field(20, ge=1)  # pages one benchmark may process
    max_document_pages: int = Field(1000, ge=1)  # pages an uploaded file may have in total
    max_file_size_mb: int = Field(25, ge=1)
    max_models_per_run: int = Field(6, ge=1)
    max_queued_runs: int = Field(20, ge=1)
    max_active_runs_per_client: int = Field(2, ge=1)
    max_image_dpi: int = Field(300, ge=36)
    upload_rate_per_hour: int = Field(30, ge=1)
    run_rate_per_hour: int = Field(30, ge=1)
    retention_hours: int = Field(24, ge=1)
    cleanup_interval_minutes: int = Field(15, ge=1)
    queue_timeout_minutes: int = Field(360, ge=1)

    # Model catalogue: empty means every model in shared/models.json
    enabled_models: str = ""
    models_file: Path = REPO_ROOT / "shared" / "models.json"

    # Worker
    worker_name: str = "default"
    model_envs_dir: Path = Path("./.venvs")
    model_cache_dir: Path = Path("./data/models")
    model_timeout_seconds: int = Field(600, ge=1)
    model_max_ram_mb: int = Field(0, ge=0)  # 0 = no limit
    model_max_output_mb: int = Field(500, ge=1)
    model_cpu_threads: int = Field(0, ge=0)  # 0 = let each library decide
    benchmark_device: str = Field("auto", pattern="^(auto|cpu|gpu)$")

    @property
    def max_file_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
