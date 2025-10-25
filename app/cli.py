"""Command line interface for the arbitrage bot."""
from __future__ import annotations

import argparse
import asyncio

import uvloop

from app.config.settings import load_settings
from app.main import run_bot


async def _async_main(args: argparse.Namespace) -> None:
    settings = load_settings(args.config)
    await run_bot(settings, paper=args.paper)


def main() -> None:
    parser = argparse.ArgumentParser(description="Low-latency FX arbitrage bot")
    parser.add_argument("--config", required=True, help="Path to YAML configuration")
    parser.add_argument("--paper", action="store_true", help="Enable paper trading mode")
    args = parser.parse_args()
    uvloop.install()
    asyncio.run(_async_main(args))


if __name__ == "__main__":  # pragma: no cover
    main()

