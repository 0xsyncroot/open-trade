"""Market data models for the pipeline."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class Trade(BaseModel):
    """Individual trade event from exchange."""

    symbol: str
    trade_id: str
    price: float
    quantity: float
    buyer_maker: bool
    timestamp: datetime
    exchange: str = "binance"

    @property
    def quote_volume(self) -> float:
        return self.price * self.quantity

    def to_opensearch_doc(self) -> dict:
        return {
            "symbol": self.symbol.upper(),
            "trade_id": self.trade_id,
            "price": self.price,
            "quantity": self.quantity,
            "quote_volume": self.quote_volume,
            "side": "sell" if self.buyer_maker else "buy",
            "timestamp": self.timestamp.isoformat(),
            "exchange": self.exchange,
        }


class OrderBookUpdate(BaseModel):
    """Order book depth update."""

    symbol: str
    bids: list[list[float]] = Field(description="[[price, quantity], ...]")
    asks: list[list[float]] = Field(description="[[price, quantity], ...]")
    timestamp: datetime
    exchange: str = "binance"

    @property
    def best_bid(self) -> Optional[float]:
        return self.bids[0][0] if self.bids else None

    @property
    def best_ask(self) -> Optional[float]:
        return self.asks[0][0] if self.asks else None

    @property
    def spread(self) -> Optional[float]:
        if self.best_bid and self.best_ask:
            return self.best_ask - self.best_bid
        return None

    def to_opensearch_doc(self) -> dict:
        return {
            "symbol": self.symbol.upper(),
            "best_bid": self.best_bid,
            "best_ask": self.best_ask,
            "spread": self.spread,
            "bid_depth": sum(b[1] for b in self.bids[:10]),
            "ask_depth": sum(a[1] for a in self.asks[:10]),
            "bid_levels": len(self.bids),
            "ask_levels": len(self.asks),
            "timestamp": self.timestamp.isoformat(),
            "exchange": self.exchange,
        }


class Kline(BaseModel):
    """Candlestick / Kline data."""

    symbol: str
    interval: str
    open_time: datetime
    close_time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    quote_volume: float
    trades_count: int
    is_closed: bool
    exchange: str = "binance"

    def to_opensearch_doc(self) -> dict:
        return {
            "symbol": self.symbol.upper(),
            "interval": self.interval,
            "open_time": self.open_time.isoformat(),
            "close_time": self.close_time.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "quote_volume": self.quote_volume,
            "trades_count": self.trades_count,
            "is_closed": self.is_closed,
            "exchange": self.exchange,
        }


class TickerUpdate(BaseModel):
    """24h ticker statistics."""

    symbol: str
    price_change: float
    price_change_pct: float
    last_price: float
    high_24h: float
    low_24h: float
    volume_24h: float
    quote_volume_24h: float
    timestamp: datetime
    exchange: str = "binance"

    def to_opensearch_doc(self) -> dict:
        return {
            "symbol": self.symbol.upper(),
            "price_change": self.price_change,
            "price_change_pct": self.price_change_pct,
            "last_price": self.last_price,
            "high_24h": self.high_24h,
            "low_24h": self.low_24h,
            "volume_24h": self.volume_24h,
            "quote_volume_24h": self.quote_volume_24h,
            "timestamp": self.timestamp.isoformat(),
            "exchange": self.exchange,
        }


class AggregatedKline(BaseModel):
    """Aggregated kline with technical indicators."""

    symbol: str
    interval: str
    open_time: datetime
    close_time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    quote_volume: float
    trades_count: int
    # Technical indicators
    sma_7: Optional[float] = None
    sma_25: Optional[float] = None
    sma_99: Optional[float] = None
    ema_12: Optional[float] = None
    ema_26: Optional[float] = None
    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    bollinger_upper: Optional[float] = None
    bollinger_middle: Optional[float] = None
    bollinger_lower: Optional[float] = None
    atr_14: Optional[float] = None
    obv: Optional[float] = None
    vwap: Optional[float] = None
    exchange: str = "binance"

    def to_opensearch_doc(self) -> dict:
        doc = {
            "symbol": self.symbol.upper(),
            "interval": self.interval,
            "open_time": self.open_time.isoformat(),
            "close_time": self.close_time.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "quote_volume": self.quote_volume,
            "trades_count": self.trades_count,
            "exchange": self.exchange,
        }
        # Only include computed indicators
        indicator_fields = [
            "sma_7", "sma_25", "sma_99", "ema_12", "ema_26",
            "rsi_14", "macd", "macd_signal", "macd_histogram",
            "bollinger_upper", "bollinger_middle", "bollinger_lower",
            "atr_14", "obv", "vwap",
        ]
        for field in indicator_fields:
            value = getattr(self, field)
            if value is not None:
                doc[field] = value
        return doc
