"""Async REST client with rate limiting."""
from __future__ import annotations

import asyncio
import time
from typing import Any, Optional

import httpx
import structlog

logger = structlog.get_logger(__name__)


class TokenBucket:
    def __init__(self, rate: int, per_seconds: float) -> None:
        self.rate = rate
        self.per_seconds = per_seconds
        self._tokens = rate
        self._updated_at = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            await self._refill()
            while self._tokens <= 0:
                await asyncio.sleep(0.001)
                await self._refill()
            self._tokens -= 1

    async def _refill(self) -> None:
        now = time.monotonic()
        delta = now - self._updated_at
        if delta <= 0:
            return
        tokens = delta * (self.rate / self.per_seconds)
        self._tokens = min(self.rate, self._tokens + tokens)
        self._updated_at = now


class RestClient:
    def __init__(
        self,
        base_url: str,
        timeout: float = 5.0,
        rate_limit: Optional[tuple[int, float]] = None,
        headers: Optional[dict[str, str]] = None,
    ) -> None:
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout)
        self._bucket = TokenBucket(*rate_limit) if rate_limit else None
        self._headers = headers or {}

    async def _request(self, method: str, url: str, **kwargs: Any) -> Any:
        if self._bucket:
            await self._bucket.acquire()
        headers = {**self._headers, **kwargs.pop("headers", {})}
        response = await self._client.request(method, url, headers=headers, **kwargs)
        response.raise_for_status()
        return response.json()

    async def get(self, url: str) -> Any:
        return await self._request("GET", url)

    async def post(self, url: str, json: Any) -> Any:
        return await self._request("POST", url, json=json)

    async def delete(self, url: str) -> Any:
        return await self._request("DELETE", url)

    async def close(self) -> None:
        await self._client.aclose()

