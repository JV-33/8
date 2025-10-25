"""Domain models for the arbitrage engine."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, RootModel


class Side(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"


class OrderBookLevel(BaseModel):
    price: float
    amount: float


class OrderBook(BaseModel):
    symbol: str
    bid: OrderBookLevel
    ask: OrderBookLevel
    spread: float
    timestamp_ns: int


class QuoteTick(BaseModel):
    """Normalized tick data."""

    broker: str
    symbol: str
    timestamp_ns: int
    bid: float
    ask: float
    spread: float


class Balance(BaseModel):
    currency: str
    free: float
    locked: float = 0.0


class OrderRequest(BaseModel):
    type: OrderType
    side: Side
    amount: float
    symbol: str
    price: Optional[float] = None
    client_order_id: Optional[str] = None
    time_in_force: Literal["IOC", "FOK", "GTC"] = "IOC"


class OrderResult(BaseModel):
    order_id: str
    status: Literal["accepted", "filled", "rejected", "cancelled"]
    filled_amount: float
    avg_price: float
    fees_paid: float = 0.0
    latency_ms: float | None = None


class TradeFee(BaseModel):
    maker_bps: float
    taker_bps: float
    minimum_fee: float = 0.0


class TradeJournalEntry(BaseModel):
    trade_id: str
    broker: str
    side: Side
    symbol: str
    quantity: float
    price: float
    fees: float
    latency_ms: float
    created_at: datetime


class SequenceState(RootModel[int]):
    """Sequence number wrapper for type clarity."""

    root: int

