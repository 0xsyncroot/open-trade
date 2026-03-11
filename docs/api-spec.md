# Open Trade - API Specification

## Base URL

```
Production:  https://api.open-trade.io/v1
Development: http://localhost:8080/v1
```

## Authentication

All authenticated endpoints require a Bearer token in the `Authorization` header:

```
Authorization: Bearer <access_token>
```

Tokens are JWT (HS256) with the following claims:
- `userId`, `email`, `roles`, `permissions` (user payload)
- `iat`, `exp`, `iss` (standard claims)
- `jti` (unique token ID for revocation)

---

## 1. Authentication Endpoints

### POST /v1/auth/login

Authenticate user and receive token pair.

**Request:**
```json
{
  "email": "trader@example.com",
  "password": "..."
}
```

**Response (200):**
```json
{
  "accessToken": "eyJ...",
  "refreshToken": "eyJ...",
  "accessTokenExpiresAt": 1710000900,
  "refreshTokenExpiresAt": 1710604800,
  "user": {
    "userId": "usr_abc123",
    "email": "trader@example.com",
    "roles": ["trader"]
  }
}
```

**Errors:** `401 Invalid credentials`

### POST /v1/auth/refresh

Refresh an expired access token.

**Request:**
```json
{
  "refreshToken": "eyJ..."
}
```

**Response (200):**
```json
{
  "accessToken": "eyJ...",
  "accessTokenExpiresAt": 1710000900
}
```

**Errors:** `401 Invalid or expired refresh token`

### POST /v1/auth/logout

Revoke the current token pair.

**Headers:** `Authorization: Bearer <access_token>`

**Response (200):**
```json
{
  "message": "Tokens revoked successfully"
}
```

### GET /v1/auth/me

Get current authenticated user info.

**Headers:** `Authorization: Bearer <access_token>`

**Response (200):**
```json
{
  "userId": "usr_abc123",
  "email": "trader@example.com",
  "roles": ["trader"],
  "permissions": ["trades:create", "trades:read", "orders:create", "orders:read"]
}
```

---

## 2. Trading Endpoints

### 2.1 Orders

#### POST /v1/orders

Create a new order. **Requires:** `orders:create`

**Request:**
```json
{
  "symbol": "BTC/USDT",
  "side": "buy",
  "type": "limit",
  "quantity": 0.01,
  "price": 65000.00,
  "timeInForce": "GTC",
  "stopLoss": 63000.00,
  "takeProfit": 68000.00
}
```

| Field        | Type   | Required | Description                            |
|-------------|--------|----------|----------------------------------------|
| symbol      | string | yes      | Trading pair (e.g., "BTC/USDT")        |
| side        | string | yes      | "buy" or "sell"                        |
| type        | string | yes      | "market", "limit", "stop_limit"        |
| quantity    | number | yes      | Order quantity in base currency         |
| price       | number | no       | Limit price (required for limit orders) |
| timeInForce | string | no       | "GTC", "IOC", "FOK" (default: "GTC")  |
| stopLoss    | number | no       | Stop-loss price                        |
| takeProfit  | number | no       | Take-profit price                      |

**Response (201):**
```json
{
  "orderId": "ord_xyz789",
  "symbol": "BTC/USDT",
  "side": "buy",
  "type": "limit",
  "status": "pending",
  "quantity": 0.01,
  "price": 65000.00,
  "filledQuantity": 0,
  "avgFillPrice": null,
  "stopLoss": 63000.00,
  "takeProfit": 68000.00,
  "createdAt": "2026-03-10T12:00:00Z"
}
```

**Errors:** `400 Validation error`, `403 Forbidden`, `422 Risk check failed`

#### GET /v1/orders

List orders with filtering. **Requires:** `orders:read`

**Query Parameters:**

| Param  | Type   | Description                                     |
|--------|--------|-------------------------------------------------|
| symbol | string | Filter by trading pair                          |
| status | string | "pending", "open", "filled", "cancelled", "all" |
| side   | string | "buy" or "sell"                                  |
| from   | string | ISO 8601 start date                             |
| to     | string | ISO 8601 end date                               |
| limit  | number | Max results (default: 50, max: 200)             |
| offset | number | Pagination offset                               |

**Response (200):**
```json
{
  "orders": [ ... ],
  "total": 142,
  "limit": 50,
  "offset": 0
}
```

#### GET /v1/orders/:orderId

Get a specific order by ID. **Requires:** `orders:read`

#### DELETE /v1/orders/:orderId

Cancel an open order. **Requires:** `orders:delete`

