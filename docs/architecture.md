# Open Trade - System Architecture

## 1. Overview

Open Trade is a crypto auto-trading platform built on an event-driven microservices architecture. The system ingests real-time market data from cryptocurrency exchanges, processes it through a data pipeline with technical indicator computation, stores it in OpenSearch for analytics, and executes automated trading strategies with risk management.

### Technology Stack

| Layer              | Technology                                      |
|--------------------|--------------------------------------------------|
| Trading Engine     | Python 3.11+, ccxt, pydantic, asyncio            |
| Data Pipeline      | Python 3.11+, websockets, opensearch-py, pandas  |
| Frontend Dashboard | Next.js 15, TypeScript, Tailwind CSS, Recharts    |
| Data Store         | OpenSearch 2.17 (2-node cluster)                 |
| Cache / Pub-Sub    | Redis 7 (LRU, append-only)                       |
| Security Vault     | Node.js, AES-256-GCM, PBKDF2                    |
| Monitoring         | Prometheus + Grafana + Node Exporter              |
| Infrastructure     | Docker Compose, GitHub Actions CI/CD              |

---

## 2. High-Level Architecture

```
                          +--------------------+
                          |   Frontend (3000)  |
                          |   Next.js / React  |
                          +--------+-----------+
                                   |
                          REST API + WebSocket
                                   |
                          +--------v-----------+
                          | Trading Engine (8080)|
                          |  Order Management   |
                          |  Strategy Execution |
                          |  Risk Management    |
                          +--+------+------+---+
                             |      |      |
                    +--------+  +---+---+  +--------+
                    |           |       |           |
             +------v---+  +---v----+  +---v------+ |
             |  Redis   |  |OpenSearch|  |Exchange  | |
             |  (6379)  |  | Cluster |  |  APIs    | |
             | Cache/   |  | (9200)  |  | (ccxt)   | |
             | Pub-Sub  |  +---------+  +----------+ |
             +------+---+      ^                     |
                    |           |                     |
             +------v-----------+---------------------+
             |    Data Pipeline (8081)                 |
             |    WebSocket Ingest -> Transform ->     |
             |    Technical Indicators -> OpenSearch    |
             +------------------+----------------------+
                                |
                     +----------v-----------+
                     | Monitoring Stack     |
                     | Prometheus (9090)    |
                     | Grafana (3001)       |
                     | Node Exporter (9100) |
                     +----------------------+
```

---

## 3. Component Architecture

### 3.1 Trading Engine (`trading_engine/`)

The core trading engine is a Python application responsible for order lifecycle management and strategy execution.

**Sub-modules:**

| Module        | Responsibility                                          |
|---------------|--------------------------------------------------------|
| `core/`       | Order manager, position tracker, portfolio state       |
| `exchanges/`  | Exchange adapters via ccxt (Binance, etc.)              |
| `strategies/` | Pluggable trading strategy implementations              |
| `signals/`    | Signal generation from technical indicators             |
| `backtesting/`| Historical strategy backtesting framework               |
| `utils/`      | Shared utilities, logging, error handling               |

**Key Design Decisions:**
- Uses `ccxt` library for unified exchange API access across 100+ exchanges
- Pydantic models for configuration validation (`ExchangeConfig`, `TradingConfig`)
- Paper trading mode enabled by default (`enable_paper_trading: True`)
- Risk controls: max 10 open orders, 2% risk per trade, 0.5% max slippage
- Async-first design using `asyncio` and `aiohttp`

**Configuration (`config/settings.py`):**
- `ExchangeConfig`: API credentials, testnet mode, rate limits
- `TradingConfig`: Order sizing, slippage tolerance, risk parameters
- `OpenSearchConfig`: Connection settings, index prefix
- All settings loaded from environment variables via `pydantic-settings`

### 3.2 Market Data Pipeline (`data-pipeline/`)

Real-time market data ingestion and processing pipeline.

**Data Flow:**

```
Binance WebSocket (wss://stream.binance.com:9443/ws)
        |
        v
  WebSocket Consumer (reconnect logic, ping/pong)
        |
        v
  Message Parser -> Pydantic Models
        |
        +---> Trade events
        +---> OrderBook updates
        +---> Kline / Candlestick data
        +---> Ticker updates
        |
        v
  Batch Aggregator (batch_size=100, flush_interval=1s)
        |
        v
  Technical Indicator Engine
        |  SMA(7,25,99), EMA(12,26), RSI(14)
        |  MACD, Bollinger Bands, ATR(14)
        |  OBV, VWAP
        |
        v
  OpenSearch Bulk Indexer
        |
        +---> open-trade-trades-{date}
        +---> open-trade-orderbook-{date}
        +---> open-trade-klines-{interval}
        +---> open-trade-tickers-{date}
        +---> open-trade-indicators-{interval}
```

