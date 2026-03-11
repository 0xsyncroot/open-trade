# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

### Development
```bash
make setup          # First-time setup (creates .env, starts infra, applies index templates)
make dev            # Start all services with hot reload (docker compose)
make dev-detach     # Start dev services in background
make dev-infra      # Start only OpenSearch, Redis, monitoring
```

### Testing
```bash
make test           # Run all tests (engine + pipeline + frontend)
make test-engine    # Trading engine: cd trading_engine && python -m pytest --cov -v
make test-pipeline  # Data pipeline: cd data-pipeline && python -m pytest --cov -v
make test-frontend  # Frontend: cd frontend && npm test -- --passWithNoTests
make test-integration  # Integration tests (requires running infra)

# Run a single test file
cd trading_engine && python -m pytest tests/test_risk_manager.py -v
cd trading_engine && python -m pytest tests/test_risk_manager.py::test_name -v

# Test environment (single-node OpenSearch + Redis in Docker)
make test-env-up    # Start test infra
make test-env-down  # Stop test infra
```

### Linting & Formatting
```bash
make lint           # ruff check (Python) + eslint (frontend)
make fmt            # ruff format (Python)
```

### Operations
```bash
make build          # Build all Docker images
make deploy         # Production: build and start all services
make deploy-skill   # Deploy ZeroClaw skill (symlink to ~/.zeroclaw/workspace/skills/)
make health         # Health check all services
make logs           # Tail all logs (also: logs-engine, logs-pipeline, logs-frontend)
make status         # docker compose ps
make stop / restart
```

## Architecture

Three-service architecture connected via OpenSearch (data store) and Redis (cache/pubsub), all orchestrated with Docker Compose.

### Trading Engine (`trading_engine/`) — Python 3.11, FastAPI, port 8080
Core trading logic. Entry points:
- **API**: `uvicorn trading_engine.api.app:app` — REST + WebSocket server
- **CLI**: `python -m trading_engine <command>` — JSON stdout interface used by ZeroClaw AI agent

Key modules: `core/engine.py` (main engine), `core/risk_manager.py` (leverage/liquidation/circuit breaker), `core/presets.py` (Scalp/Swing/Trend/Sniper), `exchanges/binance_futures.py` (CCXT adapter), `social/` (sentiment analyzer + ZeroClaw adapter + deprecated crawlers), `cache/` (Redis price cache + pubsub), `api/routes/agent.py` (ZeroClaw agent dashboard API)

### Data Pipeline (`data-pipeline/`) — Python 3.11, port 8081
WebSocket consumer that ingests market data from exchanges, computes technical indicators (TA-Lib), stores in OpenSearch, and publishes updates via Redis pubsub. Has its own `pyproject.toml` with TA-Lib dependency.

### Frontend (`frontend/`) — Next.js 16, React 19, TypeScript, Tailwind CSS, port 3000
8 routes: `/`, `/trading`, `/portfolio`, `/pnl`, `/agent`, `/strategies`, `/alerts`, `/settings`. State management with Zustand. Charts use `lightweight-charts` v5 (use `chart.addSeries(CandlestickSeries, opts)`, not the deprecated `chart.addCandlestickSeries()`).

### Infrastructure
- **OpenSearch 2.17**: 2-node cluster (port 9200), stores trades/orderbooks/klines/tickers/indicators
- **Redis 7**: Cache + pubsub (port 6379), channels prefixed `ot:` (e.g., `ot:market_data`, `ot:trade_signals`, `ot:agent_activity`)
- **Monitoring**: Prometheus (9090) + Grafana (3001) + Node Exporter

## API Conventions
- Base path: `/v1` (not `/api`)
- Response fields use **camelCase** (orderId, lastPrice, filledQuantity)
- WebSocket: `ws://localhost:8080/ws?token=<jwt>`, channels like `ticker:BTCUSDT`, `kline:BTCUSDT:1m`
- Auth: JWT HS256, Bearer token in Authorization header
- Error format: `{ error, detail, code, timestamp }`
- Paginated responses: `{ items: [...], total, limit, offset }`

## Code Style
- **Python**: ruff, target py311, line-length 100, rules: E/F/W/I/N/UP/B/A/SIM
- **TypeScript**: ESLint with next/core-web-vitals + TypeScript strict mode
- **Async**: pytest asyncio_mode=auto — async test functions work without decorators
- Use `python3` (not `python`) on this system; pip requires `--break-system-packages`

## ZeroClaw Integration
The trading engine doubles as a ZeroClaw AI agent skill. The CLI (`trading_engine/cli.py`) exposes 13 subcommands that output JSON to stdout.

### Skill Configuration (version-controlled)
- **Source**: `zeroclaw/SKILL.toml` and `zeroclaw/SKILL.md` (in this repo)
- **Deploy**: `make deploy-skill` — creates symlinks to `~/.zeroclaw/workspace/skills/open-trade/`
- **Config template**: `zeroclaw/config.toml`
- **14 tools**: 13 original + `ot_ingest_sentiment` (ZeroClaw native tool integration)

### Sentiment Pipeline
- **Preferred**: ZeroClaw uses native tools (`web_search`, `web_fetch`, `http_request`) to gather data, then feeds text into `ot_ingest_sentiment` for scoring
- **Fallback**: `ot_sentiment` uses built-in crawlers (deprecated, kept for backward compatibility)
- **Adapter**: `trading_engine/social/zeroclaw_adapter.py` — scores pre-fetched text data
- **Aggregator**: `SentimentAggregator.aggregate_from_data()` — ZeroClaw-mode aggregation

### Agent Dashboard
- **Backend**: `GET /v1/agent/status|actions|trades|performance`, `POST /v1/agent/command`
- **Frontend**: `/agent` route — real-time agent activity feed, trade log, performance metrics
- **Logging**: CLI commands log to `ot:agent_activity` Redis channel when `ZEROCLAW_AGENT=1` env var is set