**Response (200):**
```json
{
  "orderId": "ord_xyz789",
  "status": "cancelled",
  "cancelledAt": "2026-03-10T12:05:00Z"
}
```

### 2.2 Trades

#### GET /v1/trades

List executed trades. **Requires:** `trades:read`

**Query Parameters:**

| Param  | Type   | Description                         |
|--------|--------|-------------------------------------|
| symbol | string | Filter by trading pair              |
| from   | string | ISO 8601 start date                 |
| to     | string | ISO 8601 end date                   |
| limit  | number | Max results (default: 50, max: 200) |
| offset | number | Pagination offset                   |

**Response (200):**
```json
{
  "trades": [
    {
      "tradeId": "trd_abc456",
      "orderId": "ord_xyz789",
      "symbol": "BTC/USDT",
      "side": "buy",
      "price": 65010.50,
      "quantity": 0.01,
      "quoteVolume": 650.105,
      "fee": 0.65,
      "feeCurrency": "USDT",
      "executedAt": "2026-03-10T12:01:00Z"
    }
  ],
  "total": 89,
  "limit": 50,
  "offset": 0
}
```

#### GET /v1/trades/:tradeId

Get a specific trade by ID. **Requires:** `trades:read`

---

## 3. Strategy Endpoints

### POST /v1/strategies

Create a trading strategy. **Requires:** `strategies:create`

**Request:**
```json
{
  "name": "RSI Mean Reversion",
  "description": "Buy when RSI < 30, sell when RSI > 70",
  "symbols": ["BTC/USDT", "ETH/USDT"],
  "parameters": {
    "rsiPeriod": 14,
    "rsiBuyThreshold": 30,
    "rsiSellThreshold": 70,
    "orderSizePct": 1.0
  },
  "enabled": false
}
```

**Response (201):**
```json
{
  "strategyId": "str_def012",
  "name": "RSI Mean Reversion",
  "status": "inactive",
  "createdAt": "2026-03-10T12:00:00Z"
}
```

### GET /v1/strategies

List all strategies. **Requires:** `strategies:read`

### GET /v1/strategies/:strategyId

Get strategy details. **Requires:** `strategies:read`

### PUT /v1/strategies/:strategyId

Update a strategy. **Requires:** `strategies:update`

### POST /v1/strategies/:strategyId/start

Activate a strategy. **Requires:** `strategies:execute`

### POST /v1/strategies/:strategyId/stop

Deactivate a strategy. **Requires:** `strategies:execute`

### POST /v1/strategies/:strategyId/backtest

Run a backtest on historical data. **Requires:** `strategies:execute`

**Request:**
```json
{
  "from": "2026-01-01T00:00:00Z",
  "to": "2026-03-01T00:00:00Z",
  "initialCapital": 10000,
  "symbols": ["BTC/USDT"]
}
```

**Response (200):**
```json
{
  "strategyId": "str_def012",
  "period": { "from": "...", "to": "..." },
  "initialCapital": 10000,
  "finalCapital": 11250.50,
  "totalReturn": 12.505,
  "maxDrawdown": -5.2,
  "sharpeRatio": 1.85,
  "totalTrades": 47,
  "winRate": 61.7,
  "profitFactor": 1.92,
  "trades": [ ... ]
}
```

---

## 4. Portfolio Endpoints

### GET /v1/portfolio

Get portfolio summary. **Requires:** `wallets:read`

**Response (200):**
```json
{
  "totalValueUsd": 15420.50,
  "totalPnlUsd": 1420.50,
  "totalPnlPct": 10.15,
  "assets": [
    {
      "asset": "BTC",
      "balance": 0.15,
      "valueUsd": 9750.00,
      "avgEntryPrice": 62000.00,
      "currentPrice": 65000.00,
      "pnlUsd": 450.00,
      "pnlPct": 4.84,
      "allocation": 63.2
    },
    {
      "asset": "USDT",
      "balance": 5670.50,
      "valueUsd": 5670.50,
      "allocation": 36.8
    }
  ],
  "lastUpdated": "2026-03-10T12:00:00Z"
}
```

### GET /v1/portfolio/history

Get portfolio value over time. **Requires:** `wallets:read`

**Query Parameters:**

| Param    | Type   | Description                        |
|----------|--------|------------------------------------|
| interval | string | "1h", "4h", "1d", "1w" (default: "1d") |
| from     | string | ISO 8601 start date                |
| to       | string | ISO 8601 end date                  |

