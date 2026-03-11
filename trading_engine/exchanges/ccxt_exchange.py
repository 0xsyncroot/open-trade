"""CCXT-based exchange connector supporting Binance, OKX, Bybit, etc."""

from typing import Any

import ccxt.async_support as ccxt
import structlog

from config.settings import ExchangeConfig
from trading_engine.core.models import Order, OrderType, map_order_type_to_ccxt
from trading_engine.exchanges.base import BaseExchange

logger = structlog.get_logger(__name__)

# Supported exchanges via CCXT
SUPPORTED_EXCHANGES = {
    "binance": ccxt.binance,
    "okx": ccxt.okx,
    "bybit": ccxt.bybit,
}


class CCXTExchange(BaseExchange):
    """Exchange connector using the CCXT library."""

    def __init__(self, config: ExchangeConfig) -> None:
        self.config = config
        self._exchange: ccxt.Exchange | None = None

    def _create_exchange(self) -> ccxt.Exchange:
        exchange_cls = SUPPORTED_EXCHANGES.get(self.config.name)
        if exchange_cls is None:
            raise ValueError(
                f"Unsupported exchange: {self.config.name}. "
                f"Supported: {list(SUPPORTED_EXCHANGES.keys())}"
            )

        options: dict[str, Any] = {
            "apiKey": self.config.api_key,
            "secret": self.config.api_secret,
            "enableRateLimit": True,
            "rateLimit": int(60_000 / self.config.rate_limit),  # ms between requests
        }

        if self.config.testnet:
            options["sandbox"] = True

        return exchange_cls(options)

    @property
    def exchange(self) -> ccxt.Exchange:
        if self._exchange is None:
            raise RuntimeError("Exchange not connected. Call connect() first.")
        return self._exchange

    async def connect(self) -> None:
        self._exchange = self._create_exchange()
        await self.exchange.load_markets()
        logger.info("ccxt_connected", exchange=self.config.name, testnet=self.config.testnet)

    async def disconnect(self) -> None:
        if self._exchange is not None:
            await self._exchange.close()
            self._exchange = None
            logger.info("ccxt_disconnected", exchange=self.config.name)

    async def get_ticker(self, symbol: str) -> dict[str, Any]:
        return await self.exchange.fetch_ticker(symbol)

    async def get_orderbook(self, symbol: str, limit: int = 20) -> dict[str, Any]:
        return await self.exchange.fetch_order_book(symbol, limit)

    async def get_balance(self) -> dict[str, Any]:
        return await self.exchange.fetch_balance()

    async def place_order(self, order: Order) -> str:
        """Place order via CCXT. Returns exchange order ID."""
        ccxt_type = self._map_order_type(order.order_type)
        params: dict[str, Any] = {}

        if order.order_type == OrderType.STOP_LOSS:
            params["stopPrice"] = order.stop_price
        elif order.order_type == OrderType.STOP_LIMIT:
            params["stopPrice"] = order.stop_price

        result = await self.exchange.create_order(
            symbol=order.symbol,
            type=ccxt_type,
            side=order.side.value,
            amount=order.quantity,
            price=order.price,
            params=params,
        )
        exchange_order_id = str(result["id"])
        logger.info(
            "order_placed",
            exchange_order_id=exchange_order_id,
            symbol=order.symbol,
            side=order.side,
            type=ccxt_type,
        )
        return exchange_order_id

    async def cancel_order(self, exchange_order_id: str, symbol: str) -> bool:
        try:
            await self.exchange.cancel_order(exchange_order_id, symbol)
            return True
        except ccxt.OrderNotFound:
            logger.warning("cancel_order_not_found", exchange_order_id=exchange_order_id)
            return False

    async def get_order_status(self, exchange_order_id: str, symbol: str) -> dict[str, Any]:
        return await self.exchange.fetch_order(exchange_order_id, symbol)

    async def get_ohlcv(
        self, symbol: str, timeframe: str = "1h", limit: int = 100
    ) -> list[list[float]]:
        return await self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)

    @staticmethod
    def _map_order_type(order_type: OrderType) -> str:
        return map_order_type_to_ccxt(order_type)
