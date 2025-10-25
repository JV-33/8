"""Risk controls for arbitrage trading."""
from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Deque, Iterable

import structlog

from app.core.events import RiskEvent
from app.core.metrics import metrics_registry

logger = structlog.get_logger(__name__)


@dataclass
class Exposure:
    symbol: str
    notional: float
    opened_at: datetime


class RiskLimits:
    def __init__(
        self,
        max_notional: float,
        max_daily_loss: float,
        max_open_seconds: int,
    ) -> None:
        self.max_notional = max_notional
        self.max_daily_loss = max_daily_loss
        self.max_open_seconds = max_open_seconds
        self._daily_loss = 0.0
        self._pnl_total = 0.0
        self._open_positions: Deque[Exposure] = deque()
        self._event_queue: asyncio.Queue[RiskEvent] = asyncio.Queue()

    async def check_notional(self, notional: float) -> bool:
        if notional > self.max_notional:
            await self._event_queue.put(
                RiskEvent(
                    message=f"Notional {notional} exceeds limit {self.max_notional}",
                    timestamp=datetime.utcnow(),
                )
            )
            return False
        return True

    async def register_fill(self, pnl: float, exposure: Exposure) -> None:
        self._daily_loss += min(0.0, pnl)
        self._pnl_total += pnl
        self._open_positions.append(exposure)
        metrics_registry.pnl.set(self._pnl_total)
        await self._event_queue.put(
            RiskEvent(
                message=f"Exposure opened {exposure.symbol} notional={exposure.notional}",
                timestamp=exposure.opened_at,
            )
        )

    async def release_exposure(self, symbol: str) -> None:
        self._open_positions = deque([e for e in self._open_positions if e.symbol != symbol])
        await self._event_queue.put(
            RiskEvent(message=f"Exposure released {symbol}", timestamp=datetime.utcnow())
        )

    async def evaluate(self) -> bool:
        now = datetime.utcnow()
        if self._daily_loss <= -abs(self.max_daily_loss):
            await self._event_queue.put(
                RiskEvent(message="Daily loss exceeded", timestamp=now)
            )
            return False
        if self._open_positions and self.max_open_seconds:
            oldest = self._open_positions[0]
            elapsed = (now - oldest.opened_at).total_seconds()
            metrics_registry.exposure_time.observe(elapsed)
            if elapsed > self.max_open_seconds:
                self._open_positions.popleft()
                await self._event_queue.put(
                    RiskEvent(
                        message=f"Exposure timeout {oldest.symbol}",
                        timestamp=now,
                    )
                )
                return False
        return True

    async def iter_events(self) -> Iterable[RiskEvent]:  # pragma: no cover - helper for consumers
        while not self._event_queue.empty():
            yield await self._event_queue.get()