**Response (200):**
```json
{
  "dataPoints": [
    { "timestamp": "2026-03-09T00:00:00Z", "valueUsd": 14800.00 },
    { "timestamp": "2026-03-10T00:00:00Z", "valueUsd": 15420.50 }
  ]
}
```

### GET /v1/portfolio/pnl

Get P&L breakdown. **Requires:** `wallets:read`

**Response (200):**
```json
{
  "realized": {
    "totalUsd": 920.50,
    "today": 120.00,
    "thisWeek": 450.25,
    "thisMonth": 920.50
  },
  "unrealized": {
    "totalUsd": 500.00,
    "positions": [
      {
        "symbol": "BTC/USDT",
        "side": "long",
        "entryPrice": 62000.00,
        "currentPrice": 65000.00,
        "quantity": 0.15,
        "pnlUsd": 450.00
      }
    ]
  }
}
```

---

## 5. Market Data Endpoints

### GET /v1/market/ticker/:symbol

Get current ticker for a symbol. **Requires:** `market_data:read`

**Response (200):**
```json
{
  "symbol": "BTC/USDT",
  "lastPrice": 65000.00,
  "priceChange": 1200.00,
  "priceChangePct": 1.88,
  "high24h": 65500.00,
  "low24h": 63200.00,
  "volume24h": 12450.5,
  "quoteVolume24h": 808282500.00,
  "timestamp": "2026-03-10T12:00:00Z"
}
```

### GET /v1/market/tickers

Get tickers for all tracked symbols. **Requires:** `market_data:read`

### GET /v1/market/klines/:symbol

Get candlestick data. **Requires:** `market_data:read`

**Query Parameters:**

| Param    | Type   | Description                                    |
|----------|--------|------------------------------------------------|
| interval | string | "1m", "5m", "15m", "1h", "4h", "1d"           |
| from     | string | ISO 8601 start date                            |
| to       | string | ISO 8601 end date                              |
| limit    | number | Max candles (default: 200, max: 1000)          |

**Response (200):**
```json
{
  "symbol": "BTC/USDT",
  "interval": "1h",
  "klines": [
    {
      "openTime": "2026-03-10T11:00:00Z",
      "closeTime": "2026-03-10T11:59:59Z",
      "open": 64800.00,
      "high": 65100.00,
      "low": 64750.00,
      "close": 65000.00,
      "volume": 125.5,
      "quoteVolume": 8142750.00,
      "tradesCount": 4520,
      "indicators": {
        "sma7": 64500.00,
        "sma25": 63800.00,
        "ema12": 64600.00,
        "ema26": 64200.00,
        "rsi14": 62.5,
        "macd": 400.00,
        "macdSignal": 350.00,
        "macdHistogram": 50.00,
        "bollingerUpper": 66200.00,
        "bollingerMiddle": 64500.00,
        "bollingerLower": 62800.00,
        "atr14": 850.00,
        "vwap": 64900.00
      }
    }
  ]
}
```

### GET /v1/market/orderbook/:symbol

Get order book snapshot. **Requires:** `market_data:read`

**Query Parameters:**

| Param | Type   | Description                    |
|-------|--------|--------------------------------|
| depth | number | Number of levels (default: 20) |

**Response (200):**
```json
{
  "symbol": "BTC/USDT",
  "bids": [
    [64990.00, 0.5],
    [64985.00, 1.2]
  ],
  "asks": [
    [65010.00, 0.3],
    [65015.00, 0.8]
  ],
  "spread": 20.00,
  "timestamp": "2026-03-10T12:00:00Z"
}
```

### GET /v1/market/trades/:symbol

Get recent trades from exchange. **Requires:** `market_data:read`

**Query Parameters:**

| Param | Type   | Description                          |
|-------|--------|--------------------------------------|
| limit | number | Max trades (default: 100, max: 500)  |

---

## 6. API Key Management Endpoints

### POST /v1/api-keys

Register an exchange API key. **Requires:** `api_keys:create`

**Request:**
```json
{
  "exchangeId": "binance",
  "apiKey": "...",
  "apiSecret": "...",
  "passphrase": null,
  "permissions": ["read", "trade"],
  "label": "Main Trading Key"
}
```

Keys are encrypted with AES-256-GCM before storage. Plaintext keys are never persisted.

**Response (201):**
```json
{
  "keyId": "key_ghi345",
  "exchangeId": "binance",
  "label": "Main Trading Key",
  "permissions": ["read", "trade"],
  "maskedKey": "abc...xyz",
  "createdAt": "2026-03-10T12:00:00Z"
}
```

### GET /v1/api-keys

List registered API keys (masked). **Requires:** `api_keys:read`

### DELETE /v1/api-keys/:keyId

