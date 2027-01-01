from collections.abc import Iterator
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from sqlalchemy import (
    JSON,
    DateTime,
    Engine,
    ForeignKey,
    Index,
    String,
    Text,
    TypeDecorator,
    create_engine,
)
from sqlalchemy.engine import make_url
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
)

from app.config import get_settings


def utcnow() -> datetime:
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator):
    """Timezone-aware datetimes on every database, SQLite included."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTCDateTime, dict: JSON, list: JSON}


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))
    size_bytes: Mapped[int]
    page_count: Mapped[int]
    category: Mapped[str] = mapped_column(String(16))  # digital | scanned | mixed
    info: Mapped[dict]
    reference_kind: Mapped[str | None] = mapped_column(String(16))  # text | tables
    delete_token_hash: Mapped[str] = mapped_column(String(64))
    files_deleted: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)

    runs: Mapped[list["Run"]] = relationship(back_populates="document")


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), index=True)
    mode: Mapped[str] = mapped_column(String(16))
    pages: Mapped[list]
    options: Mapped[dict]
    document_type: Mapped[str] = mapped_column(String(32), default="unspecified")
    worker: Mapped[str] = mapped_column(String(64))
    hardware: Mapped[dict | None]
    hardware_label: Mapped[str | None] = mapped_column(String(200))
    cancel_requested: Mapped[bool] = mapped_column(default=False)
    error: Mapped[str | None] = mapped_column(Text)
    client_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    heartbeat_at: Mapped[datetime | None]

    document: Mapped[Document] = relationship(back_populates="runs")
    results: Mapped[list["Result"]] = relationship(
        back_populates="run", order_by="Result.position", cascade="all, delete-orphan"
    )


class Result(Base):
    __tablename__ = "results"
    __table_args__ = (Index("ix_results_model_status", "model_id", "status"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    model_id: Mapped[str] = mapped_column(String(64))
    position: Mapped[int]
    status: Mapped[str] = mapped_column(String(16))
    phase: Mapped[str | None] = mapped_column(String(16))
    pages_done: Mapped[int] = mapped_column(default=0)
    model_version: Mapped[str | None] = mapped_column(String(200))
    device: Mapped[str | None] = mapped_column(String(16))

    load_seconds: Mapped[float | None]
    preprocess_seconds: Mapped[float | None]
    extract_seconds: Mapped[float | None]
    processing_seconds: Mapped[float | None]  # preprocess + extract
    total_seconds: Mapped[float | None]  # load + preprocess + extract
    seconds_per_page: Mapped[float | None]  # processing / pages

    peak_ram_mb: Mapped[float | None]
    cpu_seconds: Mapped[float | None]
    cpu_percent: Mapped[float | None]  # 100 = one core fully busy
    gpu_percent: Mapped[float | None]
    peak_vram_mb: Mapped[float | None]
    vram_source: Mapped[str | None] = mapped_column(String(16))  # process | device
    samples: Mapped[list | None]

    output_bytes: Mapped[int | None]
    output_chars: Mapped[int | None]
    table_count: Mapped[int | None]
    accuracy: Mapped[float | None]
    accuracy_detail: Mapped[dict | None]
    artifacts: Mapped[list | None]
    warnings: Mapped[list | None]
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]

    run: Mapped[Run] = relationship(back_populates="results")


class Worker(Base):
    __tablename__ = "workers"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    hardware: Mapped[dict]
    models: Mapped[dict]  # model id -> {"ok": bool, "reason": str | None, "version": str | None}
    last_seen: Mapped[datetime]


@lru_cache
def get_engine() -> Engine:
    url = make_url(get_settings().database_url)
    if url.get_backend_name() == "sqlite":
        if url.database and url.database != ":memory:":
            Path(url.database).parent.mkdir(parents=True, exist_ok=True)
        return create_engine(url, connect_args={"timeout": 30, "check_same_thread": False})
    if url.drivername in ("postgresql", "postgres"):
        url = url.set(drivername="postgresql+psycopg")
    return create_engine(url, pool_pre_ping=True)


@lru_cache
def _factory() -> sessionmaker[Session]:
    return sessionmaker(get_engine(), expire_on_commit=False)


def new_session() -> Session:
    return _factory()()


def get_db() -> Iterator[Session]:
    with new_session() as session:
        yield session


def create_sqlite_schema() -> None:
    """SQLite is the zero-setup option, so it skips Alembic. PostgreSQL uses migrations."""
    if get_engine().dialect.name == "sqlite":
        Base.metadata.create_all(get_engine())
