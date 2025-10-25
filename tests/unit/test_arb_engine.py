import pytest

from app.core.arb_engine import ArbitrageEngine
from app.core.models import QuoteTick
from app.core.risk import RiskLimits


class DummyResult:
    def __init__(self, avg_price: float) -> None:
        self.avg_price = avg_price

    def model_dump(self):  # pragma: no cover - simple stub
        return {}


class DummyBroker:
    def __init__(self, name: str) -> None:
        self.name = name
        self.trading_enabled = True
        self.placed = []

    async def ensure_trading_enabled(self) -> None:
        if not self.trading_enabled:
            raise RuntimeError("disabled")

    async def place_order(self, request):
        self.placed.append(request)
        return DummyResult(avg_price=1.0)


@pytest.mark.asyncio
async def test_opportunity_executes_when_edge_positive():
    broker_a = DummyBroker("A")
    broker_b = DummyBroker("B")
    engine = ArbitrageEngine(
        brokers=[broker_a, broker_b],
        risk=RiskLimits(1_000_000, 10_000, 10),
        min_edge_bps=0.1,
        slip_buffer_bps=0.0,
        max_latency_ms=1_000,
    )
    tick_a = QuoteTick(broker="A", symbol="EURUSD", timestamp_ns=0, bid=1.0, ask=1.0, spread=0.0001)
    tick_b = QuoteTick(broker="B", symbol="EURUSD", timestamp_ns=0, bid=1.002, ask=1.001, spread=0.0001)
    await engine.on_quote(tick_a)
    await engine.on_quote(tick_b)
    assert broker_a.placed and broker_b.placed

