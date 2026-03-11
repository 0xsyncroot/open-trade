"""Integration tests: Collector -> Normalizer -> BatchProcessor -> OpenSearch indexing.

Tests the full data flow from raw exchange events through normalization,
batching, and indexing preparation. Uses a mock OpenSearch indexer to capture
what would be sent to OpenSearch without requiring a running cluster.
"""

import sys
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, patch

import pytest
import numpy as np

sys.path.insert(0, "/root/develop/open-trade/data-pipeline")

from src.models.market_data import Trade, OrderBookUpdate, Kline, TickerUpdate, AggregatedKline
from src.processors.normalizer import DataNormalizer
from src.processors.batch_processor import BatchProcessor
from src.aggregation.kline_aggregator import KlineAggregator
from src.indexing.opensearch_client import OpenSearchIndexer
from src.indexing.index_templates import ALL_TEMPLATES
from src.config.settings import PipelineSettings, OpenSearchSettings


# ---------------------------------------------------------------------------
# Fake OpenSearch indexer that captures indexed documents in memory
# ---------------------------------------------------------------------------

class FakeOpenSearchIndexer:
    """In-memory indexer that records all bulk_index calls for assertions."""

    def __init__(self):
        self.indexed: dict[str, list[dict]] = {}
        self.template_names: list[str] = []
        self.connected = False

    async def connect(self):
        self.connected = True

    async def close(self):
        self.connected = False

    async def setup_templates(self):
        self.template_names = list(ALL_TEMPLATES.keys())

    async def bulk_index(self, index: str, documents: list[dict]) -> dict:
        if index not in self.indexed:
            self.indexed[index] = []
        self.indexed[index].extend(documents)
        return {"indexed": len(documents), "errors": 0}

    def total_docs(self) -> int:
        return sum(len(docs) for docs in self.indexed.values())

    def docs_for_index(self, index: str) -> list[dict]:
        return self.indexed.get(index, [])

    def index_names(self) -> list[str]:
        return list(self.indexed.keys())


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_trade(symbol: str = "BTCUSDT", price: float = 50000.0,
               minute: int = 0) -> Trade:
    return Trade(
        symbol=symbol,
        trade_id=f"t_{minute}",
        price=price,
        quantity=0.1,
        buyer_maker=False,
        timestamp=datetime(2024, 1, 1, 0, minute, tzinfo=timezone.utc),
    )


def make_kline(symbol: str = "BTCUSDT", close: float = 50000.0,
               minute: int = 0, is_closed: bool = True) -> Kline:
    base = datetime(2024, 1, 1, 0, minute, tzinfo=timezone.utc)
    return Kline(
        symbol=symbol,
        interval="1m",
        open_time=base,
        close_time=base + timedelta(minutes=1),
        open=close - 10,
        high=close + 20,
        low=close - 20,
        close=close,
        volume=100.0,
        quote_volume=close * 100,
        trades_count=50,
        is_closed=is_closed,
    )


def make_ticker(symbol: str = "BTCUSDT", minute: int = 0) -> TickerUpdate:
    return TickerUpdate(
        symbol=symbol,
        price_change=100.0,
        price_change_pct=0.2,
        last_price=50100.0,
        high_24h=51000.0,
        low_24h=49000.0,
        volume_24h=10000.0,
        quote_volume_24h=500000000.0,
        timestamp=datetime(2024, 1, 1, 0, minute, tzinfo=timezone.utc),
    )


def make_orderbook(symbol: str = "BTCUSDT", minute: int = 0) -> OrderBookUpdate:
    return OrderBookUpdate(
        symbol=symbol,
        bids=[[50000.0, 1.0], [49999.0, 2.0], [49998.0, 3.0]],
        asks=[[50001.0, 0.5], [50002.0, 1.0], [50003.0, 1.5]],
        timestamp=datetime(2024, 1, 1, 0, minute, tzinfo=timezone.utc),
    )


# ---------------------------------------------------------------------------
# Tests: Trade flow collector -> normalizer -> batch -> OpenSearch
# ---------------------------------------------------------------------------

