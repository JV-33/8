"""Event definitions for arbitrage workflow."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.core.models import QuoteTick


@dataclass(slots=True)
class QuoteEvent:
    tick: QuoteTick
    received_at: datetime


@dataclass(slots=True)
class TradeDecisionEvent:
    symbol: str
    buy_broker: str
    sell_broker: str
    edge_bps: float
    amount: float
    timestamp: datetime


@dataclass(slots=True)
class RiskEvent:
    message: str
    timestamp: datetime

