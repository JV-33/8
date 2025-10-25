"""REST-only broker adapter implementation."""
from __future__ import annotations

import asyncio
import contextlib
from typing import Iterable, Mapping

import httpx
import structlog

from app.adapters.base import BrokerAdapter
from app.core.models import Balance, OrderBook, OrderRequest, OrderResult, TradeFee
from app.infra.rest_client import RestClient

logger = structlog.get_logger(__name__)


class RestBrokerAdapter(BrokerAdapter):
    """Adapter that polls REST endpoints for quotes."""

    def __init__(self, name: str, client: RestClient, trading_enabled: bool = True) -> None:
        super().__init__(name=name, trading_enabled=trading_enabled)
        self._client = client
        self._quotes: dict[str, OrderBook] = {}
        self._poll_interval = 0.25
        self._poll_task: asyncio.Task[None] | None = None
        self._symbols: tuple[str, ...] = ()
        self._shutdown = asyncio.Event()

    async def connect(self) -> None:
        self._shutdown.clear()
        if self._symbols:
            self._poll_task = asyncio.create_task(self._poll_quotes())

    async def subscribe_quotes(self, symbols: Iterable[str]) -> None:
        self._symbols = tuple(symbols)
        if self._poll_task is None or self._poll_task.done():
            await self.connect()

    async def _poll_quotes(self) -> None:
        logger.info("rest.poll.start", broker=self.name, symbols=self._symbols)
        while not self._shutdown.is_set():
            for symbol in self._symbols:
                try:
                    data = await self._client.get(f"/quotes/{symbol}")
                    self._quotes[symbol] = OrderBook.model_validate(data)
                except httpx.HTTPError as exc:  # pragma: no cover - network failure simulated in tests
                    logger.warning("rest.poll.error", broker=self.name, symbol=symbol, error=str(exc))
            await asyncio.sleep(self._poll_interval)
        logger.info("rest.poll.stop", broker=self.name)

    async def get_orderbook(self, symbol: str) -> OrderBook:
        if symbol not in self._quotes:
            raise KeyError(f"No quotes for {symbol}")
        return self._quotes[symbol]

    async def get_balance(self) -> Mapping[str, Balance]:
        data = await self._client.get("/balance")
        return {code: Balance.model_validate(b) for code, b in data.items()}

    async def place_order(self, request: OrderRequest) -> OrderResult:
        await self.ensure_trading_enabled()
        data = await self._client.post("/orders", json=request.model_dump(mode="json"))
        return OrderResult.model_validate(data)

    async def cancel_order(self, order_id: str) -> None:
        await self._client.delete(f"/orders/{order_id}")

    async def get_fees(self, symbol: str) -> TradeFee:
        data = await self._client.get(f"/fees/{symbol}")
        return TradeFee.model_validate(data)

    async def close(self) -> None:
        self._shutdown.set()
        if self._poll_task:
            self._poll_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._poll_task

