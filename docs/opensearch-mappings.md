# Open Trade - OpenSearch Index Templates & Mappings

## Overview

All indices use the prefix `open-trade-` and follow time-based partitioning for time-series data. The cluster runs OpenSearch 2.17 with 2 nodes.

**Index naming convention:**
- Time-series data: `open-trade-{type}-{YYYY.MM.dd}` (daily rollover)
- Interval-based data: `open-trade-{type}-{interval}` (e.g., `open-trade-klines-1h`)
- Static data: `open-trade-{type}` (e.g., `open-trade-orders`)

---

## 1. Index Templates

### 1.1 Common Settings Template

Applied to all `open-trade-*` indices.

```json
PUT _index_template/open-trade-common
{
  "index_patterns": ["open-trade-*"],
  "priority": 0,
  "template": {
    "settings": {
      "number_of_shards": 2,
      "number_of_replicas": 1,
      "refresh_interval": "1s",
      "codec": "best_compression",
      "max_result_window": 50000,
      "mapping.total_fields.limit": 200
    }
  }
}
```

### 1.2 Time-Series Template

For high-volume, append-only data (trades, tickers).

```json
PUT _index_template/open-trade-timeseries
{
  "index_patterns": ["open-trade-trades-*", "open-trade-tickers-*", "open-trade-orderbook-*"],
  "priority": 10,
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1,
      "refresh_interval": "5s",
      "codec": "best_compression",
      "sort.field": ["timestamp"],
      "sort.order": ["desc"]
    }
  }
}
```

---

## 2. Trades Index

Stores individual trade events from exchanges.

**Index pattern:** `open-trade-trades-{YYYY.MM.dd}`

```json
PUT _index_template/open-trade-trades
{
  "index_patterns": ["open-trade-trades-*"],
  "priority": 20,
  "template": {
    "mappings": {
      "properties": {
        "symbol": {
          "type": "keyword"
        },
        "trade_id": {
          "type": "keyword"
        },
        "price": {
          "type": "double"
        },
        "quantity": {
          "type": "double"
        },
        "quote_volume": {
          "type": "double"
        },
        "side": {
          "type": "keyword"
        },
        "timestamp": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
        "exchange": {
          "type": "keyword"
        }
      }
    }
  }
}
```

**Expected document volume:** ~50,000-200,000 docs/day per symbol (10 symbols = 0.5-2M docs/day)

---

## 3. Order Book Index

Stores order book depth snapshots.

**Index pattern:** `open-trade-orderbook-{YYYY.MM.dd}`

```json
PUT _index_template/open-trade-orderbook
{
  "index_patterns": ["open-trade-orderbook-*"],
  "priority": 20,
  "template": {
    "mappings": {
      "properties": {
        "symbol": {
          "type": "keyword"
        },
        "best_bid": {
          "type": "double"
        },
        "best_ask": {
          "type": "double"
        },
        "spread": {
          "type": "double"
        },
        "bid_depth": {
          "type": "double",
          "doc_values": true
        },
        "ask_depth": {
          "type": "double",
          "doc_values": true
        },
        "bid_levels": {
          "type": "integer"
        },
        "ask_levels": {
          "type": "integer"
        },
        "timestamp": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
        "exchange": {
          "type": "keyword"
        }
      }
    }
  }
}
```

---

## 4. Klines (Candlestick) Index

Stores OHLCV candlestick data per interval.

**Index pattern:** `open-trade-klines-{interval}` (e.g., `open-trade-klines-1m`, `open-trade-klines-1h`)

```json
PUT _index_template/open-trade-klines
{
  "index_patterns": ["open-trade-klines-*"],
  "priority": 20,
  "template": {
    "settings": {
      "number_of_shards": 2,
      "number_of_replicas": 1,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "symbol": {
          "type": "keyword"
        },
        "interval": {
          "type": "keyword"
        },
        "open_time": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
        "close_time": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
        "open": {
          "type": "double"
        },
        "high": {
          "type": "double"
        },
        "low": {
          "type": "double"
        },
        "close": {
          "type": "double"
        },
        "volume": {
          "type": "double"
        },
        "quote_volume": {
          "type": "double"
        },
        "trades_count": {
          "type": "integer"
        },
        "is_closed": {
          "type": "boolean"
        },
        "exchange": {
          "type": "keyword"
        }
      }
    }
  }
}
```

