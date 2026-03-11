"""Integration tests: Pipeline -> Redis Pub/Sub publishing.

Tests that market events are correctly published to Redis channels
and that latest prices/tickers are cached. Uses a fake Redis client
to capture all publish/cache operations.
"""

import sys
from datetime import datetime, timezone, timedelta

import pytest
import orjson

sys.path.insert(0, "/root/develop/open-trade/data-pipeline")

from src.models.market_data import Trade, OrderBookUpdate, Kline, TickerUpdate, AggregatedKline
from src.publishers.redis_publisher import RedisPublisher, CHANNEL_MARKET_DATA


# ---------------------------------------------------------------------------
# Fake Redis client capturing all operations
# ---------------------------------------------------------------------------

class FakeRedis:
    """In-memory Redis mock capturing pub/sub and hash operations."""

    def __init__(self):
        self.published: list[tuple[str, bytes]] = []
        self.hashes: dict[str, dict[str, bytes]] = {}

    async def ping(self):
        return True

    async def publish(self, channel: str, message: bytes):
        self.published.append((channel, message))
        return 1

    async def hset(self, name: str, key: str, value):
        if name not in self.hashes:
            self.hashes[name] = {}
        self.hashes[name][key] = value if isinstance(value, bytes) else str(value).encode()

    async def hget(self, name: str, key: str):
        return self.hashes.get(name, {}).get(key)

    async def aclose(self):
        pass

    def published_to_channel(self, channel_prefix: str) -> list[tuple[str, bytes]]:
        return [(ch, msg) for ch, msg in self.published if ch.startswith(channel_prefix)]

    def published_count(self) -> int:
        return len(self.published)

    def messages_on(self, channel: str) -> list[dict]:
        """Get all decoded messages published to a specific channel."""
        return [orjson.loads(msg) for ch, msg in self.published if ch == channel]


def make_publisher_with_fake() -> tuple[RedisPublisher, FakeRedis]:
    """Create a RedisPublisher wired to a FakeRedis."""
    publisher = RedisPublisher.__new__(RedisPublisher)
    fake = FakeRedis()
    publisher._redis = fake
    publisher.redis_url = "redis://fake:6379"
    return publisher, fake


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_trade(symbol: str = "BTCUSDT", price: float = 50000.0) -> Trade:
    return Trade(
        symbol=symbol,
        trade_id="t1",
        price=price,
        quantity=0.1,
        buyer_maker=False,
        timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )


def make_ticker(symbol: str = "BTCUSDT") -> TickerUpdate:
    return TickerUpdate(
        symbol=symbol,
        price_change=100.0,
        price_change_pct=0.2,
        last_price=50100.0,
        high_24h=51000.0,
        low_24h=49000.0,
        volume_24h=10000.0,
        quote_volume_24h=500000000.0,
        timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )


def make_kline(symbol: str = "BTCUSDT", is_closed: bool = True) -> Kline:
    return Kline(
        symbol=symbol,
        interval="1m",
        open_time=datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc),
        close_time=datetime(2024, 1, 1, 0, 1, tzinfo=timezone.utc),
        open=50000.0,
        high=50100.0,
        low=49900.0,
        close=50050.0,
        volume=100.0,
        quote_volume=5000000.0,
        trades_count=500,
        is_closed=is_closed,
    )


def make_orderbook(symbol: str = "BTCUSDT") -> OrderBookUpdate:
    return OrderBookUpdate(
        symbol=symbol,
        bids=[[50000.0, 1.0], [49999.0, 2.0]],
        asks=[[50001.0, 0.5], [50002.0, 1.0]],
        timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )


def make_aggregated(symbol: str = "BTCUSDT") -> AggregatedKline:
    return AggregatedKline(
        symbol=symbol,
        interval="1m",
        open_time=datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc),
        close_time=datetime(2024, 1, 1, 0, 1, tzinfo=timezone.utc),
        open=50000.0,
        high=50100.0,
        low=49900.0,
        close=50050.0,
        volume=100.0,
        quote_volume=5000000.0,
        trades_count=500,
        sma_7=50020.0,
        rsi_14=65.5,
        macd=12.5,
    )


# ---------------------------------------------------------------------------
# Tests: Unified ot:market_data channel (primary)
# ---------------------------------------------------------------------------

