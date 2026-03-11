"""Multi-exchange WebSocket collector supporting Binance, OKX, and Bybit.

Provides a unified MultiExchangeCollector that runs multiple exchange
collectors concurrently and merges their event streams into a single queue.
"""

import asyncio
from datetime import datetime, timezone

import orjson
import structlog
import websockets
from websockets.exceptions import ConnectionClosed

from ..models.market_data import Trade, OrderBookUpdate, Kline, TickerUpdate
from .base import BaseCollector, MarketEvent

logger = structlog.get_logger()


class ExchangeWebSocketBase(BaseCollector):
    """Base class for exchange-specific WebSocket collectors with shared reconnect logic."""

    exchange_name: str = "unknown"

    def __init__(self, symbols: list[str], ws_url: str, reconnect_delay: float = 5.0,
                 max_reconnect_attempts: int = 10, ping_interval: float = 20.0):
        super().__init__(symbols)
        self.ws_url = ws_url
        self.reconnect_delay = reconnect_delay
        self.max_reconnect_attempts = max_reconnect_attempts
        self.ping_interval = ping_interval
        self._ws = None
        self._reconnect_count = 0

    async def disconnect(self) -> None:
        if self._ws:
            await self._ws.close()
            self._ws = None

    async def _reconnect(self) -> None:
        self._reconnect_count += 1
        if self._reconnect_count > self.max_reconnect_attempts:
            logger.error(f"{self.exchange_name}.max_reconnects_exceeded")
            self._running = False
            return

        delay = min(self.reconnect_delay * (2 ** (self._reconnect_count - 1)), 60)
        logger.warning(f"{self.exchange_name}.reconnecting",
                       attempt=self._reconnect_count, delay=delay)
        await asyncio.sleep(delay)
        try:
            await self.connect()
        except Exception as e:
            logger.error(f"{self.exchange_name}.reconnect_failed", error=str(e))
            await self._reconnect()

    async def _listen(self) -> None:
        while self._running:
            try:
                if not self._ws:
                    await self._reconnect()
                    continue

                raw = await self._ws.recv()
                msg = orjson.loads(raw)
                events = self._parse_message(msg)
                for event in events:
                    try:
                        self._queue.put_nowait(event)
                    except asyncio.QueueFull:
                        logger.warning(f"{self.exchange_name}.queue_full")

            except ConnectionClosed:
                logger.warning(f"{self.exchange_name}.connection_closed")
                self._ws = None
                await self._reconnect()
            except Exception as e:
                logger.error(f"{self.exchange_name}.listen_error", error=str(e))
                await asyncio.sleep(0.1)

    def _parse_message(self, msg: dict) -> list[MarketEvent]:
        """Parse a raw WebSocket message. Returns list of events (may be empty)."""
        return []


