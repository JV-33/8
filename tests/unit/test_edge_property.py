from hypothesis import given, strategies as st

from app.core.arb_engine import ArbitrageEngine
from app.core.models import QuoteTick
from app.core.risk import RiskLimits


class DummyResult:
    def __init__(self, avg_price: float, amount: float) -> None:
        self.avg_price = avg_price
        self.filled_amount = amount

    def model_dump(self):  # pragma: no cover
        return {}


class NoopBroker:
    def __init__(self, name: str) -> None:
        self.name = name
        self.trading_enabled = True

    async def ensure_trading_enabled(self) -> None:
        return None

    async def place_order(self, request):
        return DummyResult(avg_price=request.price or 1.0, amount=request.amount)


@given(
    bid_a=st.floats(min_value=1.0, max_value=1.5),
    ask_a=st.floats(min_value=1.0, max_value=1.5),
    bid_b=st.floats(min_value=1.0, max_value=1.5),
    ask_b=st.floats(min_value=1.0, max_value=1.5),
)
def test_edge_non_negative_when_no_opportunity(bid_a, ask_a, bid_b, ask_b):
    engine = ArbitrageEngine(
        brokers=[NoopBroker("A"), NoopBroker("B")],
        risk=RiskLimits(1_000_000, 10_000, 10),
        min_edge_bps=10.0,
        slip_buffer_bps=0.5,
        max_latency_ms=1_000,
    )
    tick_a = QuoteTick(
        broker="A",
        symbol="EURUSD",
        timestamp_ns=0,
        bid=bid_a,
        ask=ask_a,
        spread=max(ask_a - bid_a, 0.0001),
    )
    tick_b = QuoteTick(
        broker="B",
        symbol="EURUSD",
        timestamp_ns=0,
        bid=bid_b,
        ask=ask_b,
        spread=max(ask_b - bid_b, 0.0001),
    )
    opportunity = engine._calc_opportunity(tick_a, tick_b)
    if opportunity:
        assert opportunity.edge_bps >= 0

