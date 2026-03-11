"""Tests for multi-exchange collectors."""

from datetime import datetime, timezone

from src.collectors.multi_exchange import (
    OKXWebSocketCollector,
    BybitWebSocketCollector,
    MultiExchangeCollector,
)


class TestOKXCollector:
    def setup_method(self):
        self.collector = OKXWebSocketCollector(symbols=["btcusdt", "ethusdt"])

    def test_inst_id_conversion(self):
        assert self.collector._to_okx_inst_id("btcusdt") == "BTC-USDT"
        assert self.collector._to_okx_inst_id("ethusdt") == "ETH-USDT"

    def test_inst_id_to_symbol(self):
        assert self.collector._inst_id_to_symbol("BTC-USDT") == "BTCUSDT"

    def test_parse_trade(self):
        data = {
            "instId": "BTC-USDT",
            "tradeId": "12345",
            "px": "50000.5",
            "sz": "0.1",
            "side": "buy",
            "ts": "1704067200000",
        }
        trade = self.collector._parse_trade(data)
        assert trade.symbol == "BTCUSDT"
        assert trade.price == 50000.5
        assert trade.quantity == 0.1
        assert trade.buyer_maker is False
        assert trade.exchange == "okx"

    def test_parse_trade_sell_side(self):
        data = {
            "instId": "ETH-USDT",
            "tradeId": "67890",
            "px": "3000",
            "sz": "1.0",
            "side": "sell",
            "ts": "1704067200000",
        }
        trade = self.collector._parse_trade(data)
        assert trade.buyer_maker is True

    def test_parse_depth(self):
        data = {
            "bids": [["50000", "1.0"], ["49999", "2.0"]],
            "asks": [["50001", "0.5"]],
            "ts": "1704067200000",
        }
        ob = self.collector._parse_depth(data, "BTC-USDT")
        assert ob.symbol == "BTCUSDT"
        assert ob.best_bid == 50000.0
        assert ob.best_ask == 50001.0
        assert ob.exchange == "okx"

    def test_parse_kline(self):
        # OKX candle: [ts, o, h, l, c, vol, volCcy, volCcyQuote, confirm]
        data = [
            "1704067200000", "50000", "50100", "49900", "50050",
            "100", "50000", "5005000", "1",
        ]
        kline = self.collector._parse_kline(data, "BTC-USDT")
        assert kline.symbol == "BTCUSDT"
        assert kline.open == 50000.0
        assert kline.close == 50050.0
        assert kline.is_closed is True
        assert kline.exchange == "okx"

    def test_parse_ticker(self):
        data = {
            "instId": "BTC-USDT",
            "last": "50000",
            "sodUtc0": "49000",
            "high24h": "51000",
            "low24h": "48000",
            "vol24h": "1000",
            "volCcy24h": "50000000",
            "ts": "1704067200000",
        }
        ticker = self.collector._parse_ticker(data)
        assert ticker.symbol == "BTCUSDT"
        assert ticker.last_price == 50000.0
        assert ticker.exchange == "okx"

    def test_parse_message_trade(self):
        msg = {
            "arg": {"channel": "trades", "instId": "BTC-USDT"},
            "data": [{
                "instId": "BTC-USDT",
                "tradeId": "1",
                "px": "50000",
                "sz": "0.1",
                "side": "buy",
                "ts": "1704067200000",
            }],
        }
        events = self.collector._parse_message(msg)
        assert len(events) == 1
        assert events[0].exchange == "okx"

    def test_parse_message_no_data(self):
        assert self.collector._parse_message({"ping": "pong"}) == []


class TestBybitCollector:
    def setup_method(self):
        self.collector = BybitWebSocketCollector(symbols=["btcusdt", "ethusdt"])

    def test_symbol_conversion(self):
        assert self.collector._to_bybit_symbol("btcusdt") == "BTCUSDT"

    def test_parse_trade(self):
        data = {
            "s": "BTCUSDT",
            "i": "12345",
            "p": "50000.5",
            "v": "0.1",
            "S": "Buy",
            "T": "1704067200000",
        }
        trade = self.collector._parse_trade(data)
        assert trade.symbol == "BTCUSDT"
        assert trade.price == 50000.5
        assert trade.buyer_maker is False
        assert trade.exchange == "bybit"

    def test_parse_trade_sell(self):
        data = {
            "s": "BTCUSDT",
            "i": "12345",
            "p": "50000",
            "v": "1.0",
            "S": "Sell",
            "T": "1704067200000",
        }
        trade = self.collector._parse_trade(data)
        assert trade.buyer_maker is True

    def test_parse_depth(self):
        data = {
            "b": [["50000", "1.0"]],
            "a": [["50001", "0.5"]],
            "u": "1704067200000",
        }
        ob = self.collector._parse_depth(data, "BTCUSDT")
        assert ob.symbol == "BTCUSDT"
        assert ob.best_bid == 50000.0
        assert ob.exchange == "bybit"

    def test_parse_kline(self):
        data = {
            "symbol": "BTCUSDT",
            "start": "1704067200000",
            "end": "1704067260000",
            "open": "50000",
            "high": "50100",
            "low": "49900",
            "close": "50050",
            "volume": "100",
            "turnover": "5005000",
            "confirm": True,
        }
        kline = self.collector._parse_kline(data)
        assert kline.symbol == "BTCUSDT"
        assert kline.is_closed is True
        assert kline.exchange == "bybit"

    def test_parse_ticker(self):
        data = {
            "symbol": "BTCUSDT",
            "lastPrice": "50000",
            "prevPrice24h": "49000",
            "price24hPcnt": "0.0204",
            "highPrice24h": "51000",
            "lowPrice24h": "48000",
            "volume24h": "1000",
            "turnover24h": "50000000",
        }
        ticker = self.collector._parse_ticker(data)
        assert ticker.symbol == "BTCUSDT"
        assert ticker.last_price == 50000.0
        assert ticker.price_change == 1000.0
        assert ticker.exchange == "bybit"

    def test_parse_message_trade(self):
        msg = {
            "topic": "publicTrade.BTCUSDT",
            "data": [{
                "s": "BTCUSDT",
                "i": "1",
                "p": "50000",
                "v": "0.1",
                "S": "Buy",
                "T": "1704067200000",
            }],
        }
        events = self.collector._parse_message(msg)
        assert len(events) == 1

    def test_parse_message_no_topic(self):
        assert self.collector._parse_message({"ret_msg": "ok"}) == []


class TestMultiExchangeCollector:
    def test_add_exchange(self):
        multi = MultiExchangeCollector()
        okx = OKXWebSocketCollector(symbols=["btcusdt"])
        bybit = BybitWebSocketCollector(symbols=["btcusdt"])

        multi.add_exchange("okx", okx)
        multi.add_exchange("bybit", bybit)

        assert "okx" in multi.exchange_names
        assert "bybit" in multi.exchange_names
        assert len(multi.exchange_names) == 2