Delete an API key. **Requires:** `api_keys:delete`

---

## 7. Wallet Endpoints

### GET /v1/wallets

Get wallet balances. **Requires:** `wallets:read`

**Response (200):**
```json
{
  "hot": {
    "totalUsd": 8500.00,
    "assets": [
      { "asset": "USDT", "balance": 5000.00, "valueUsd": 5000.00 },
      { "asset": "BTC", "balance": 0.05, "valueUsd": 3500.00 }
    ]
  },
  "cold": {
    "totalUsd": 45000.00,
    "assets": [
      { "asset": "BTC", "balance": 0.5, "valueUsd": 32500.00 },
      { "asset": "ETH", "balance": 5.0, "valueUsd": 12500.00 }
    ]
  }
}
```

### POST /v1/wallets/transfer

Transfer between hot/cold wallets. **Requires:** `wallets:update`

**Request:**
```json
{
  "fromWallet": "hot",
  "toWallet": "cold",
  "asset": "BTC",
  "amount": 0.05
}
```

**Response (200):**
```json
{
  "transferId": "txfr_1710000000_a1b2c3d4",
  "approved": true,
  "requiresMultiSig": true,
  "message": "Transfer initiated. Multi-sig approval required."
}
```

**Errors:** `403 Address not whitelisted`, `422 Cooldown active`, `422 Amount exceeds limit`

---

## 8. Admin Endpoints

### GET /v1/admin/audit-logs

Get audit logs. **Requires:** `audit_logs:read` (admin only)

**Query Parameters:**

| Param    | Type   | Description                         |
|----------|--------|-------------------------------------|
| userId   | string | Filter by user                      |
| action   | string | Filter by action type               |
| resource | string | Filter by resource                  |
| from     | string | ISO 8601 start date                 |
| to       | string | ISO 8601 end date                   |
| limit    | number | Max results (default: 50, max: 200) |

**Response (200):**
```json
{
  "logs": [
    {
      "logId": "log_001",
      "userId": "usr_abc123",
      "action": "create",
      "resource": "orders",
      "details": { "orderId": "ord_xyz789", "symbol": "BTC/USDT" },
      "ip": "192.168.1.100",
      "userAgent": "Mozilla/5.0...",
      "timestamp": "2026-03-10T12:00:00Z"
    }
  ],
  "total": 1250
}
```

### GET /v1/admin/users

List users. **Requires:** `users:read` (admin only)

### POST /v1/admin/users

Create a user. **Requires:** `users:create` (admin only)

### PUT /v1/admin/users/:userId

Update user roles/status. **Requires:** `users:update` (admin only)

---

## 9. System Endpoints

### GET /health

Health check (no auth required).

