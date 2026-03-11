"""Binance WebSocket collector for real-time market data."""

import asyncio
from datetime import datetime, timezone

import orjson
import structlog
import websockets
from websockets.exceptions import ConnectionClosed

from ..config.settings import ExchangeSettings
from ..models.market_data import Trade, OrderBookUpdate, Kline, TickerUpdate
from .base import BaseCollector

logger = structlog.get_logger()


class BinanceWebSocketCollector(BaseCollector):
    """Collects real-time market data from Binance via WebSocket streams."""

    def __init__(self, settings: ExchangeSettings):
        super().__init__(settings.symbols)
        self.settings = settings
        self._ws = None
        self._reconnect_count = 0

    def _build_stream_url(self) -> str:
        """Build combined stream URL for all symbols and stream types."""
        streams = []
        for symbol in self.symbols:
            s = symbol.lower()
            streams.append(f"{s}@trade")
            streams.append(f"{s}@depth20@100ms")
            streams.append(f"{s}@kline_1m")
            streams.append(f"{s}@ticker")
        stream_path = "/".join(streams)
        base = self.settings.binance_ws_url.replace("/ws", "/stream")
        return f"{base}?streams={stream_path}"

    async def connect(self) -> None:
        url = self._build_stream_url()
        self._ws = await websockets.connect(
            url,
            ping_interval=self.settings.ping_interval,
            ping_timeout=10,
            close_timeout=5,
        )
        self._reconnect_count = 0
        logger.info("binance.connected", symbols_count=len(self.symbols))

    async def disconnect(self) -> None:
        if self._ws:
            await self._ws.close()
            self._ws = None

    async def _reconnect(self) -> None:
        """Reconnect with exponential backoff."""
        self._reconnect_count += 1
        if self._reconnect_count > self.settings.max_reconnect_attempts:
            logger.error("binance.max_reconnects_exceeded")
            self._running = False
            return

        delay = min(self.settings.reconnect_delay * (2 ** (self._reconnect_count - 1)), 60)
        logger.warning("binance.reconnecting", attempt=self._reconnect_count, delay=delay)
        await asyncio.sleep(delay)
        try:
            await self.connect()
        except Exception as e:
            logger.error("binance.reconnect_failed", error=str(e))
            await self._reconnect()

    async def _listen(self) -> None:
        """Main listen loop that processes incoming WebSocket messages."""
        while self._running:
            try:
                if not self._ws:
                    await self._reconnect()
                    continue

                raw = await self._ws.recv()
                msg = orjson.loads(raw)

                if "stream" not in msg or "data" not in msg:
                    continue

                stream = msg["stream"]
                data = msg["data"]

                event = self._parse_event(stream, data)
                if event:
                    try:
                        self._queue.put_nowait(event)
                    except asyncio.QueueFull:
                        logger.warning("binance.queue_full", dropping=stream)

            except ConnectionClosed:
                logger.warning("binance.connection_closed")
                self._ws = None
                await self._reconnect()
            except Exception as e:
                logger.error("binance.listen_error", error=str(e))
                await asyncio.sleep(0.1)

    def _parse_event(self, stream: str, data: dict):
        """Parse a WebSocket message into a typed market event."""
        try:
            if "@trade" in stream:
                return self._parse_trade(data)
            elif "@depth" in stream:
                return self._parse_depth(data)
            elif "@kline" in stream:
                return self._parse_kline(data)
            elif "@ticker" in stream:
                return self._parse_ticker(data)
        except Exception as e:
            logger.warning("binance.parse_error", stream=stream, error=str(e))
        return None

    def _parse_trade(self, data: dict) -> Trade:
        return Trade(
            symbol=data["s"],
            trade_id=str(data["t"]),
            price=float(data["p"]),
            quantity=float(data["q"]),
            buyer_maker=data["m"],
            timestamp=datetime.fromtimestamp(data["T"] / 1000, tz=timezone.utc),
        )

    def _parse_depth(self, data: dict) -> OrderBookUpdate:
        return OrderBookUpdate(
            symbol=data.get("s", ""),
            bids=[[float(p), float(q)] for p, q in data.get("bids", [])],
            asks=[[float(p), float(q)] for p, q in data.get("asks", [])],
            timestamp=datetime.now(tz=timezone.utc),
        )

    def _parse_kline(self, data: dict) -> Kline:
        k = data["k"]
        return Kline(
            symbol=k["s"],
            interval=k["i"],
            open_time=datetime.fromtimestamp(k["t"] / 1000, tz=timezone.utc),
            close_time=datetime.fromtimestamp(k["T"] / 1000, tz=timezone.utc),
            open=float(k["o"]),
            high=float(k["h"]),
            low=float(k["l"]),
            close=float(k["c"]),
            volume=float(k["v"]),
            quote_volume=float(k["q"]),
            trades_count=k["n"],
            is_closed=k["x"],
        )

    def _parse_ticker(self, data: dict) -> TickerUpdate:
        return TickerUpdate(
            symbol=data["s"],
            price_change=float(data["p"]),
            price_change_pct=float(data["P"]),
            last_price=float(data["c"]),
            high_24h=float(data["h"]),
            low_24h=float(data["l"]),
            volume_24h=float(data["v"]),
            quote_volume_24h=float(data["q"]),
            timestamp=datetime.fromtimestamp(data["E"] / 1000, tz=timezone.utc),
        )
