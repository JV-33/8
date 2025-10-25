"""Application configuration."""
from __future__ import annotations

from pathlib import Path
from typing import List

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
import yaml


class BrokerConfig(BaseModel):
    name: str
    type: str = Field(description="rest|rest_ws|fix")
    base_url: str
    ws_url: str | None = None
    rate_limit: tuple[int, float] | None = None
    trading_enabled: bool = True


class InstrumentConfig(BaseModel):
    symbol: str
    min_edge_bps: float
    slip_buffer_bps: float


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="ARB_")

    brokers: List[BrokerConfig]
    instruments: List[InstrumentConfig]
    max_notional: float = 100_000
    max_daily_loss: float = 1_000
    max_open_seconds: int = 5
    max_latency_ms: float = 75
    database_url: str = "sqlite:///journal.db"

    @classmethod
    def from_yaml(cls, path: Path) -> "AppConfig":
        data = yaml.safe_load(path.read_text())
        return cls(**data)


def load_settings(config_path: str | Path) -> AppConfig:
    return AppConfig.from_yaml(Path(config_path))