**Market Data Models (`data-pipeline/src/models/market_data.py`):**
- `Trade`: Individual trade events with price, quantity, side
- `OrderBookUpdate`: Order book depth with bid/ask spread calculation
- `Kline`: OHLCV candlestick data
- `TickerUpdate`: 24h rolling statistics
- `AggregatedKline`: Klines enriched with 15 technical indicators

**Configuration:**
- Default symbols: BTC, ETH, BNB, SOL, XRP, ADA, DOGE, AVAX, DOT, LINK (all /USDT)
- Aggregation intervals: 1m, 5m, 15m, 1h, 4h, 1d
- WebSocket reconnect: max 10 attempts, 5s delay, 20s ping interval

### 3.3 OpenSearch Integration

Two-node OpenSearch 2.17 cluster for data storage and analytics.

**Cluster Configuration:**
- 2 nodes (`opensearch-node1`, `opensearch-node2`) for high availability
- 512MB JVM heap per node
- Memory lock enabled for performance
- OpenSearch Dashboards on port 5601 for visualization

**Index Strategy:**
- Time-based indices with `open-trade-` prefix
- Data streams for append-only time-series data (trades, tickers)
- Separate indices per aggregation interval for klines
- ISM policies for automatic index rollover and retention

**Use Cases:**
1. **Real-time analytics**: Aggregation queries for price movement analysis
2. **Historical data**: Backtesting strategies against stored market data
3. **Anomaly detection**: Unusual volume or price spike alerts
4. **Dashboard visualizations**: Via OpenSearch Dashboards (port 5601)

### 3.4 Frontend Dashboard (`frontend/`)

Next.js 15 application with TypeScript and Tailwind CSS.

**Planned Features:**
- Real-time price charts with technical indicator overlays
- Order book visualization
- Portfolio and P&L tracking
- Active orders and trade history
- Strategy configuration and management
- WebSocket-based live data updates (`ws://trading-engine:8080/ws`)

**Architecture:**
- Server-side rendering for initial page loads
- WebSocket connection for real-time data streaming
- REST API calls to Trading Engine for order management
- Responsive design with dark mode support

### 3.5 Security Layer (`security/`)

**API Key Vault (`security/vault/`):**
- AES-256-GCM encryption for exchange API keys at rest
- PBKDF2 key derivation (100,000 iterations, SHA-512) from master key
- Key rotation support: re-encrypt all payloads with new master key
- Permission validation (read, trade, withdraw) with expiry checking

**Authentication Middleware (`security/middleware/`):**
- JWT-based authentication (HS256, 15min access / 7d refresh tokens)
- Role-based authorization
- Rate limiting (100 req/min per window)
- CORS configuration

**Wallet Security (`security/vault/wallet-security.ts`):**
- Hot wallet balance limits ($10,000 max)
- Cold wallet transfer thresholds ($5,000)
- Separate encryption key for wallet data

### 3.6 Monitoring Stack

**Prometheus (port 9090):**
- Scrapes metrics from all services
- 15-day retention
- Alert rules for critical conditions
- Web lifecycle API enabled for hot reloads

**Grafana (port 3001):**
- Pre-provisioned dashboards and data sources
- Trading performance metrics
- System health monitoring
- No public sign-up (admin-only)

**Node Exporter (port 9100):**
- Host-level CPU, memory, disk, network metrics

### 3.7 Cache & Message Layer (Redis)

Redis 7 Alpine serves dual purpose:

1. **Cache**: LRU eviction with 256MB limit for:
   - Recent market data snapshots
   - Computed indicator values
   - Session data

2. **Pub/Sub**: Event distribution between services:
   - Market data events (pipeline -> engine)
   - Trade execution signals (engine -> frontend)
   - System alerts

---

## 4. Data Flow Architecture

### 4.1 Market Data Ingestion Flow

```
Exchange WebSocket -> Data Pipeline -> [Batch + Transform] -> OpenSearch
                                    -> Redis (latest prices)
                                    -> Trading Engine (via Redis Pub/Sub)
```

### 4.2 Trade Execution Flow

```
Strategy Signal -> Risk Check -> Order Validation -> Exchange API
                                                  -> OpenSearch (audit log)
                                                  -> Redis (position update)
                                                  -> Frontend (WebSocket push)
```

### 4.3 Analytics Query Flow

```
Frontend/Dashboard -> Trading Engine API -> OpenSearch (aggregation queries)
                                         -> Redis (cached results)
```

---

## 5. OpenSearch Index Mappings

### 5.1 Trades Index

```json
{
  "mappings": {
    "properties": {
      "symbol": { "type": "keyword" },
      "trade_id": { "type": "keyword" },
      "price": { "type": "double" },
      "quantity": { "type": "double" },
      "quote_volume": { "type": "double" },
      "side": { "type": "keyword" },
      "timestamp": { "type": "date" },
      "exchange": { "type": "keyword" }
    }
  }
}
```

### 5.2 Aggregated Klines Index