---

## 5. Tickers Index

Stores 24h rolling ticker statistics.

**Index pattern:** `open-trade-tickers-{YYYY.MM.dd}`

```json
PUT _index_template/open-trade-tickers
{
  "index_patterns": ["open-trade-tickers-*"],
  "priority": 20,
  "template": {
    "mappings": {
      "properties": {
        "symbol": {
          "type": "keyword"
        },
        "price_change": {
          "type": "double"
        },
        "price_change_pct": {
          "type": "double"
        },
        "last_price": {
          "type": "double"
        },
        "high_24h": {
          "type": "double"
        },
        "low_24h": {
          "type": "double"
        },
        "volume_24h": {
          "type": "double"
        },
        "quote_volume_24h": {
          "type": "double"
        },
        "timestamp": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
        "exchange": {
          "type": "keyword"
        }
      }
    }
  }
}
```

---

## 6. Aggregated Indicators Index

Stores klines enriched with computed technical indicators.

**Index pattern:** `open-trade-indicators-{interval}` (e.g., `open-trade-indicators-1h`)

```json
PUT _index_template/open-trade-indicators
{
  "index_patterns": ["open-trade-indicators-*"],
  "priority": 20,
  "template": {
    "settings": {
      "number_of_shards": 2,
      "number_of_replicas": 1,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "symbol": {
          "type": "keyword"
        },
        "interval": {
          "type": "keyword"
        },
        "open_time": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
        "close_time": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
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

        "exchange": {
          "type": "keyword"
        }
      }
    }
  }
}
```

---

## 7. Orders Index

Stores user trading orders.

**Index pattern:** `open-trade-orders`

```json
PUT _index_template/open-trade-orders
{
  "index_patterns": ["open-trade-orders"],
  "priority": 20,
  "template": {
    "settings": {
      "number_of_shards": 2,
      "number_of_replicas": 1,
      "refresh_interval": "1s"
    },
    "mappings": {
      "properties": {
        "order_id": {
          "type": "keyword"
        },
        "user_id": {
          "type": "keyword"
        },
        "symbol": {
          "type": "keyword"
        },
        "side": {
          "type": "keyword"
        },
        "type": {
          "type": "keyword"
        },
        "status": {
          "type": "keyword"
        },
        "quantity": {
          "type": "double"
        },
        "price": {
          "type": "double"
        },
        "filled_quantity": {
          "type": "double"
        },
        "avg_fill_price": {
          "type": "double"
        },
        "stop_loss": {
          "type": "double"
        },
        "take_profit": {
          "type": "double"
        },
        "time_in_force": {
          "type": "keyword"
        },
        "exchange_order_id": {
          "type": "keyword"
        },
        "fee": {
          "type": "double"
        },
        "fee_currency": {
          "type": "keyword"
        },
        "strategy_id": {
          "type": "keyword"
        },
        "created_at": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
        "updated_at": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
        "filled_at": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
        "cancelled_at": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
        "exchange": {
          "type": "keyword"
        }
      }
    }
  }
}
```

---

## 8. User Trades Index

Stores executed user trades (fills).

**Index pattern:** `open-trade-user-trades-{YYYY.MM}`

```json
PUT _index_template/open-trade-user-trades
{
  "index_patterns": ["open-trade-user-trades-*"],
  "priority": 20,
  "template": {
    "mappings": {
      "properties": {
        "trade_id": {
          "type": "keyword"
        },
        "order_id": {
          "type": "keyword"
        },
        "user_id": {
          "type": "keyword"
        },
        "symbol": {
          "type": "keyword"
        },
        "side": {
          "type": "keyword"
        },
        "price": {
          "type": "double"
        },
        "quantity": {
          "type": "double"
        },
        "quote_volume": {
          "type": "double"
        },
        "fee": {
          "type": "double"
        },
        "fee_currency": {
          "type": "keyword"
        },
        "strategy_id": {
          "type": "keyword"
        },
        "pnl": {
          "type": "double"
        },
        "executed_at": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        },
        "exchange": {
          "type": "keyword"
        }
      }
    }
  }
}
```

---

## 9. Audit Logs Index

Stores all user actions for compliance and security auditing.

**Index pattern:** `open-trade-audit-{YYYY.MM}`