class TestUnifiedChannel:
    @pytest.mark.asyncio
    async def test_trade_published_to_unified_channel(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_trade())

        msgs = fake.messages_on(CHANNEL_MARKET_DATA)
        assert len(msgs) == 1
        assert msgs[0]["type"] == "trade"
        assert msgs[0]["symbol"] == "BTCUSDT"

    @pytest.mark.asyncio
    async def test_ticker_published_to_unified_channel(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_ticker())

        msgs = fake.messages_on(CHANNEL_MARKET_DATA)
        assert len(msgs) == 1
        assert msgs[0]["type"] == "ticker"
        assert msgs[0]["price"] == 50100.0

    @pytest.mark.asyncio
    async def test_kline_published_to_unified_channel(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_kline(is_closed=True))

        msgs = fake.messages_on(CHANNEL_MARKET_DATA)
        assert len(msgs) == 1
        assert msgs[0]["type"] == "kline"

    @pytest.mark.asyncio
    async def test_orderbook_published_to_unified_channel(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_orderbook())

        msgs = fake.messages_on(CHANNEL_MARKET_DATA)
        assert len(msgs) == 1
        assert msgs[0]["type"] == "orderbook"

    @pytest.mark.asyncio
    async def test_aggregated_published_to_unified_channel(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_aggregated(make_aggregated())

        msgs = fake.messages_on(CHANNEL_MARKET_DATA)
        assert len(msgs) == 1
        assert msgs[0]["type"] == "indicators"
        assert msgs[0]["sma_7"] == 50020.0

    @pytest.mark.asyncio
    async def test_unified_payload_includes_price(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_trade(price=52000.0))

        msgs = fake.messages_on(CHANNEL_MARKET_DATA)
        assert msgs[0]["price"] == 52000.0


# ---------------------------------------------------------------------------
# Tests: Secondary per-type channels
# ---------------------------------------------------------------------------

class TestTradePublishing:
    @pytest.mark.asyncio
    async def test_trade_published_to_secondary_channel(self):
        pub, fake = make_publisher_with_fake()
        trade = make_trade(symbol="BTCUSDT")
        await pub.publish_event(trade)

        # Should publish to both unified and secondary channels
        assert fake.published_count() == 2
        channels = {ch for ch, _ in fake.published}
        assert CHANNEL_MARKET_DATA in channels
        assert "ot:trades:btcusdt" in channels

    @pytest.mark.asyncio
    async def test_trade_payload_contains_price_and_type(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_trade(price=52000.0))

        _, msg = fake.published[0]
        data = orjson.loads(msg)
        assert data["price"] == 52000.0
        assert data["side"] == "buy"
        assert data["type"] == "trade"

    @pytest.mark.asyncio
    async def test_trade_payload_serialized_as_json(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_trade())

        _, msg = fake.published[0]
        data = orjson.loads(msg)
        assert isinstance(data, dict)
        assert "symbol" in data
        assert "timestamp" in data


class TestTickerPublishing:
    @pytest.mark.asyncio
    async def test_ticker_published_to_secondary_channel(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_ticker(symbol="ETHUSDT"))

        assert fake.published_count() == 2
        channels = {ch for ch, _ in fake.published}
        assert "ot:ticker:ethusdt" in channels

    @pytest.mark.asyncio
    async def test_ticker_payload_contains_stats(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_ticker())

        _, msg = fake.published[0]
        data = orjson.loads(msg)
        assert data["last_price"] == 50100.0
        assert data["volume_24h"] == 10000.0


class TestKlinePublishing:
    @pytest.mark.asyncio
    async def test_closed_kline_published(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_kline(is_closed=True))

        assert fake.published_count() == 2
        channels = {ch for ch, _ in fake.published}
        assert "ot:kline:btcusdt" in channels

    @pytest.mark.asyncio
    async def test_unclosed_kline_not_published(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_kline(is_closed=False))

        # Unclosed klines should not be published
        assert fake.published_count() == 0

    @pytest.mark.asyncio
    async def test_kline_payload_has_ohlcv(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_kline())

        _, msg = fake.published[0]
        data = orjson.loads(msg)
        for field in ["open", "high", "low", "close", "volume"]:
            assert field in data


class TestOrderBookPublishing:
    @pytest.mark.asyncio
    async def test_orderbook_published_to_secondary_channel(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_orderbook(symbol="SOLUSDT"))

        assert fake.published_count() == 2
        channels = {ch for ch, _ in fake.published}
        assert "ot:orderbook:solusdt" in channels

    @pytest.mark.asyncio
    async def test_orderbook_payload_has_depth(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_event(make_orderbook())

        _, msg = fake.published[0]
        data = orjson.loads(msg)
        assert data["best_bid"] == 50000.0
        assert data["best_ask"] == 50001.0
        assert data["spread"] == 1.0


class TestAggregatedPublishing:
    @pytest.mark.asyncio
    async def test_aggregated_published_to_secondary_channel(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_aggregated(make_aggregated(symbol="BTCUSDT"))

        assert fake.published_count() == 2
        channels = {ch for ch, _ in fake.published}
        assert "ot:indicators:btcusdt" in channels

    @pytest.mark.asyncio
    async def test_aggregated_payload_has_indicators(self):
        pub, fake = make_publisher_with_fake()
        await pub.publish_aggregated(make_aggregated())

        _, msg = fake.published[0]
        data = orjson.loads(msg)
        assert data["sma_7"] == 50020.0
        assert data["rsi_14"] == 65.5
        assert data["macd"] == 12.5


# ---------------------------------------------------------------------------
# Tests: Price and ticker caching (ot: prefix)
# ---------------------------------------------------------------------------

class TestPriceCaching:
    @pytest.mark.asyncio
    async def test_cache_latest_price(self):
        pub, fake = make_publisher_with_fake()
        await pub.cache_latest_price("BTCUSDT", 51234.56)

        cached = fake.hashes.get("ot:latest_prices", {})
        assert "BTCUSDT" in cached
        assert b"51234.56" in cached["BTCUSDT"]

    @pytest.mark.asyncio
    async def test_cache_updates_on_new_price(self):
        pub, fake = make_publisher_with_fake()
        await pub.cache_latest_price("BTCUSDT", 50000.0)
        await pub.cache_latest_price("BTCUSDT", 51000.0)

        cached = fake.hashes["ot:latest_prices"]["BTCUSDT"]
        assert b"51000" in cached

    @pytest.mark.asyncio
    async def test_cache_multiple_symbols(self):
        pub, fake = make_publisher_with_fake()
        await pub.cache_latest_price("BTCUSDT", 50000.0)
        await pub.cache_latest_price("ETHUSDT", 3000.0)
        await pub.cache_latest_price("SOLUSDT", 100.0)

        prices = fake.hashes["ot:latest_prices"]
        assert len(prices) == 3


class TestTickerCaching:
    @pytest.mark.asyncio
    async def test_cache_latest_ticker(self):
        pub, fake = make_publisher_with_fake()
        ticker_data = {"last_price": 50100.0, "volume_24h": 10000.0}
        await pub.cache_latest_ticker("BTCUSDT", ticker_data)

        cached_raw = fake.hashes["ot:latest_tickers"]["BTCUSDT"]
        cached = orjson.loads(cached_raw)
        assert cached["last_price"] == 50100.0


# ---------------------------------------------------------------------------
# Tests: No-op when disconnected
# ---------------------------------------------------------------------------

class TestDisconnectedPublisher:
    @pytest.mark.asyncio
    async def test_publish_noop_when_disconnected(self):
        pub = RedisPublisher.__new__(RedisPublisher)
        pub._redis = None

        # Should not raise
        await pub.publish_event(make_trade())
        await pub.publish_aggregated(make_aggregated())
        await pub.cache_latest_price("BTC", 50000.0)
        await pub.cache_latest_ticker("BTC", {})


# ---------------------------------------------------------------------------
# Tests: Multi-symbol pipeline -> Redis flow
# ---------------------------------------------------------------------------

class TestMultiSymbolRedisFlow:
    @pytest.mark.asyncio
    async def test_10_symbols_published_to_unified_and_secondary(self):
        pub, fake = make_publisher_with_fake()
        symbols = [f"TOKEN{i}USDT" for i in range(10)]

        for sym in symbols:
            await pub.publish_event(make_trade(symbol=sym))

        # Each event publishes to unified + secondary = 20 total
        assert fake.published_count() == 20
        # 10 on unified channel
        unified_msgs = fake.messages_on(CHANNEL_MARKET_DATA)
        assert len(unified_msgs) == 10
        # 10 distinct secondary channels
        secondary = {ch for ch, _ in fake.published if ch != CHANNEL_MARKET_DATA}
        assert len(secondary) == 10
        for sym in symbols:
            assert f"ot:trades:{sym.lower()}" in secondary

    @pytest.mark.asyncio
    async def test_mixed_events_all_reach_unified_channel(self):
        pub, fake = make_publisher_with_fake()

        await pub.publish_event(make_trade())
        await pub.publish_event(make_ticker())
        await pub.publish_event(make_kline(is_closed=True))
        await pub.publish_event(make_orderbook())

        unified_msgs = fake.messages_on(CHANNEL_MARKET_DATA)
        types = {m["type"] for m in unified_msgs}
        assert types == {"trade", "ticker", "kline", "orderbook"}
