"""Data normalization for market events across exchanges."""

import structlog

from ..models.market_data import Trade, OrderBookUpdate, Kline, TickerUpdate
from ..collectors.base import MarketEvent

logger = structlog.get_logger()

# Standard symbol mapping (exchange-specific -> unified)
SYMBOL_MAP = {
    "BTCUSDT": "BTC/USDT",
    "ETHUSDT": "ETH/USDT",
    "BNBUSDT": "BNB/USDT",
    "SOLUSDT": "SOL/USDT",
    "XRPUSDT": "XRP/USDT",
    "ADAUSDT": "ADA/USDT",
    "DOGEUSDT": "DOGE/USDT",
    "AVAXUSDT": "AVAX/USDT",
    "DOTUSDT": "DOT/USDT",
    "LINKUSDT": "LINK/USDT",
}


class DataNormalizer:
    """Normalizes market data from different exchanges into a unified format."""

    def normalize(self, event: MarketEvent) -> dict:
        """Normalize a market event into an OpenSearch document."""
        doc = event.to_opensearch_doc()

        # Add unified symbol
        raw_symbol = doc.get("symbol", "")
        doc["unified_symbol"] = SYMBOL_MAP.get(raw_symbol, raw_symbol)

        # Add event type tag
        doc["event_type"] = self._event_type(event)

        return doc

    def _event_type(self, event: MarketEvent) -> str:
        match event:
            case Trade():
                return "trade"
            case OrderBookUpdate():
                return "orderbook"
            case Kline():
                return "kline"
            case TickerUpdate():
                return "ticker"
            case _:
                return "unknown"

    def get_index_name(self, event: MarketEvent) -> str:
        """Determine the target OpenSearch index for an event.

        Uses open-trade- prefix with date/interval suffix per architecture spec:
          - open-trade-trades-{date}
          - open-trade-orderbook-{date}
          - open-trade-tickers-{date}
          - open-trade-klines-{interval}
          - open-trade-indicators-{interval}
        """
        from datetime import datetime, timezone

        event_type = self._event_type(event)
        today = datetime.now(timezone.utc).strftime("%Y.%m.%d")

        match event:
            case Kline():
                return f"open-trade-klines-{event.interval}"
            case Trade():
                return f"open-trade-trades-{today}"
            case OrderBookUpdate():
                return f"open-trade-orderbook-{today}"
            case TickerUpdate():
                return f"open-trade-tickers-{today}"
            case _:
                return f"open-trade-{event_type}-{today}"
