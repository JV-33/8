"""Placeholder FIX broker adapter."""
from __future__ import annotations

from typing import Iterable, Mapping

import structlog

from app.adapters.base import BrokerAdapter
from app.core.models import Balance, OrderBook, OrderRequest, OrderResult, TradeFee

logger = structlog.get_logger(__name__)


class FixBrokerAdapter(BrokerAdapter):
    """Simplified FIX adapter stub for integration tests."""

    def __init__(self, name: str, trading_enabled: bool = False) -> None:
        super().__init__(name=name, trading_enabled=trading_enabled)
        self._orderbooks: dict[str, OrderBook] = {}

    async def connect(self) -> None:
        logger.info("fix.connect", broker=self.name)

    async def subscribe_quotes(self, symbols: Iterable[str]) -> None:
        logger.info("fix.subscribe", broker=self.name, symbols=list(symbols))

    async def get_orderbook(self, symbol: str) -> OrderBook:
        if symbol not in self._orderbooks:
            raise KeyError(f"No FIX quotes for {symbol}")
        return self._orderbooks[symbol]

    async def get_balance(self) -> Mapping[str, Balance]:
        return {}

    async def place_order(self, request: OrderRequest) -> OrderResult:
        await self.ensure_trading_enabled()
        raise NotImplementedError("FIX trading not implemented in paper mode")

    async def cancel_order(self, order_id: str) -> None:
        raise NotImplementedError("FIX cancel not implemented in paper mode")

    async def get_fees(self, symbol: str) -> TradeFee:
        return TradeFee(maker_bps=0.0, taker_bps=0.0, minimum_fee=0.0)

