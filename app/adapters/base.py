"""Broker adapter base interfaces."""
from __future__ import annotations

import abc
from typing import Iterable, List, Mapping, Optional

from app.core.models import Balance, OrderBook, OrderRequest, OrderResult, TradeFee


class BrokerCapabilityError(RuntimeError):
    """Raised when attempting to trade on a read-only broker."""


class BrokerAdapter(abc.ABC):
    """Common adapter interface for broker connectivity."""

    name: str
    trading_enabled: bool

    def __init__(self, name: str, trading_enabled: bool = True) -> None:
        self.name = name
        self.trading_enabled = trading_enabled

    async def connect(self) -> None:
        """Establish connectivity to the broker."""

    @abc.abstractmethod
    async def subscribe_quotes(self, symbols: Iterable[str]) -> None:
        """Subscribe to quote updates for the provided symbols."""

    @abc.abstractmethod
    async def get_orderbook(self, symbol: str) -> OrderBook:
        """Retrieve the latest orderbook for a symbol."""

    @abc.abstractmethod
    async def get_balance(self) -> Mapping[str, Balance]:
        """Return account balances by currency."""

    @abc.abstractmethod
    async def place_order(self, request: OrderRequest) -> OrderResult:
        """Place an order according to the provided request."""

    @abc.abstractmethod
    async def cancel_order(self, order_id: str) -> None:
        """Cancel an order previously submitted."""

    @abc.abstractmethod
    async def get_fees(self, symbol: str) -> TradeFee:
        """Retrieve trading fees for a symbol."""

    async def ensure_trading_enabled(self) -> None:
        if not self.trading_enabled:
            raise BrokerCapabilityError(
                f"Broker {self.name} is read-only per Terms of Service; trading is disabled."
            )

    async def supports_symbols(self) -> Optional[List[str]]:  # pragma: no cover - optional override
        """Return supported symbols if the broker exposes them."""
        return None