```json
PUT _index_template/open-trade-audit
{
  "index_patterns": ["open-trade-audit-*"],
  "priority": 20,
  "template": {
    "settings": {
      "number_of_shards": 2,
      "number_of_replicas": 1,
      "refresh_interval": "1s"
    },
    "mappings": {
      "properties": {
        "log_id": {
          "type": "keyword"
        },
        "user_id": {
          "type": "keyword"
        },
        "action": {
          "type": "keyword"
        },
        "resource": {
          "type": "keyword"
        },
        "resource_id": {
          "type": "keyword"
        },
        "details": {
          "type": "object",
          "enabled": true,
          "dynamic": true
        },
        "ip_address": {
          "type": "ip"
        },
        "user_agent": {
          "type": "text",
          "fields": {
            "keyword": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "status": {
          "type": "keyword"
        },
        "error_message": {
          "type": "text"
        },
        "timestamp": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        }
      }
    }
  }
}
```

---

## 10. Portfolio Snapshots Index

Stores periodic portfolio value snapshots.

**Index pattern:** `open-trade-portfolio-{YYYY.MM}`

```json
PUT _index_template/open-trade-portfolio
{
  "index_patterns": ["open-trade-portfolio-*"],
  "priority": 20,
  "template": {
    "mappings": {
      "properties": {
        "user_id": {
          "type": "keyword"
        },
        "total_value_usd": {
          "type": "double"
        },
        "total_pnl_usd": {
          "type": "double"
        },
        "total_pnl_pct": {
          "type": "double"
        },
        "assets": {
          "type": "nested",
          "properties": {
            "asset": { "type": "keyword" },
            "balance": { "type": "double" },
            "value_usd": { "type": "double" },
            "allocation_pct": { "type": "double" }
          }
        },
        "timestamp": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        }
      }
    }
  }
}
```

---

## 11. Strategy Performance Index

Stores strategy execution metrics.

**Index pattern:** `open-trade-strategy-perf`

```json
PUT _index_template/open-trade-strategy-perf
{
  "index_patterns": ["open-trade-strategy-perf"],
  "priority": 20,
  "template": {
    "mappings": {
      "properties": {
        "strategy_id": {
          "type": "keyword"
        },
        "user_id": {
          "type": "keyword"
        },
        "name": {
          "type": "keyword"
        },
        "status": {
          "type": "keyword"
        },
        "total_return_pct": {
          "type": "double"
        },
        "max_drawdown_pct": {
          "type": "double"
        },
        "sharpe_ratio": {
          "type": "double"
        },
        "win_rate": {
          "type": "double"
        },
        "profit_factor": {
          "type": "double"
        },
        "total_trades": {
          "type": "integer"
        },
        "active_since": {
          "type": "date"
        },
        "last_signal_at": {
          "type": "date"
        },
        "updated_at": {
          "type": "date"
        }
      }
    }
  }
}
```

---

## 12. Index Lifecycle Management (ISM)

### Hot-Warm-Delete Policy

```json
PUT _plugins/_ism/policies/open-trade-lifecycle
{
  "policy": {
    "description": "Open Trade index lifecycle policy",
    "default_state": "hot",
    "states": [
      {
        "name": "hot",
        "actions": [
          {
            "rollover": {
              "min_doc_count": 10000000,
              "min_index_age": "1d"
            }
          }
        ],
        "transitions": [
          {
            "state_name": "warm",
            "conditions": {
              "min_index_age": "7d"
            }
          }
        ]
      },
      {
        "name": "warm",
        "actions": [
          {
            "force_merge": {
              "max_num_segments": 1
            }
          },
          {
            "replica_count": {
              "number_of_replicas": 0
            }
          }
        ],
        "transitions": [
          {
            "state_name": "delete",
            "conditions": {
              "min_index_age": "90d"
            }
          }
        ]
      },
      {
        "name": "delete",
        "actions": [
          {
            "delete": {}
          }
        ]
      }
    ],
    "ism_template": [
      {
        "index_patterns": [
          "open-trade-trades-*",
          "open-trade-orderbook-*",
          "open-trade-tickers-*"
        ],
        "priority": 100
      }
    ]
  }
}
```

### Audit Log Retention Policy

Audit logs are retained for 365 days (regulatory compliance).

