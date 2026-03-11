"""Tests for market data models."""

from datetime import datetime, timezone

from src.models.market_data import Trade, OrderBookUpdate, Kline, AggregatedKline


def test_trade_to_opensearch_doc():
    trade = Trade(
        symbol="BTCUSDT",
        trade_id="12345",
        price=50000.0,
        quantity=0.5,
        buyer_maker=False,
        timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    doc = trade.to_opensearch_doc()
    assert doc["symbol"] == "BTCUSDT"
    assert doc["price"] == 50000.0
    assert doc["quote_volume"] == 25000.0
    assert doc["side"] == "buy"


def test_trade_seller_maker():
    trade = Trade(
        symbol="ETHUSDT",
        trade_id="67890",
        price=3000.0,
        quantity=1.0,
        buyer_maker=True,
        timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    doc = trade.to_opensearch_doc()
    assert doc["side"] == "sell"


def test_orderbook_spread():
    ob = OrderBookUpdate(
        symbol="BTCUSDT",
        bids=[[50000.0, 1.0], [49999.0, 2.0]],
        asks=[[50001.0, 1.0], [50002.0, 0.5]],
        timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    assert ob.best_bid == 50000.0
    assert ob.best_ask == 50001.0
    assert ob.spread == 1.0


def test_orderbook_empty():
    ob = OrderBookUpdate(
        symbol="BTCUSDT",
        bids=[],
        asks=[],
        timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    assert ob.best_bid is None
    assert ob.spread is None


def test_kline_to_doc():
    kline = Kline(
        symbol="BTCUSDT",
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
        is_closed=True,
    )
    doc = kline.to_opensearch_doc()
    assert doc["interval"] == "1m"
    assert doc["is_closed"] is True
    assert doc["high"] == 50100.0


def test_aggregated_kline_indicators():
    agg = AggregatedKline(
        symbol="BTCUSDT",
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
    )
    doc = agg.to_opensearch_doc()
    assert doc["sma_7"] == 50020.0
    assert doc["rsi_14"] == 65.5
    # None indicators should not be in doc
    assert "macd" not in doc
