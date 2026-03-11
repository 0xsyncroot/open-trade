"""OpenSearch index templates and mappings for market data.

Index naming convention (per architecture spec):
  - open-trade-trades-{date}
  - open-trade-orderbook-{date}
  - open-trade-klines-{interval}
  - open-trade-tickers-{date}
  - open-trade-indicators-{interval}
"""

TRADE_INDEX_TEMPLATE = {
    "index_patterns": ["open-trade-trades-*"],
    "template": {
        "settings": {
            "number_of_shards": 3,
            "number_of_replicas": 1,
            "refresh_interval": "1s",
            "index.mapping.total_fields.limit": 200,
        },
        "mappings": {
            "properties": {
                "symbol": {"type": "keyword"},
                "unified_symbol": {"type": "keyword"},
                "trade_id": {"type": "keyword"},
                "price": {"type": "double"},
                "quantity": {"type": "double"},
                "quote_volume": {"type": "double"},
                "side": {"type": "keyword"},
                "timestamp": {"type": "date"},
                "exchange": {"type": "keyword"},
                "event_type": {"type": "keyword"},
            }
        },
    },
}

ORDERBOOK_INDEX_TEMPLATE = {
    "index_patterns": ["open-trade-orderbook-*"],
    "template": {
        "settings": {
            "number_of_shards": 2,
            "number_of_replicas": 1,
            "refresh_interval": "5s",
        },
        "mappings": {
            "properties": {
                "symbol": {"type": "keyword"},
                "unified_symbol": {"type": "keyword"},
                "best_bid": {"type": "double"},
                "best_ask": {"type": "double"},
                "spread": {"type": "double"},
                "bid_depth": {"type": "double"},
                "ask_depth": {"type": "double"},
                "bid_levels": {"type": "integer"},
                "ask_levels": {"type": "integer"},
                "timestamp": {"type": "date"},
                "exchange": {"type": "keyword"},
                "event_type": {"type": "keyword"},
            }
        },
    },
}

KLINE_INDEX_TEMPLATE = {
    "index_patterns": ["open-trade-klines-*"],
    "template": {
        "settings": {
            "number_of_shards": 2,
            "number_of_replicas": 1,
            "refresh_interval": "5s",
        },
        "mappings": {
            "properties": {
                "symbol": {"type": "keyword"},
                "unified_symbol": {"type": "keyword"},
                "interval": {"type": "keyword"},
                "open_time": {"type": "date"},
                "close_time": {"type": "date"},
                "open": {"type": "double"},
                "high": {"type": "double"},
                "low": {"type": "double"},
                "close": {"type": "double"},
                "volume": {"type": "double"},
                "quote_volume": {"type": "double"},
                "trades_count": {"type": "integer"},
                "is_closed": {"type": "boolean"},
                "timestamp": {"type": "date"},
                "exchange": {"type": "keyword"},
                "event_type": {"type": "keyword"},
            }
        },
    },
}

TICKER_INDEX_TEMPLATE = {
    "index_patterns": ["open-trade-tickers-*"],
    "template": {
        "settings": {
            "number_of_shards": 1,
            "number_of_replicas": 1,
            "refresh_interval": "5s",
        },
        "mappings": {
            "properties": {
                "symbol": {"type": "keyword"},
                "unified_symbol": {"type": "keyword"},
                "price_change": {"type": "double"},
                "price_change_pct": {"type": "double"},
                "last_price": {"type": "double"},
                "high_24h": {"type": "double"},
                "low_24h": {"type": "double"},
                "volume_24h": {"type": "double"},
                "quote_volume_24h": {"type": "double"},
                "timestamp": {"type": "date"},
                "exchange": {"type": "keyword"},
                "event_type": {"type": "keyword"},
            }
        },
    },
}

AGGREGATED_KLINE_INDEX_TEMPLATE = {
    "index_patterns": ["open-trade-indicators-*"],
    "template": {
        "settings": {
            "number_of_shards": 2,
            "number_of_replicas": 1,
            "refresh_interval": "10s",
        },
        "mappings": {
            "properties": {
                "symbol": {"type": "keyword"},
                "unified_symbol": {"type": "keyword"},
                "interval": {"type": "keyword"},
                "open_time": {"type": "date"},
                "close_time": {"type": "date"},
                "open": {"type": "double"},
                "high": {"type": "double"},
                "low": {"type": "double"},
                "close": {"type": "double"},
                "volume": {"type": "double"},
                "quote_volume": {"type": "double"},
                "trades_count": {"type": "integer"},
                # Technical indicators
                "sma_7": {"type": "double"},
                "sma_25": {"type": "double"},
                "sma_99": {"type": "double"},
                "ema_12": {"type": "double"},
                "ema_26": {"type": "double"},
                "rsi_14": {"type": "double"},
                "macd": {"type": "double"},
                "macd_signal": {"type": "double"},
                "macd_histogram": {"type": "double"},
                "bollinger_upper": {"type": "double"},
                "bollinger_middle": {"type": "double"},
                "bollinger_lower": {"type": "double"},
                "atr_14": {"type": "double"},
                "obv": {"type": "double"},
                "vwap": {"type": "double"},
                "exchange": {"type": "keyword"},
                "event_type": {"type": "keyword"},
            }
        },
    },
}

ALL_TEMPLATES = {
    "open-trade-trades-template": TRADE_INDEX_TEMPLATE,
    "open-trade-orderbook-template": ORDERBOOK_INDEX_TEMPLATE,
    "open-trade-klines-template": KLINE_INDEX_TEMPLATE,
    "open-trade-tickers-template": TICKER_INDEX_TEMPLATE,
    "open-trade-indicators-template": AGGREGATED_KLINE_INDEX_TEMPLATE,
}