class TestTradeFlowToOpenSearch:
    """Test trade events flowing through the full pipeline to OpenSearch."""

    def test_trades_indexed_with_correct_schema(self):
        normalizer = DataNormalizer()
        trade = make_trade()
        doc = normalizer.normalize(trade)

        assert doc["symbol"] == "BTCUSDT"
        assert doc["unified_symbol"] == "BTC/USDT"
        assert doc["event_type"] == "trade"
        assert doc["price"] == 50000.0
        assert doc["side"] == "buy"
        assert "timestamp" in doc

    def test_trades_routed_to_date_based_index(self):
        normalizer = DataNormalizer()
        trade = make_trade()
        index = normalizer.get_index_name(trade)
        assert index.startswith("open-trade-trades-")
        # Should contain a date pattern
        date_part = index.replace("open-trade-trades-", "")
        assert len(date_part.split(".")) == 3  # YYYY.MM.DD

    @pytest.mark.asyncio
    async def test_batch_trades_to_opensearch(self):
        normalizer = DataNormalizer()
        settings = PipelineSettings(batch_size=5, flush_interval=60.0)
        processor = BatchProcessor(settings, normalizer)
        indexer = FakeOpenSearchIndexer()

        for i in range(12):
            trade = make_trade(price=50000.0 + i, minute=i)
            batches = processor.add(trade)
            if batches:
                for index, docs in batches:
                    await indexer.bulk_index(index, docs)

        # Flush remaining
        for index, docs in processor.flush_all():
            await indexer.bulk_index(index, docs)

        assert indexer.total_docs() == 12
        # All should go to trade index
        for idx_name in indexer.index_names():
            assert "trades" in idx_name

    @pytest.mark.asyncio
    async def test_multi_symbol_trades_same_index(self):
        """Trades from different symbols on same day go to same date index."""
        normalizer = DataNormalizer()
        settings = PipelineSettings(batch_size=100)
        processor = BatchProcessor(settings, normalizer)
        indexer = FakeOpenSearchIndexer()

        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
        for i, symbol in enumerate(symbols):
            trade = make_trade(symbol=symbol, minute=i)
            processor.add(trade)

        for index, docs in processor.flush_all():
            await indexer.bulk_index(index, docs)

        # All 3 trades should be in 1 index (same date)
        assert indexer.total_docs() == 3
        assert len(indexer.index_names()) == 1


class TestKlineFlowToOpenSearch:
    """Test kline events -> aggregation -> indicators -> OpenSearch."""

    def test_klines_routed_to_interval_index(self):
        normalizer = DataNormalizer()
        kline = make_kline()
        index = normalizer.get_index_name(kline)
        assert index == "open-trade-klines-1m"

    @pytest.mark.asyncio
    async def test_raw_and_aggregated_klines_indexed(self):
        """Both raw klines and aggregated klines with indicators are indexed."""
        normalizer = DataNormalizer()
        settings = PipelineSettings(batch_size=100)
        processor = BatchProcessor(settings, normalizer)
        aggregator = KlineAggregator(window_size=50)
        indexer = FakeOpenSearchIndexer()

        for i in range(50):
            price = 50000.0 + i * 10
            kline = make_kline(close=price, minute=i)

            # Raw kline through batch processor
            processor.add(kline)

            # Aggregated kline with indicators
            aggregated = aggregator.process(kline)
            if aggregated:
                doc = aggregated.to_opensearch_doc()
                doc["event_type"] = "aggregated_kline"
                await indexer.bulk_index(f"open-trade-indicators-{kline.interval}", [doc])

        # Flush raw klines
        for index, docs in processor.flush_all():
            await indexer.bulk_index(index, docs)

        # Should have both raw klines and indicator docs
        assert "open-trade-klines-1m" in indexer.index_names()
        assert "open-trade-indicators-1m" in indexer.index_names()

        raw_count = len(indexer.docs_for_index("open-trade-klines-1m"))
        assert raw_count == 50

        indicator_count = len(indexer.docs_for_index("open-trade-indicators-1m"))
        assert indicator_count == 50

    @pytest.mark.asyncio
    async def test_aggregated_klines_contain_indicators(self):
        aggregator = KlineAggregator(window_size=100)
        indexer = FakeOpenSearchIndexer()

        for i in range(40):
            price = 50000.0 + i * 15
            kline = make_kline(close=price, minute=i)
            aggregated = aggregator.process(kline)
            if aggregated:
                await indexer.bulk_index("open-trade-indicators-1m",
                                         [aggregated.to_opensearch_doc()])

        docs = indexer.docs_for_index("open-trade-indicators-1m")
        last_doc = docs[-1]

        # Last doc should have indicators (enough data by bar 40)
        assert "sma_7" in last_doc
        assert "rsi_14" in last_doc

    def test_unclosed_klines_not_aggregated(self):
        aggregator = KlineAggregator(window_size=100)
        kline = make_kline(is_closed=False)
        result = aggregator.process(kline)
        assert result is None