**Response (200):**
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "uptime": 86400,
  "services": {
    "opensearch": "connected",
    "redis": "connected",
    "exchange": "connected"
  }
}
```

### GET /v1/system/settings

Get trading system configuration. **Requires:** `settings:read`

**Response (200):**
```json
{
  "trading": {
    "maxOpenOrders": 10,
    "defaultOrderSizePct": 1.0,
    "maxSlippagePct": 0.5,
    "riskPerTradePct": 2.0,
    "paperTradingEnabled": true
  },
  "exchange": {
    "name": "binance",
    "testnet": true,
    "rateLimit": 1200
  },
  "pipeline": {
    "symbols": ["BTCUSDT", "ETHUSDT", "..."],
    "aggregationIntervals": ["1m", "5m", "15m", "1h", "4h", "1d"]
  }
}
```

### PUT /v1/system/settings

Update system configuration. **Requires:** `settings:update` (admin only)

---

## 10. WebSocket API

### Connection

```
ws://localhost:8080/ws?token=<access_token>
```

Authentication is required via query parameter. The connection is rejected with `4001` close code if the token is invalid.

### Message Format

All WebSocket messages use JSON with a `type` field:

```json
{
  "type": "event_type",
  "data": { ... },
  "timestamp": "2026-03-10T12:00:00.000Z"
}
```

### Client -> Server Messages

#### Subscribe to Channels

```json
{
  "type": "subscribe",
  "channels": ["ticker:BTCUSDT", "kline:BTCUSDT:1m", "orderbook:BTCUSDT", "trades:BTCUSDT"]
}
```

#### Unsubscribe

```json
{
  "type": "unsubscribe",
  "channels": ["ticker:BTCUSDT"]
}
```

#### Ping

```json
{
  "type": "ping"
}
```

### Server -> Client Events

#### ticker:{symbol}

Real-time ticker updates.

```json
{
  "type": "ticker",
  "data": {
    "symbol": "BTCUSDT",
    "lastPrice": 65000.00,
    "priceChange": 1200.00,
    "priceChangePct": 1.88,
    "high24h": 65500.00,
    "low24h": 63200.00,
    "volume24h": 12450.5,
    "quoteVolume24h": 808282500.00
  },
  "timestamp": "2026-03-10T12:00:00.123Z"
}
```

#### kline:{symbol}:{interval}

Candlestick updates.

```json
{
  "type": "kline",
  "data": {
    "symbol": "BTCUSDT",
    "interval": "1m",
    "openTime": "2026-03-10T12:00:00Z",
    "open": 64980.00,
    "high": 65020.00,
    "low": 64970.00,
    "close": 65000.00,
    "volume": 5.2,
    "isClosed": false
  },
  "timestamp": "2026-03-10T12:00:30.456Z"
}
```

#### orderbook:{symbol}

Order book depth updates.

```json
{
  "type": "orderbook",
  "data": {
    "symbol": "BTCUSDT",
    "bids": [[64990.00, 0.5], [64985.00, 1.2]],
    "asks": [[65010.00, 0.3], [65015.00, 0.8]],
    "spread": 20.00
  },
  "timestamp": "2026-03-10T12:00:00.789Z"
}
```

#### trades:{symbol}

Real-time trade stream.

```json
{
  "type": "trade",
  "data": {
    "symbol": "BTCUSDT",
    "tradeId": "t_123456",
    "price": 65005.00,
    "quantity": 0.1,
    "side": "buy"
  },
  "timestamp": "2026-03-10T12:00:01.234Z"
}
```

#### order_update

User's order status change (auto-subscribed for authenticated users).

```json
{
  "type": "order_update",
  "data": {
    "orderId": "ord_xyz789",
    "symbol": "BTC/USDT",
    "status": "filled",
    "filledQuantity": 0.01,
    "avgFillPrice": 65010.50,
    "fee": 0.65
  },
  "timestamp": "2026-03-10T12:01:00.567Z"
}
```

#### portfolio_update

Portfolio value change (auto-subscribed for authenticated users).

```json
{
  "type": "portfolio_update",
  "data": {
    "totalValueUsd": 15420.50,
    "totalPnlUsd": 1420.50,
    "totalPnlPct": 10.15
  },
  "timestamp": "2026-03-10T12:01:01.890Z"
}
```

#### alert

System alert or risk notification.

```json
{
  "type": "alert",
  "data": {
    "level": "warning",
    "category": "risk",
    "message": "Portfolio drawdown exceeded 5%",
    "details": { "drawdown": -5.2, "threshold": -5.0 }
  },
  "timestamp": "2026-03-10T12:05:00.000Z"
}
```

#### pong

Response to ping.

```json
{
  "type": "pong"
}
```

---

## 11. Error Response Format

All errors follow a consistent format:

```json
{
  "error": "Error type",
  "detail": "Human-readable description of what went wrong",
  "code": "ERROR_CODE",
  "timestamp": "2026-03-10T12:00:00Z"
}
```

### Standard Error Codes

| HTTP Status | Code                  | Description                    |
|-------------|----------------------|--------------------------------|
| 400         | VALIDATION_ERROR     | Invalid request body/params    |
| 401         | UNAUTHORIZED         | Missing or invalid token       |
| 403         | FORBIDDEN            | Insufficient permissions       |
| 404         | NOT_FOUND            | Resource not found             |
| 409         | CONFLICT             | Resource state conflict        |
| 422         | RISK_CHECK_FAILED    | Trade risk validation failed   |
| 422         | COOLDOWN_ACTIVE      | Withdrawal cooldown in effect  |
| 429         | RATE_LIMITED         | Too many requests              |
| 500         | INTERNAL_ERROR       | Server error                   |

---

## 12. Rate Limiting

- **Window:** 60 seconds
- **Max requests:** 100 per window
- **Headers included in response:**
  - `X-RateLimit-Limit: 100`
  - `X-RateLimit-Remaining: 95`
  - `X-RateLimit-Reset: 1710000060`

When rate limited, returns `429 Too Many Requests`.

---

## 13. RBAC Role Summary

| Role        | Resources                                                    |
|-------------|--------------------------------------------------------------|
| admin       | Full CRUD on all resources                                   |
| trader      | Create/execute orders and strategies, read wallets/market     |
| viewer      | Read-only access to trades, orders, wallets, strategies, market |
| api_service | Create/execute orders and trades, read market/wallets        |
