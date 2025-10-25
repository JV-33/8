"""Broker adapter mixing REST and WebSocket streams."""
from __future__ import annotations

import asyncio
import contextlib
from typing import Iterable, Mapping

import structlog

from app.adapters.base import BrokerAdapter
from app.core.models import Balance, OrderBook, OrderRequest, OrderResult, TradeFee
from app.infra.rest_client import RestClient
from app.infra.ws_client import WebSocketClient

logger = structlog.get_logger(__name__)


class RestWebSocketBrokerAdapter(BrokerAdapter):
    """Adapter combining WS streaming and REST order management."""

    def __init__(
        self,
        name: str,
        rest_client: RestClient,
        ws_client: WebSocketClient,
        trading_enabled: bool = True,
    ) -> None:
        super().__init__(name=name, trading_enabled=trading_enabled)
        self._rest = rest_client
        self._ws = ws_client
        self._symbols: tuple[str, ...] = ()
        self._quotes: dict[str, OrderBook] = {}
        self._fallback_interval = 0.05
        self._fallback_task: asyncio.Task[None] | None = None
        self._ws_task: asyncio.Task[None] | None = None
        self._shutdown = asyncio.Event()

    async def connect(self) -> None:
        self._shutdown.clear()
        if self._symbols:
            await self._ws.connect()
            self._ws_task = asyncio.create_task(self._consume_ws())
            self._fallback_task = asyncio.create_task(self._fallback_poll())

    async def subscribe_quotes(self, symbols: Iterable[str]) -> None:
        self._symbols = tuple(symbols)
        await self._ws.subscribe({"type": "subscribe", "symbols": list(self._symbols)})
        if not self._ws_task or self._ws_task.done():
            await self.connect()

    async def _consume_ws(self) -> None:
        async for message in self._ws.iter_messages():
            event_type = message.get("type")
            if event_type == "quote":
                orderbook = OrderBook.model_validate(message["data"])
                self._quotes[orderbook.symbol] = orderbook
            elif event_type == "ping":
                await self._ws.send({"type": "pong", "ts": message.get("ts")})

    async def _fallback_poll(self) -> None:
        while not self._shutdown.is_set():
            if not self._ws.is_connected:
                for symbol in self._symbols:
                    data = await self._rest.get(f"/quotes/{symbol}")
                    self._quotes[symbol] = OrderBook.model_validate(data)
            await asyncio.sleep(self._fallback_interval)

    async def get_orderbook(self, symbol: str) -> OrderBook:
        if symbol not in self._quotes:
            raise KeyError(f"No quotes for {symbol}")
        return self._quotes[symbol]

    async def get_balance(self) -> Mapping[str, Balance]:
        data = await self._rest.get("/balance")
        return {code: Balance.model_validate(b) for code, b in data.items()}

    async def place_order(self, request: OrderRequest) -> OrderResult:
        await self.ensure_trading_enabled()
        data = await self._rest.post("/orders", json=request.model_dump(mode="json"))
        return OrderResult.model_validate(data)

    async def cancel_order(self, order_id: str) -> None:
        await self._rest.delete(f"/orders/{order_id}")

    async def get_fees(self, symbol: str) -> TradeFee:
        data = await self._rest.get(f"/fees/{symbol}")
        return TradeFee.model_validate(data)

    async def close(self) -> None:
        self._shutdown.set()
        if self._ws_task:
            self._ws_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._ws_task
        if self._fallback_task:
            self._fallback_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._fallback_task
        await self._ws.close()