class OKXWebSocketCollector(ExchangeWebSocketBase):
    """Collects real-time market data from OKX via WebSocket.

    OKX WebSocket API: wss://ws.okx.com:8443/ws/v5/public
    Channels: trades, books5, candle1m, tickers
    """

    exchange_name = "okx"

    def __init__(self, symbols: list[str],
                 ws_url: str = "wss://ws.okx.com:8443/ws/v5/public", **kwargs):
        super().__init__(symbols, ws_url, **kwargs)

    def _to_okx_inst_id(self, symbol: str) -> str:
        """Convert 'btcusdt' -> 'BTC-USDT' for OKX."""
        s = symbol.upper()
        if s.endswith("USDT"):
            base = s[:-4]
            return f"{base}-USDT"
        return s

    async def connect(self) -> None:
        self._ws = await websockets.connect(
            self.ws_url,
            ping_interval=self.ping_interval,
            ping_timeout=10,
            close_timeout=5,
        )
        self._reconnect_count = 0

        # Subscribe to channels
        inst_ids = [self._to_okx_inst_id(s) for s in self.symbols]
        subscribe_msg = {
            "op": "subscribe",
            "args": [],
        }
        for inst_id in inst_ids:
            subscribe_msg["args"].extend([
                {"channel": "trades", "instId": inst_id},
                {"channel": "books5", "instId": inst_id},
                {"channel": "candle1m", "instId": inst_id},
                {"channel": "tickers", "instId": inst_id},
            ])
        await self._ws.send(orjson.dumps(subscribe_msg))
        logger.info("okx.connected", symbols_count=len(self.symbols))

    def _parse_message(self, msg: dict) -> list[MarketEvent]:
        if "data" not in msg or "arg" not in msg:
            return []

        channel = msg["arg"].get("channel", "")
        data_list = msg["data"]
        events = []

        try:
            for data in data_list:
                if channel == "trades":
                    events.append(self._parse_trade(data))
                elif channel == "books5":
                    events.append(self._parse_depth(data, msg["arg"].get("instId", "")))
                elif channel.startswith("candle"):
                    events.append(self._parse_kline(data, msg["arg"].get("instId", "")))
                elif channel == "tickers":
                    events.append(self._parse_ticker(data))
        except Exception as e:
            logger.warning("okx.parse_error", channel=channel, error=str(e))

        return events

    def _inst_id_to_symbol(self, inst_id: str) -> str:
        """Convert 'BTC-USDT' -> 'BTCUSDT'."""
        return inst_id.replace("-", "")

    def _parse_trade(self, data: dict) -> Trade:
        return Trade(
            symbol=self._inst_id_to_symbol(data["instId"]),
            trade_id=str(data["tradeId"]),
            price=float(data["px"]),
            quantity=float(data["sz"]),
            buyer_maker=data["side"] == "sell",
            timestamp=datetime.fromtimestamp(int(data["ts"]) / 1000, tz=timezone.utc),
            exchange="okx",
        )

    def _parse_depth(self, data: dict, inst_id: str) -> OrderBookUpdate:
        return OrderBookUpdate(
            symbol=self._inst_id_to_symbol(inst_id),
            bids=[[float(b[0]), float(b[1])] for b in data.get("bids", [])],
            asks=[[float(a[0]), float(a[1])] for a in data.get("asks", [])],
            timestamp=datetime.fromtimestamp(int(data["ts"]) / 1000, tz=timezone.utc),
            exchange="okx",
        )

    def _parse_kline(self, data: dict, inst_id: str) -> Kline:
        # OKX candle data is a list: [ts, o, h, l, c, vol, volCcy, volCcyQuote, confirm]
        return Kline(
            symbol=self._inst_id_to_symbol(inst_id),
            interval="1m",
            open_time=datetime.fromtimestamp(int(data[0]) / 1000, tz=timezone.utc),
            close_time=datetime.fromtimestamp(int(data[0]) / 1000 + 60, tz=timezone.utc),
            open=float(data[1]),
            high=float(data[2]),
            low=float(data[3]),
            close=float(data[4]),
            volume=float(data[5]),
            quote_volume=float(data[7]) if len(data) > 7 else 0.0,
            trades_count=0,
            is_closed=data[8] == "1" if len(data) > 8 else False,
            exchange="okx",
        )

    def _parse_ticker(self, data: dict) -> TickerUpdate:
        return TickerUpdate(
            symbol=self._inst_id_to_symbol(data["instId"]),
            price_change=float(data.get("sodUtc0", 0)) - float(data.get("last", 0)),
            price_change_pct=(
                ((float(data["last"]) - float(data["sodUtc0"])) / float(data["sodUtc0"]) * 100)
                if float(data.get("sodUtc0", 0)) != 0 else 0.0
            ),
            last_price=float(data["last"]),
            high_24h=float(data.get("high24h", 0)),
            low_24h=float(data.get("low24h", 0)),
            volume_24h=float(data.get("vol24h", 0)),
            quote_volume_24h=float(data.get("volCcy24h", 0)),
            timestamp=datetime.fromtimestamp(int(data["ts"]) / 1000, tz=timezone.utc),
            exchange="okx",
        )


