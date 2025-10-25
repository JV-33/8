"""Arbitrage engine implementation."""
from __future__ import annotations

import asyncio
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Sequence

import structlog

from app.adapters.base import BrokerAdapter
from app.core.models import OrderRequest, OrderType, QuoteTick, Side
from app.core.risk import Exposure, RiskLimits
from app.core.metrics import metrics_registry

logger = structlog.get_logger(__name__)


@dataclass
class ArbitrageOpportunity:
    symbol: str
    buy_broker: str
    sell_broker: str
    edge_bps: float
    amount: float
    bid_price: float
    ask_price: float


class ArbitrageEngine:
    def __init__(
        self,
        brokers: Sequence[BrokerAdapter],
        risk: RiskLimits,
        min_edge_bps: float,
        slip_buffer_bps: float,
        max_latency_ms: float,
    ) -> None:
        self._brokers = {broker.name: broker for broker in brokers}
        self._risk = risk
        self._min_edge_bps = min_edge_bps
        self._slip_buffer_bps = slip_buffer_bps
        self._max_latency_ms = max_latency_ms
        self._ticks: Dict[str, Dict[str, QuoteTick]] = defaultdict(dict)
        self._lock = asyncio.Lock()

    async def on_quote(self, tick: QuoteTick) -> None:
        self._ticks[tick.symbol][tick.broker] = tick
        metrics_registry.quote_latency.observe(self._latency_ms(tick.timestamp_ns))
        await self.evaluate_symbol(tick.symbol)

    async def evaluate_symbol(self, symbol: str) -> None:
        async with self._lock:
            ticks = self._ticks.get(symbol)
            if not ticks or len(ticks) < 2:
                return
            broker_names = list(ticks.keys())
            for buy_broker in broker_names:
                for sell_broker in broker_names:
                    if buy_broker == sell_broker:
                        continue
                    opp = self._calc_opportunity(ticks[buy_broker], ticks[sell_broker])
                    if opp and opp.edge_bps >= self._min_edge_bps:
                        await self._execute(opp)

    def _calc_opportunity(self, buy_tick: QuoteTick, sell_tick: QuoteTick) -> ArbitrageOpportunity | None:
        costs = buy_tick.spread + sell_tick.spread + self._slip_buffer_cost(buy_tick.ask)
        edge = sell_tick.bid - buy_tick.ask - costs
        edge_bps = (edge / buy_tick.ask) * 10_000 if buy_tick.ask else 0.0
        metrics_registry.edge.observe(edge_bps)
        if edge <= 0:
            return None
        amount = max(min(buy_tick.spread, sell_tick.spread), 0.001)
        return ArbitrageOpportunity(
            symbol=buy_tick.symbol,
            buy_broker=buy_tick.broker,
            sell_broker=sell_tick.broker,
            edge_bps=edge_bps,
            amount=amount,
            bid_price=sell_tick.bid,
            ask_price=buy_tick.ask,
        )

    def _slip_buffer_cost(self, price: float) -> float:
        return price * (self._slip_buffer_bps / 10_000)

    async def _execute(self, opportunity: ArbitrageOpportunity) -> None:
        notional = opportunity.amount * opportunity.ask_price
        if not await self._risk.check_notional(notional):
            logger.warning("arb.notional.limit", opportunity=opportunity)
            metrics_registry.rejections.inc()
            return
        buy_adapter = self._brokers[opportunity.buy_broker]
        sell_adapter = self._brokers[opportunity.sell_broker]
        await asyncio.gather(
            buy_adapter.ensure_trading_enabled(), sell_adapter.ensure_trading_enabled()
        )
        buy_request = OrderRequest(
            type=OrderType.MARKET,
            side=Side.BUY,
            amount=opportunity.amount,
            symbol=opportunity.symbol,
            client_order_id=str(uuid.uuid4()),
        )
        sell_request = OrderRequest(
            type=OrderType.MARKET,
            side=Side.SELL,
            amount=opportunity.amount,
            symbol=opportunity.symbol,
            client_order_id=str(uuid.uuid4()),
        )
        start = time.perf_counter()
        buy_result = await buy_adapter.place_order(buy_request)
        latency_ms = (time.perf_counter() - start) * 1000
        if latency_ms > self._max_latency_ms:
            logger.warning("arb.latency.exceeded", latency=latency_ms)
            metrics_registry.latency_budget.observe(latency_ms)
            return
        metrics_registry.latency_budget.observe(latency_ms)
        sell_result = await sell_adapter.place_order(sell_request)
        await self._risk.register_fill(
            pnl=sell_result.avg_price - buy_result.avg_price,
            exposure=Exposure(
                symbol=opportunity.symbol,
                notional=notional,
                opened_at=datetime.utcnow(),
            ),
        )
        await self._risk.release_exposure(opportunity.symbol)
        await self._risk.evaluate()
        logger.info(
            "arb.executed",
            opportunity=opportunity,
            buy_order=buy_result.model_dump(),
            sell_order=sell_result.model_dump(),
        )
        metrics_registry.fills.inc()

    @staticmethod
    def _latency_ms(timestamp_ns: int) -> float:
        now_ns = time.time_ns()
        return max((now_ns - timestamp_ns) / 1_000_000, 0.0)

