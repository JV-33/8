"""Application bootstrap."""
from __future__ import annotations

import asyncio
import contextlib
import sqlite3
from pathlib import Path

import structlog
from prometheus_client import start_http_server

from app.adapters.broker_fix import FixBrokerAdapter
from app.adapters.broker_rest import RestBrokerAdapter
from app.adapters.broker_rest_ws import RestWebSocketBrokerAdapter
from app.adapters.base import BrokerAdapter
from app.config.settings import AppConfig, BrokerConfig
from app.core.arb_engine import ArbitrageEngine
from app.core.models import QuoteTick
from app.core.risk import RiskLimits
from app.infra.rest_client import RestClient
from app.infra.ws_client import WebSocketClient
from app.simulator.fake_broker import FakeBrokerFactory
from app.core.metrics import metrics_registry

logger = structlog.get_logger(__name__)


async def run_bot(settings: AppConfig, paper: bool = True) -> None:
    logger.info("bot.start", paper_mode=paper)
    start_http_server(8000, registry=metrics_registry.registry)
    adapters = await _build_adapters(settings)
    risk = RiskLimits(
        max_notional=settings.max_notional,
        max_daily_loss=settings.max_daily_loss,
        max_open_seconds=settings.max_open_seconds,
    )
    engine = ArbitrageEngine(
        brokers=adapters,
        risk=risk,
        min_edge_bps=min(i.min_edge_bps for i in settings.instruments),
        slip_buffer_bps=min(i.slip_buffer_bps for i in settings.instruments),
        max_latency_ms=settings.max_latency_ms,
    )
    journal = TradeJournal(Path(settings.database_url.split("///")[-1]))
    await journal.initialize()

    simulator = FakeBrokerFactory().create_network(settings)
    ws_adapters = [adapter for adapter in adapters if hasattr(adapter, "_ws")]

    async def quote_loop(stop_event: asyncio.Event) -> None:
        async for tick in simulator.iter_ticks():
            if stop_event.is_set():
                break
            await engine.on_quote(tick)
            await journal.record_tick(tick)

    async def risk_loop(stop_event: asyncio.Event) -> None:
        while not stop_event.is_set():
            await asyncio.sleep(1)
            if not await risk.evaluate():
                logger.error("risk.kill_switch_triggered")
                stop_event.set()
            elif ws_adapters and all(not adapter._ws.is_connected for adapter in ws_adapters):
                logger.error("ws.kill_switch", reason="all_streams_down")
                stop_event.set()

    stop_event = asyncio.Event()
    quote_task = asyncio.create_task(quote_loop(stop_event))
    risk_task = asyncio.create_task(risk_loop(stop_event))
    await risk_task
    stop_event.set()
    quote_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await quote_task


async def _build_adapters(settings: AppConfig) -> list[BrokerAdapter]:
    adapters: list[BrokerAdapter] = []
    for config in settings.brokers:
        adapters.append(await _build_adapter(config))
    return adapters


async def _build_adapter(config: BrokerConfig) -> BrokerAdapter:
    if config.type == "rest":
        client = RestClient(
            base_url=config.base_url,
            rate_limit=config.rate_limit,
        )
        adapter = RestBrokerAdapter(config.name, client, trading_enabled=config.trading_enabled)
        await adapter.connect()
        return adapter
    if config.type == "rest_ws":
        rest_client = RestClient(config.base_url, rate_limit=config.rate_limit)
        ws_client = WebSocketClient(config.ws_url or config.base_url.replace("http", "ws"))
        adapter = RestWebSocketBrokerAdapter(
            config.name,
            rest_client,
            ws_client,
            trading_enabled=config.trading_enabled,
        )
        await adapter.connect()
        return adapter
    if config.type == "fix":
        adapter = FixBrokerAdapter(config.name, trading_enabled=config.trading_enabled)
        await adapter.connect()
        return adapter
    raise ValueError(f"Unknown broker type {config.type}")


class TradeJournal:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._conn: sqlite3.Connection | None = None

    async def initialize(self) -> None:
        self._conn = sqlite3.connect(self._path)
        await asyncio.get_event_loop().run_in_executor(None, self._create_table)

    def _create_table(self) -> None:
        assert self._conn is not None
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS trades ("
            "id TEXT PRIMARY KEY, broker TEXT, side TEXT, symbol TEXT, qty REAL, price REAL,"
            " fees REAL, latency REAL, ts TEXT)"
        )
        self._conn.commit()

    async def record_tick(self, tick: QuoteTick) -> None:
        if not self._conn:
            return
        await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: self._insert_tick(tick),
        )

    def _insert_tick(self, tick: QuoteTick) -> None:
        assert self._conn is not None
        self._conn.execute(
            "INSERT OR REPLACE INTO trades(id, broker, side, symbol, qty, price, fees, latency, ts)"
            " VALUES(?,?,?,?,?,?,?,?,?)",
            (
                str(tick.timestamp_ns),
                tick.broker,
                "quote",
                tick.symbol,
                0.0,
                (tick.bid + tick.ask) / 2,
                0.0,
                0.0,
                str(tick.timestamp_ns),
            ),
        )
        self._conn.commit()