class BybitWebSocketCollector(ExchangeWebSocketBase):
    """Collects real-time market data from Bybit via WebSocket.

    Bybit WebSocket API: wss://stream.bybit.com/v5/public/spot
    Topics: publicTrade, orderbook.1, kline.1, tickers
    """

    exchange_name = "bybit"

    def __init__(self, symbols: list[str],
                 ws_url: str = "wss://stream.bybit.com/v5/public/spot", **kwargs):
        super().__init__(symbols, ws_url, **kwargs)

    def _to_bybit_symbol(self, symbol: str) -> str:
        """Convert 'btcusdt' -> 'BTCUSDT' for Bybit."""
        return symbol.upper()

    async def connect(self) -> None:
        self._ws = await websockets.connect(
            self.ws_url,
            ping_interval=self.ping_interval,
            ping_timeout=10,
            close_timeout=5,
        )
        self._reconnect_count = 0

        bybit_symbols = [self._to_bybit_symbol(s) for s in self.symbols]
        args = []
        for sym in bybit_symbols:
            args.extend([
                f"publicTrade.{sym}",
                f"orderbook.1.{sym}",
                f"kline.1.{sym}",
                f"tickers.{sym}",
            ])

        subscribe_msg = {"op": "subscribe", "args": args}
        await self._ws.send(orjson.dumps(subscribe_msg))
        logger.info("bybit.connected", symbols_count=len(self.symbols))

    def _parse_message(self, msg: dict) -> list[MarketEvent]:
        topic = msg.get("topic", "")
        data = msg.get("data", None)
        if not topic or data is None:
            return []

        events = []
        try:
            if topic.startswith("publicTrade."):
                data_list = data if isinstance(data, list) else [data]
                for d in data_list:
                    events.append(self._parse_trade(d))
            elif topic.startswith("orderbook."):
                symbol = topic.split(".")[-1]
                events.append(self._parse_depth(data, symbol))
            elif topic.startswith("kline."):
                data_list = data if isinstance(data, list) else [data]
                for d in data_list:
                    events.append(self._parse_kline(d))
            elif topic.startswith("tickers."):
                events.append(self._parse_ticker(data))
        except Exception as e:
            logger.warning("bybit.parse_error", topic=topic, error=str(e))

        return events

    def _parse_trade(self, data: dict) -> Trade:
        return Trade(
            symbol=data["s"],
            trade_id=str(data["i"]),
            price=float(data["p"]),
            quantity=float(data["v"]),
            buyer_maker=data["S"] == "Sell",
            timestamp=datetime.fromtimestamp(int(data["T"]) / 1000, tz=timezone.utc),
            exchange="bybit",
        )

    def _parse_depth(self, data: dict, symbol: str) -> OrderBookUpdate:
        return OrderBookUpdate(
            symbol=symbol,
            bids=[[float(b[0]), float(b[1])] for b in data.get("b", [])],
            asks=[[float(a[0]), float(a[1])] for a in data.get("a", [])],
            timestamp=datetime.fromtimestamp(int(data["u"]) / 1000, tz=timezone.utc)
                if "u" in data else datetime.now(tz=timezone.utc),
            exchange="bybit",
        )

    def _parse_kline(self, data: dict) -> Kline:
        return Kline(
            symbol=data.get("symbol", ""),
            interval="1m",
            open_time=datetime.fromtimestamp(int(data["start"]) / 1000, tz=timezone.utc),
            close_time=datetime.fromtimestamp(int(data["end"]) / 1000, tz=timezone.utc),
            open=float(data["open"]),
            high=float(data["high"]),
            low=float(data["low"]),
            close=float(data["close"]),
            volume=float(data["volume"]),
            quote_volume=float(data.get("turnover", 0)),
            trades_count=0,
            is_closed=data.get("confirm", False),
            exchange="bybit",
        )

    def _parse_ticker(self, data: dict) -> TickerUpdate:
        last = float(data.get("lastPrice", 0))
        prev = float(data.get("prevPrice24h", 0))
        return TickerUpdate(
            symbol=data["symbol"],
            price_change=last - prev if prev else 0.0,
            price_change_pct=float(data.get("price24hPcnt", 0)) * 100,
            last_price=last,
            high_24h=float(data.get("highPrice24h", 0)),
            low_24h=float(data.get("lowPrice24h", 0)),
            volume_24h=float(data.get("volume24h", 0)),
            quote_volume_24h=float(data.get("turnover24h", 0)),
            timestamp=datetime.now(tz=timezone.utc),
            exchange="bybit",
        )


class MultiExchangeCollector:
    """Aggregates multiple exchange collectors into a unified event stream.

    Runs all exchange collectors concurrently and merges their event queues
    into a single output stream for the pipeline to consume.

    Usage:
        collector = MultiExchangeCollector(symbols=["btcusdt", "ethusdt"])
        collector.add_exchange("binance", BinanceWebSocketCollector(settings))
        collector.add_exchange("okx", OKXWebSocketCollector(symbols))
        collector.add_exchange("bybit", BybitWebSocketCollector(symbols))

        await collector.start()
        async for event in collector.events():
            process(event)
    """

    def __init__(self):
        self._collectors: dict[str, BaseCollector] = {}
        self._merged_queue: asyncio.Queue[MarketEvent] = asyncio.Queue(maxsize=50000)
        self._running = False
        self._relay_tasks: list[asyncio.Task] = []

    def add_exchange(self, name: str, collector: BaseCollector) -> None:
        self._collectors[name] = collector

    async def start(self) -> None:
        self._running = True
        for name, collector in self._collectors.items():
            await collector.start()
            task = asyncio.create_task(self._relay(name, collector))
            self._relay_tasks.append(task)
        logger.info("multi_exchange.started", exchanges=list(self._collectors.keys()))

    async def stop(self) -> None:
        self._running = False
        for task in self._relay_tasks:
            task.cancel()
        for collector in self._collectors.values():
            await collector.stop()
        self._relay_tasks.clear()
        logger.info("multi_exchange.stopped")

    async def _relay(self, name: str, collector: BaseCollector) -> None:
        """Relay events from a single collector into the merged queue."""
        try:
            async for event in collector.events():
                if not self._running:
                    break
                try:
                    self._merged_queue.put_nowait(event)
                except asyncio.QueueFull:
                    logger.warning("multi_exchange.merged_queue_full", exchange=name)
        except asyncio.CancelledError:
            pass

    async def events(self):
        """Yield merged events from all exchanges."""
        while self._running:
            try:
                event = await asyncio.wait_for(self._merged_queue.get(), timeout=1.0)
                yield event
            except asyncio.TimeoutError:
                continue

    @property
    def exchange_names(self) -> list[str]:
        return list(self._collectors.keys())
