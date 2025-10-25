from datetime import datetime, timedelta

import pytest

from app.core.risk import Exposure, RiskLimits


@pytest.mark.asyncio
async def test_notional_limit_blocks_large_trade():
    limits = RiskLimits(max_notional=1_000, max_daily_loss=1_000, max_open_seconds=5)
    allowed = await limits.check_notional(2_000)
    assert not allowed


@pytest.mark.asyncio
async def test_exposure_timeout_triggers_eval():
    limits = RiskLimits(max_notional=1_000, max_daily_loss=1_000, max_open_seconds=0)
    exposure = Exposure(symbol="EURUSD", notional=100, opened_at=datetime.utcnow() - timedelta(seconds=5))
    await limits.register_fill(0.0, exposure)
    allowed = await limits.evaluate()
    assert not allowed

