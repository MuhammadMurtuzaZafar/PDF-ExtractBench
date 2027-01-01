"""Object storage for PDFs and extraction outputs. Nothing binary goes into the database."""

import shutil
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.config import get_settings

CHUNK = 256 * 1024


class Storage(Protocol):
    def put(self, key: str, source: Path) -> None: ...
    def put_bytes(self, key: str, data: bytes) -> None: ...
    def stream(self, key: str) -> tuple[int, Iterator[bytes]]: ...
    def fetch(self, key: str, target: Path) -> None: ...
    def delete_prefix(self, prefix: str) -> None: ...
    def check(self) -> None: ...

    def read(self, key: str) -> bytes: ...


class LocalStorage:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if path == self.root or not path.is_relative_to(self.root):
            raise ValueError("Invalid storage key")
        return path

    def put(self, key: str, source: Path) -> None:
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    def put_bytes(self, key: str, data: bytes) -> None:
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def stream(self, key: str) -> tuple[int, Iterator[bytes]]:
        path = self._path(key)
        size = path.stat().st_size  # raises FileNotFoundError before the response starts

        def chunks() -> Iterator[bytes]:
            with path.open("rb") as handle:
                while chunk := handle.read(CHUNK):
                    yield chunk

        return size, chunks()

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def fetch(self, key: str, target: Path) -> None:
        shutil.copyfile(self._path(key), target)

    def delete_prefix(self, prefix: str) -> None:
        shutil.rmtree(self._path(prefix), ignore_errors=True)

    def check(self) -> None:
        if not self.root.is_dir():
            raise FileNotFoundError(self.root)


class S3Storage:
    """Any S3-compatible service: AWS S3, Cloudflare R2, MinIO and so on."""

    def __init__(self, bucket: str, prefix: str, endpoint: str, region: str):
        import boto3

        self.bucket = bucket
        self.prefix = prefix.strip("/") + "/" if prefix.strip("/") else ""
        self.client = boto3.client("s3", endpoint_url=endpoint or None, region_name=region or None)

    def put(self, key: str, source: Path) -> None:
        self.client.upload_file(str(source), self.bucket, self.prefix + key)

    def put_bytes(self, key: str, data: bytes) -> None:
        self.client.put_object(Bucket=self.bucket, Key=self.prefix + key, Body=data)

    def stream(self, key: str) -> tuple[int, Iterator[bytes]]:
        from botocore.exceptions import ClientError

        try:
            found = self.client.get_object(Bucket=self.bucket, Key=self.prefix + key)
        except ClientError as error:
            if error.response["Error"]["Code"] in ("NoSuchKey", "404"):
                raise FileNotFoundError(key) from error
            raise
        return found["ContentLength"], found["Body"].iter_chunks(CHUNK)

    def read(self, key: str) -> bytes:
        return b"".join(self.stream(key)[1])

    def fetch(self, key: str, target: Path) -> None:
        with target.open("wb") as handle:
            for chunk in self.stream(key)[1]:
                handle.write(chunk)

    def delete_prefix(self, prefix: str) -> None:
        pages = self.client.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=f"{self.prefix}{prefix}/"
        )
        for page in pages:
            keys = [{"Key": item["Key"]} for item in page.get("Contents", [])]
            if keys:
                self.client.delete_objects(Bucket=self.bucket, Delete={"Objects": keys})

    def check(self) -> None:
        self.client.head_bucket(Bucket=self.bucket)


@lru_cache
def get_storage() -> Storage:
    s = get_settings()
    if s.storage_backend == "s3":
        return S3Storage(s.s3_bucket, s.s3_prefix, s.s3_endpoint_url, s.s3_region)
    return LocalStorage(s.storage_dir)


def document_key(document_id: str) -> str:
    return f"documents/{document_id}/source.pdf"


def reference_key(document_id: str) -> str:
    return f"documents/{document_id}/reference"


def artifact_key(run_id: str, model_id: str, name: str) -> str:
    return f"runs/{run_id}/{model_id}/{name}"
