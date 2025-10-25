"""Robust WebSocket client with reconnection."""
from __future__ import annotations

import asyncio
import json
import random
from typing import Any, AsyncIterator

import structlog
import websockets

from app.infra.reconnection import ExponentialBackoff

logger = structlog.get_logger(__name__)


class WebSocketClient:
    def __init__(
        self,
        url: str,
        ping_interval: float = 15.0,
        ping_timeout: float = 5.0,
    ) -> None:
        self._url = url
        self._ping_interval = ping_interval
        self._ping_timeout = ping_timeout
        self._ws: websockets.WebSocketClientProtocol | None = None
        self._lock = asyncio.Lock()
        self._backoff = ExponentialBackoff(base_delay=0.5, max_delay=10.0)
        self._connected = asyncio.Event()

    @property
    def is_connected(self) -> bool:
        return self._connected.is_set()

    async def connect(self) -> None:
        async with self._lock:
            if self._ws and not self._ws.closed:
                return
            for delay in self._backoff:
                try:
                    self._ws = await websockets.connect(self._url, ping_interval=None)
                    self._connected.set()
                    logger.info("ws.connected", url=self._url)
                    return
                except Exception as exc:  # pragma: no cover - only triggered in failure tests
                    logger.warning("ws.connect.retry", url=self._url, delay=delay, error=str(exc))
                    await asyncio.sleep(delay)
            raise ConnectionError(f"Failed to connect to {self._url}")

    async def subscribe(self, payload: dict[str, Any]) -> None:
        await self.send(payload)

    async def send(self, payload: dict[str, Any]) -> None:
        if not self._ws:
            raise RuntimeError("WebSocket is not connected")
        await self._ws.send(json.dumps(payload))

    async def iter_messages(self) -> AsyncIterator[dict[str, Any]]:
        if not self._ws:
            raise RuntimeError("WebSocket is not connected")
        try:
            async for message in self._ws:
                if isinstance(message, bytes):
                    data = json.loads(message.decode("utf-8"))
                else:
                    data = json.loads(message)
                yield data
        except websockets.ConnectionClosed:
            self._connected.clear()
            logger.warning("ws.closed", url=self._url)
            await self.connect()
            async for message in self.iter_messages():
                yield message

    async def close(self) -> None:
        if self._ws:
            await self._ws.close()
        self._connected.clear()

