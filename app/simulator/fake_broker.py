"""Simulator for fake broker quotes."""
from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass
from typing import AsyncIterator, Iterable, List

import structlog

from app.config.settings import AppConfig
from app.core.models import QuoteTick

logger = structlog.get_logger(__name__)


@dataclass
class SimulatedBroker:
    name: str
    latency_ms: float
    spread_bps: float


class FakeBrokerNetwork:
    def __init__(self, brokers: List[SimulatedBroker], symbols: Iterable[str]) -> None:
        self._brokers = brokers
        self._symbols = list(symbols)

    async def iter_ticks(self) -> AsyncIterator[QuoteTick]:
        while True:
            await asyncio.sleep(0.05)
            for broker in self._brokers:
                symbol = random.choice(self._symbols)
                mid = 1.0 + random.uniform(-0.0005, 0.0005)
                spread = mid * (broker.spread_bps / 10_000)
                bid = mid - spread / 2
                ask = mid + spread / 2
                tick = QuoteTick(
                    broker=broker.name,
                    symbol=symbol,
                    timestamp_ns=time.time_ns(),
                    bid=bid,
                    ask=ask,
                    spread=spread,
                )
                yield tick


class FakeBrokerFactory:
    def create_network(self, settings: AppConfig) -> FakeBrokerNetwork:
        brokers = [
            SimulatedBroker(name=cfg.name, latency_ms=30.0, spread_bps=0.2)
            for cfg in settings.brokers
        ]
        symbols = [inst.symbol for inst in settings.instruments]
        return FakeBrokerNetwork(brokers, symbols)