```json
{
  "mappings": {
    "properties": {
      "symbol": { "type": "keyword" },
      "interval": { "type": "keyword" },
      "open_time": { "type": "date" },
      "close_time": { "type": "date" },
      "open": { "type": "double" },
      "high": { "type": "double" },
      "low": { "type": "double" },
      "close": { "type": "double" },
      "volume": { "type": "double" },
      "quote_volume": { "type": "double" },
      "trades_count": { "type": "integer" },
      "sma_7": { "type": "double" },
      "sma_25": { "type": "double" },
      "sma_99": { "type": "double" },
      "ema_12": { "type": "double" },
      "ema_26": { "type": "double" },
      "rsi_14": { "type": "double" },
      "macd": { "type": "double" },
      "macd_signal": { "type": "double" },
      "macd_histogram": { "type": "double" },
      "bollinger_upper": { "type": "double" },
      "bollinger_middle": { "type": "double" },
      "bollinger_lower": { "type": "double" },
      "atr_14": { "type": "double" },
      "obv": { "type": "double" },
      "vwap": { "type": "double" },
      "exchange": { "type": "keyword" }
    }
  }
}
```

---

## 6. Network & Port Mapping

| Service              | Container Name         | Port(s)      |
|----------------------|------------------------|-------------- |
| Trading Engine       | ot-trading-engine      | 8080          |
| Data Pipeline        | ot-data-pipeline       | 8081          |
| Frontend             | ot-frontend            | 3000          |
| OpenSearch Node 1    | ot-opensearch-node1    | 9200, 9600    |
| OpenSearch Node 2    | ot-opensearch-node2    | (internal)    |
| OpenSearch Dashboards| ot-opensearch-dashboards| 5601         |
| Redis                | ot-redis               | 6379          |
| Prometheus           | ot-prometheus          | 9090          |
| Grafana              | ot-grafana             | 3001          |
| Node Exporter        | ot-node-exporter       | 9100          |

All services communicate on a shared Docker bridge network: `ot-network`.

---

## 7. OpenClaw / ZeroClaw Research Findings

### Context

The task referenced "OpenClaw/ZeroClaw" as potential OpenSearch forks. Research reveals these are **autonomous AI agent runtimes**, not database forks:

- **OpenClaw**: Open-source AI agent platform (186k+ GitHub stars), recently transferred to an open-source foundation. Currently has critical CVEs (RCE and auth bypass).
- **ZeroClaw**: Rust-based OpenClaw alternative with 99% smaller footprint (3.4MB binary, <5MB RAM). Built for edge deployment with strong security defaults.

### Relevance to Open Trade

These tools are **not directly relevant** to the data storage layer. The project correctly uses **OpenSearch 2.17** as its search/analytics engine. However, OpenClaw/ZeroClaw could potentially be used as:

1. **AI-powered trading assistants** - Autonomous agents that analyze market conditions
2. **Automated DevOps agents** - For infrastructure management and monitoring
3. **Strategy development copilots** - AI agents that help develop and backtest strategies

**Recommendation**: Focus on OpenSearch as the data layer. Consider ZeroClaw for future AI-assisted trading features due to its small footprint and strong security model.

---

## 8. Deployment Architecture

### Development

```bash
docker-compose up -d
```

All services start with health checks and dependency ordering:
1. Redis + OpenSearch nodes (infrastructure)
2. OpenSearch Dashboards (depends on OpenSearch)
3. Data Pipeline + Trading Engine (depends on Redis + OpenSearch)
4. Frontend (depends on Trading Engine)
5. Monitoring stack (independent)

### Production Considerations

- **Scaling**: Separate OpenSearch cluster with dedicated master/data/ingest nodes
- **High Availability**: Multiple Trading Engine replicas behind load balancer
- **Security**: TLS everywhere, secrets management (HashiCorp Vault), network segmentation
- **Data Retention**: ISM policies for automatic index rollover (daily) and deletion (90 days)
- **Backup**: OpenSearch snapshots to S3, Redis RDB/AOF backups

---

## 9. Risk Management Architecture

```
Trade Signal
    |
    v
+---+-------------------+
| Pre-Trade Risk Checks  |
| - Position size limit  |
| - Max open orders (10) |
| - Portfolio % cap (1%) |
| - Max slippage (0.5%)  |
+---+-------------------+
    |
    v
+---+-------------------+
| Real-Time Monitoring   |
| - P&L tracking        |
| - Drawdown alerts     |
| - Exposure limits     |
+---+-------------------+
    |
    v
+---+-------------------+
| Post-Trade Analysis    |
| - Trade logging to OS |
| - Performance metrics |
| - Audit trail         |
+------------------------+
```

---

## 10. Future Roadmap

1. **Multi-exchange support** - Extend beyond Binance to Coinbase, Kraken, OKX
2. **Advanced strategies** - ML-based signal generation, sentiment analysis
3. **AI Agent integration** - ZeroClaw-powered autonomous trading assistant
4. **Mobile app** - React Native companion app
5. **Social trading** - Strategy sharing and copy-trading features
6. **DEX integration** - On-chain trading via smart contract interaction
