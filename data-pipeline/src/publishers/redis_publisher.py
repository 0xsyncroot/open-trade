"""Redis Pub/Sub publisher for distributing market data to trading engine.

Architecture spec: Data Pipeline -> Redis Pub/Sub -> Trading Engine
Primary channel (consumed by trading engine):
  - ot:market_data            - All market events with 'type' field for routing
Secondary channels (granular, for direct consumers):
  - ot:trades:{symbol}        - Individual trade events
  - ot:ticker:{symbol}        - 24h ticker updates
  - ot:kline:{symbol}         - Closed kline events
  - ot:orderbook:{symbol}     - Order book snapshots
  - ot:indicators:{symbol}    - Aggregated kline with indicators
"""

import orjson
import structlog
from redis.asyncio import Redis

from ..collectors.base import MarketEvent
from ..models.market_data import (
    Trade,
    OrderBookUpdate,
    Kline,
    TickerUpdate,
    AggregatedKline,
)

logger = structlog.get_logger()


CHANNEL_MARKET_DATA = "ot:market_data"


class RedisPublisher:
    """Publishes market events to Redis Pub/Sub channels and caches latest prices."""

    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis_url = redis_url
        self._redis: Redis | None = None

    async def connect(self) -> None:
        self._redis = Redis.from_url(self.redis_url, decode_responses=False)
        await self._redis.ping()
        logger.info("redis_publisher.connected", url=self.redis_url)

    async def close(self) -> None:
        if self._redis:
            await self._redis.aclose()
            self._redis = None

    async def publish_event(self, event: MarketEvent) -> None:
        """Publish a market event to the unified ot:market_data channel and per-type channel."""
        if not self._redis:
            return

        secondary_channel, payload_dict = self._build_message(event)
        if secondary_channel and payload_dict:
            payload = orjson.dumps(payload_dict)
            # Primary: unified channel for trading engine
            await self._redis.publish(CHANNEL_MARKET_DATA, payload)
            # Secondary: per-type channel for granular consumers
            await self._redis.publish(secondary_channel, payload)

    async def publish_aggregated(self, aggregated: AggregatedKline) -> None:
        """Publish an aggregated kline with indicators."""
        if not self._redis:
            return

        doc = aggregated.to_opensearch_doc()
        doc["type"] = "indicators"
        doc["price"] = aggregated.close
        payload = orjson.dumps(doc)
        # Primary: unified channel
        await self._redis.publish(CHANNEL_MARKET_DATA, payload)
        # Secondary: per-symbol channel
        channel = f"ot:indicators:{aggregated.symbol.lower()}"
        await self._redis.publish(channel, payload)

    async def cache_latest_price(self, symbol: str, price: float) -> None:
        """Cache the latest price for quick lookups by trading engine."""
        if not self._redis:
            return
        await self._redis.hset("ot:latest_prices", symbol.upper(), str(price))

    async def cache_latest_ticker(self, symbol: str, ticker_data: dict) -> None:
        """Cache the latest ticker snapshot."""
        if not self._redis:
            return
        await self._redis.hset(
            "ot:latest_tickers", symbol.upper(), orjson.dumps(ticker_data)
        )

    def _build_message(self, event: MarketEvent) -> tuple[str | None, dict | None]:
        """Build secondary channel name and payload dict with type field for routing."""
        match event:
            case Trade():
                doc = event.to_opensearch_doc()
                doc["type"] = "trade"
                doc["price"] = event.price
                return f"ot:trades:{event.symbol.lower()}", doc
            case TickerUpdate():
                doc = event.to_opensearch_doc()
                doc["type"] = "ticker"
                doc["price"] = event.last_price
                return f"ot:ticker:{event.symbol.lower()}", doc
            case Kline() if event.is_closed:
                doc = event.to_opensearch_doc()
                doc["type"] = "kline"
                doc["price"] = event.close
                return f"ot:kline:{event.symbol.lower()}", doc
            case OrderBookUpdate():
                doc = event.to_opensearch_doc()
                doc["type"] = "orderbook"
                return f"ot:orderbook:{event.symbol.lower()}", doc
            case _:
                return None, None
