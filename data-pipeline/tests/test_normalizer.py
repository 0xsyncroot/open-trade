"""Tests for data normalization."""

from datetime import datetime, timezone

from src.models.market_data import Trade, OrderBookUpdate
from src.processors.normalizer import DataNormalizer


class TestDataNormalizer:
    def setup_method(self):
        self.normalizer = DataNormalizer()

    def test_normalize_trade(self):
        trade = Trade(
            symbol="BTCUSDT",
            trade_id="1",
            price=50000.0,
            quantity=1.0,
            buyer_maker=False,
            timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        doc = self.normalizer.normalize(trade)
        assert doc["unified_symbol"] == "BTC/USDT"
        assert doc["event_type"] == "trade"

    def test_normalize_orderbook(self):
        ob = OrderBookUpdate(
            symbol="ETHUSDT",
            bids=[[3000.0, 1.0]],
            asks=[[3001.0, 1.0]],
            timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        doc = self.normalizer.normalize(ob)
        assert doc["unified_symbol"] == "ETH/USDT"
        assert doc["event_type"] == "orderbook"

    def test_get_index_name_trade(self):
        trade = Trade(
            symbol="BTCUSDT",
            trade_id="1",
            price=50000.0,
            quantity=1.0,
            buyer_maker=False,
            timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        index = self.normalizer.get_index_name(trade)
        assert index.startswith("open-trade-trades-")

    def test_get_index_name_kline(self):
        from src.models.market_data import Kline

        kline = Kline(
            symbol="BTCUSDT",
            interval="1m",
            open_time=datetime(2024, 1, 1, tzinfo=timezone.utc),
            close_time=datetime(2024, 1, 1, 0, 1, tzinfo=timezone.utc),
            open=50000.0,
            high=50100.0,
            low=49900.0,
            close=50050.0,
            volume=100.0,
            quote_volume=5000000.0,
            trades_count=500,
            is_closed=True,
        )
        assert self.normalizer.get_index_name(kline) == "open-trade-klines-1m"

    def test_unknown_symbol_passthrough(self):
        trade = Trade(
            symbol="NEWCOINUSDT",
            trade_id="1",
            price=1.0,
            quantity=100.0,
            buyer_maker=False,
            timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        doc = self.normalizer.normalize(trade)
        assert doc["unified_symbol"] == "NEWCOINUSDT"
