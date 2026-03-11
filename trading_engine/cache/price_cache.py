"""Price cache - stores latest prices and indicator values in Redis."""

import orjson
import structlog

from trading_engine.cache.redis_client import RedisClient

logger = structlog.get_logger(__name__)

PRICE_KEY_PREFIX = "ot:price:"
INDICATOR_KEY_PREFIX = "ot:indicator:"
TICKER_KEY_PREFIX = "ot:ticker:"
PRICE_TTL = 60  # seconds


class PriceCache:
    """Cache for latest market prices and technical indicators."""

    def __init__(self, redis_client: RedisClient) -> None:
        self._redis = redis_client

    async def set_price(self, symbol: str, price: float) -> None:
        """Cache the latest price for a symbol."""
        key = f"{PRICE_KEY_PREFIX}{symbol}"
        await self._redis.set(key, str(price), ex=PRICE_TTL)

    async def get_price(self, symbol: str) -> float | None:
        """Get the cached price for a symbol."""
        key = f"{PRICE_KEY_PREFIX}{symbol}"
        val = await self._redis.get(key)
        return float(val) if val else None

    async def set_ticker(self, symbol: str, ticker_data: dict) -> None:
        """Cache full ticker data for a symbol."""
        key = f"{TICKER_KEY_PREFIX}{symbol}"
        await self._redis.set(key, orjson.dumps(ticker_data).decode(), ex=PRICE_TTL)

    async def get_ticker(self, symbol: str) -> dict | None:
        """Get cached ticker data."""
        key = f"{TICKER_KEY_PREFIX}{symbol}"
        val = await self._redis.get(key)
        return orjson.loads(val) if val else None

    async def set_indicators(self, symbol: str, interval: str, indicators: dict) -> None:
        """Cache computed indicator values."""
        key = f"{INDICATOR_KEY_PREFIX}{symbol}:{interval}"
        await self._redis.set(key, orjson.dumps(indicators).decode(), ex=300)

    async def get_indicators(self, symbol: str, interval: str) -> dict | None:
        """Get cached indicator values."""
        key = f"{INDICATOR_KEY_PREFIX}{symbol}:{interval}"
        val = await self._redis.get(key)
        return orjson.loads(val) if val else None