class TestOrderBookFlowToOpenSearch:
    def test_orderbook_indexed_with_spread(self):
        normalizer = DataNormalizer()
        ob = make_orderbook()
        doc = normalizer.normalize(ob)

        assert doc["event_type"] == "orderbook"
        assert doc["best_bid"] == 50000.0
        assert doc["best_ask"] == 50001.0
        assert doc["spread"] == 1.0
        assert doc["bid_depth"] == 6.0  # 1+2+3
        assert doc["ask_depth"] == 3.0  # 0.5+1+1.5

    def test_orderbook_routed_to_date_index(self):
        normalizer = DataNormalizer()
        ob = make_orderbook()
        index = normalizer.get_index_name(ob)
        assert index.startswith("open-trade-orderbook-")


class TestTickerFlowToOpenSearch:
    def test_ticker_indexed_correctly(self):
        normalizer = DataNormalizer()
        ticker = make_ticker()
        doc = normalizer.normalize(ticker)

        assert doc["event_type"] == "ticker"
        assert doc["last_price"] == 50100.0
        assert doc["volume_24h"] == 10000.0
        assert doc["unified_symbol"] == "BTC/USDT"

    def test_ticker_routed_to_date_index(self):
        normalizer = DataNormalizer()
        ticker = make_ticker()
        index = normalizer.get_index_name(ticker)
        assert index.startswith("open-trade-tickers-")


class TestMixedEventFlow:
    """Test mixed event types flowing through a single batch processor."""

    @pytest.mark.asyncio
    async def test_mixed_events_routed_to_correct_indices(self):
        normalizer = DataNormalizer()
        settings = PipelineSettings(batch_size=100)
        processor = BatchProcessor(settings, normalizer)
        indexer = FakeOpenSearchIndexer()

        # Feed one of each type
        processor.add(make_trade(minute=0))
        processor.add(make_kline(minute=1))
        processor.add(make_ticker(minute=2))
        processor.add(make_orderbook(minute=3))

        for index, docs in processor.flush_all():
            await indexer.bulk_index(index, docs)

        assert indexer.total_docs() == 4

        idx_names = indexer.index_names()
        has_trades = any("trades" in n for n in idx_names)
        has_klines = any("klines" in n for n in idx_names)
        has_tickers = any("tickers" in n for n in idx_names)
        has_orderbook = any("orderbook" in n for n in idx_names)

        assert has_trades
        assert has_klines
        assert has_tickers
        assert has_orderbook


class TestIndexTemplates:
    """Verify index template definitions."""

    def test_all_templates_defined(self):
        assert "open-trade-trades-template" in ALL_TEMPLATES
        assert "open-trade-orderbook-template" in ALL_TEMPLATES
        assert "open-trade-klines-template" in ALL_TEMPLATES
        assert "open-trade-tickers-template" in ALL_TEMPLATES
        assert "open-trade-indicators-template" in ALL_TEMPLATES

    def test_trade_template_has_required_fields(self):
        template = ALL_TEMPLATES["open-trade-trades-template"]
        props = template["template"]["mappings"]["properties"]
        required = ["symbol", "trade_id", "price", "quantity", "side", "timestamp", "exchange"]
        for field in required:
            assert field in props

    def test_indicator_template_has_technical_fields(self):
        template = ALL_TEMPLATES["open-trade-indicators-template"]
        props = template["template"]["mappings"]["properties"]
        indicators = [
            "sma_7", "sma_25", "sma_99", "ema_12", "ema_26",
            "rsi_14", "macd", "macd_signal", "macd_histogram",
            "bollinger_upper", "bollinger_middle", "bollinger_lower",
            "atr_14", "obv", "vwap",
        ]
        for field in indicators:
            assert field in props, f"Missing indicator field: {field}"
            assert props[field]["type"] == "double"

    def test_templates_use_open_trade_prefix(self):
        for name, template in ALL_TEMPLATES.items():
            patterns = template["index_patterns"]
            for pattern in patterns:
                assert pattern.startswith("open-trade-"), (
                    f"Template {name} pattern {pattern} doesn't use open-trade- prefix"
                )


class TestBulkIndexErrorHandling:
    """Test error resilience in OpenSearch indexing."""

    @pytest.mark.asyncio
    async def test_empty_batch_returns_zero(self):
        indexer = FakeOpenSearchIndexer()
        result = await indexer.bulk_index("test-index", [])
        assert result["indexed"] == 0

    @pytest.mark.asyncio
    async def test_batch_processor_flush_after_no_events(self):
        normalizer = DataNormalizer()
        settings = PipelineSettings(batch_size=100)
        processor = BatchProcessor(settings, normalizer)

        result = processor.flush_all()
        assert result == []
