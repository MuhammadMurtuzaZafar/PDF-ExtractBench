"""Client identification, rate limits and the request size guard."""

import hashlib
import hmac
import logging
import secrets
import threading
import time

import redis
from fastapi import HTTPException, Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import get_settings

log = logging.getLogger("pdfbench.limits")
_fallback_secret = secrets.token_hex(16)
_memory: dict[str, int] = {}
_lock = threading.Lock()
_redis: redis.Redis | None = None


def client_hash(request: Request) -> str:
    """A keyed hash of the client address. The address itself is never stored."""
    settings = get_settings()
    address = request.client.host if request.client else "unknown"
    hops = settings.trusted_proxy_hops
    if hops:
        chain = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p]
        if len(chain) >= hops:
            address = chain[-hops]
    key = (settings.client_hash_secret or _fallback_secret).encode()
    return hmac.new(key, address.encode(), hashlib.sha256).hexdigest()


def _count(key: str) -> int:
    global _redis
    if get_settings().queue_backend == "celery":
        try:
            _redis = _redis or redis.Redis.from_url(get_settings().redis_url, socket_timeout=2)
            with _redis.pipeline() as pipe:
                pipe.incr(key)
                pipe.expire(key, 3700)
                return pipe.execute()[0]
        except redis.RedisError:
            log.warning("Redis is unavailable, counting this request in memory")
    with _lock:
        window = key.rsplit(":", 1)[1]
        for old in [k for k in _memory if not k.endswith(":" + window)]:
            del _memory[old]
        _memory[key] = _memory.get(key, 0) + 1
        return _memory[key]


def check_rate(request: Request, action: str, per_hour: int) -> None:
    window = int(time.time() // 3600)
    if _count(f"rate:{action}:{client_hash(request)}:{window}") > per_hour:
        wait = 3600 - int(time.time() % 3600)
        raise HTTPException(
            429,
            {"code": "rate_limited", "message": "Too many requests. Please try again later."},
            {"Retry-After": str(wait)},
        )


class _TooLarge(Exception):
    pass


class BodyLimitMiddleware:
    """Stops reading an oversized request as soon as it passes the limit."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        limit = get_settings().max_file_bytes + 64 * 1024
        declared = dict(scope["headers"]).get(b"content-length", b"0")
        seen = 0
        started = False

        async def counted() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    raise _TooLarge  # FastAPI may turn this into a 400, see tracked()
            return message

        async def tracked(message: Message) -> None:
            nonlocal started
            if seen > limit and not started:
                raise _TooLarge
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            if declared.isdigit() and int(declared) > limit:
                raise _TooLarge
            await self.app(scope, counted, tracked)
        except _TooLarge:
            if started:
                raise
            size = get_settings().max_file_size_mb
            body = (
                '{"detail":{"code":"file_too_large","message":'
                f'"The file is larger than the {size} MB limit."}}}}'
            ).encode()
            headers = [(b"content-type", b"application/json"), (b"connection", b"close")]
            await send({"type": "http.response.start", "status": 413, "headers": headers})
            await send({"type": "http.response.body", "body": body})
