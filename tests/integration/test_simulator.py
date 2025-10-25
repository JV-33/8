import pytest

from app.config.settings import AppConfig
from app.simulator.fake_broker import FakeBrokerFactory

CONFIG = AppConfig.model_validate(
    {
        "brokers": [
            {"name": "sim_a", "type": "rest", "base_url": "http://localhost"},
            {"name": "sim_b", "type": "rest", "base_url": "http://localhost"},
        ],
        "instruments": [
            {"symbol": "EURUSD", "min_edge_bps": 1.0, "slip_buffer_bps": 0.5},
        ],
    }
)


@pytest.mark.asyncio
async def test_simulator_emits_ticks():
    network = FakeBrokerFactory().create_network(CONFIG)
    ticks = []
    async for tick in network.iter_ticks():
        ticks.append(tick)
        if len(ticks) >= 5:
            break
    assert len(ticks) == 5

