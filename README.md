# Low-latency Forex Arbitrage Bot (Paper Mode)

This repository contains a runnable skeleton for a low-latency FX arbitrage bot capable of consuming quotes from multiple brokers, computing cross-venue edges, and executing paired trades. By default the bot runs in paper-trading mode with simulated brokers to avoid any real capital exposure.

## Features

- Unified broker adapter interface supporting REST, REST+WebSocket, and FIX placeholder transports.
- Real-time quote handling with automatic REST fallback when WebSockets disconnect.
- Dynamic edge calculations including spreads, configurable commission buffers, and slippage reserves.
- Risk controls for notional limits, daily loss caps, and exposure duration.
- Prometheus metrics covering latency, edge distribution, fills, rejects, and exposure.
- Local SQLite journal that records ticks/fills.
- Configurable via YAML and environment variables using `pydantic-settings`.
- Async REST requests powered by `httpx`, WebSocket client with exponential backoff, JSON logging via `structlog`.
- Test suite with unit, integration, and property-based tests using `pytest` and `hypothesis`.
- Dockerfile and docker-compose for containerized execution, including simulator services with health checks.

## Project Structure

```
app/
  adapters/       # Broker adapter implementations
  core/           # Domain models, arbitrage engine, risk controls, metrics
  infra/          # REST/WS clients, reconnection utilities
  config/         # Settings loader and symbol map
  simulator/      # Simulated broker quote network
  cli.py          # Command-line entry point
  main.py         # Application bootstrap
config.example.yaml  # Sample configuration
```

## Getting Started

### Requirements

- Python 3.11
- Poetry 1.5+

### Installation

```bash
poetry install
```

### Configuration

1. Copy `config.example.yaml` to `config.yaml` and update broker endpoints, credentials, and thresholds.
2. Create an `.env` file with sensitive values (API keys, latency budgets). Example:

```
ARB_MAX_NOTIONAL=100000
ARB_MAX_DAILY_LOSS=2000
```

### Running the Simulator and Bot

The repository includes a simulator that produces quotes with configurable micro-dislocations.

```bash
poetry run python -m app.cli --config config.yaml --paper
```

The CLI installs `uvloop`, loads the YAML configuration, and starts the arbitrage engine in paper mode.

#### Īsais „quickstart“ latviski

1. Klonē šo repozitoriju savā datorā (`git clone ...`).
2. Palaid `poetry install`, lai uzstādītu visas Python atkarības.
3. Nokopē `config.example.yaml` uz `config.yaml` un aizpildi ar savu brokeru informāciju.
4. Izveido `.env` failu, izmantojot `.env.example` paraugu, un ievadi API atslēgas/limitus.
5. Startē papīra tirdzniecības režīmu:
   ```bash
   poetry run python -m app.cli --config config.yaml --paper
   ```
6. Ja vēlies palaist konteineros, izmanto `docker-compose up --build` (skat. nākamo sadaļu).

> **Kur glabājas kods?** Viss projekta kods atrodas lokāli tavā darba katalogā pēc klonēšanas. Vari to tur modificēt vai augšupielādēt savā GitHub repozitorijā, ja nepieciešams.

### Docker

Build and run the stack with simulated brokers:

```bash
docker-compose up --build
```

The compose file exposes Prometheus metrics at `http://localhost:8000/metrics` and ensures all services pass health checks before starting the bot.

### Testing

```bash
poetry run pytest
```

This executes unit tests, integration tests with the simulator, and property-based checks.

## Safety & Compliance

- **API Keys**: Load via `.env` or Docker secrets only. Never commit credentials.
- **Terms of Service**: Some brokers forbid latency arbitrage. Set `trading_enabled: false` for read-only brokers.
- **Risk**: Paper trading is enabled by default. Adjust settings cautiously when connecting to real brokers.

## Verifying Broker APIs

Before onboarding a broker:

1. Search the official documentation for REST, WebSocket, or FIX APIs.
2. Confirm authentication scheme, rate limits, and support for IOC/FOK order types.
3. Review ToS for references to arbitrage restrictions.
4. Use demo credentials to test WebSocket ping-pong latency and REST round-trip timings.
5. Avoid brokers lacking testnets, clear rate limits, or with broad “at our discretion” clauses.

## Quick Manual Checks

1. **WebSocket Quotes**
   ```bash
   wscat -c wss://api.broker.example/ws
   ```
2. **REST Latency**
   ```bash
   time curl -s -H "Authorization: Bearer $API_KEY" \
     "https://api.broker.example/v1/quotes?symbol=EURUSD" | jq .
   ```
3. **Orderbook Depth**: Ensure L1/L2 data and sequence numbers are present.

## Legal Disclaimer

This software is provided for educational purposes. Trading foreign exchange carries significant risk, and latency arbitrage strategies may be restricted or result in trade reversals. Always consult legal counsel and broker agreements before deploying automated trading systems.