```json
PUT _plugins/_ism/policies/open-trade-audit-lifecycle
{
  "policy": {
    "description": "Audit log retention - 365 days",
    "default_state": "active",
    "states": [
      {
        "name": "active",
        "actions": [],
        "transitions": [
          {
            "state_name": "read_only",
            "conditions": {
              "min_index_age": "30d"
            }
          }
        ]
      },
      {
        "name": "read_only",
        "actions": [
          {
            "force_merge": {
              "max_num_segments": 1
            }
          },
          {
            "read_only": {}
          }
        ],
        "transitions": [
          {
            "state_name": "delete",
            "conditions": {
              "min_index_age": "365d"
            }
          }
        ]
      },
      {
        "name": "delete",
        "actions": [
          {
            "delete": {}
          }
        ]
      }
    ],
    "ism_template": [
      {
        "index_patterns": ["open-trade-audit-*"],
        "priority": 100
      }
    ]
  }
}
```

---

## 13. Useful Aggregation Queries

### VWAP Calculation

```json
GET open-trade-trades-*/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "symbol": "BTCUSDT" } },
        { "range": { "timestamp": { "gte": "now-1h" } } }
      ]
    }
  },
  "aggs": {
    "vwap": {
      "scripted_metric": {
        "init_script": "state.totalVolume = 0; state.totalVolumePrice = 0;",
        "map_script": "state.totalVolume += doc['quantity'].value; state.totalVolumePrice += doc['price'].value * doc['quantity'].value;",
        "combine_script": "return [state.totalVolume, state.totalVolumePrice]",
        "reduce_script": "double tv = 0; double tvp = 0; for (s in states) { tv += s[0]; tvp += s[1]; } return tv > 0 ? tvp / tv : 0;"
      }
    }
  }
}
```

### Price History by Interval

```json
GET open-trade-klines-1h/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "symbol": "BTCUSDT" } },
        { "range": { "open_time": { "gte": "now-7d" } } }
      ]
    }
  },
  "aggs": {
    "price_over_time": {
      "date_histogram": {
        "field": "open_time",
        "fixed_interval": "1h"
      },
      "aggs": {
        "avg_close": { "avg": { "field": "close" } },
        "max_high": { "max": { "field": "high" } },
        "min_low": { "min": { "field": "low" } },
        "total_volume": { "sum": { "field": "volume" } }
      }
    }
  }
}
```

### Volume Profile

```json
GET open-trade-trades-*/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "symbol": "BTCUSDT" } },
        { "range": { "timestamp": { "gte": "now-24h" } } }
      ]
    }
  },
  "aggs": {
    "price_levels": {
      "histogram": {
        "field": "price",
        "interval": 100
      },
      "aggs": {
        "total_volume": { "sum": { "field": "quantity" } },
        "buy_volume": {
          "filter": { "term": { "side": "buy" } },
          "aggs": { "vol": { "sum": { "field": "quantity" } } }
        },
        "sell_volume": {
          "filter": { "term": { "side": "sell" } },
          "aggs": { "vol": { "sum": { "field": "quantity" } } }
        }
      }
    }
  }
}
```

---

## 14. Index Summary Table

| Index Pattern                        | Partitioning | Shards | Retention | Volume Estimate        |
|--------------------------------------|-------------|--------|-----------|------------------------|
| `open-trade-trades-{YYYY.MM.dd}`     | Daily       | 3      | 90 days   | 0.5-2M docs/day       |
| `open-trade-orderbook-{YYYY.MM.dd}`  | Daily       | 3      | 90 days   | ~1M docs/day           |
| `open-trade-tickers-{YYYY.MM.dd}`    | Daily       | 3      | 90 days   | ~100K docs/day         |
| `open-trade-klines-{interval}`       | By interval | 2      | Forever   | ~15K docs/day (all)    |
| `open-trade-indicators-{interval}`   | By interval | 2      | Forever   | ~15K docs/day (all)    |
| `open-trade-orders`                  | Single      | 2      | Forever   | Depends on usage       |
| `open-trade-user-trades-{YYYY.MM}`   | Monthly     | 2      | Forever   | Depends on usage       |
| `open-trade-audit-{YYYY.MM}`         | Monthly     | 2      | 365 days  | ~10K-50K docs/day      |
| `open-trade-portfolio-{YYYY.MM}`     | Monthly     | 2      | Forever   | ~1K docs/day           |
| `open-trade-strategy-perf`           | Single      | 2      | Forever   | Small                  |
