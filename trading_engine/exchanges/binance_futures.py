"""Binance USDM Futures exchange connector using CCXT."""

from typing import Any

import ccxt.async_support as ccxt
import structlog

from config.settings import ExchangeConfig
from trading_engine.core.models import Order, OrderSide, OrderType, map_order_type_to_ccxt
from trading_engine.exchanges.base import BaseExchange

logger = structlog.get_logger(__name__)


class BinanceFuturesExchange(BaseExchange):
    """Binance USDM Futures connector using ccxt.binanceusdm."""

    def __init__(self, config: ExchangeConfig) -> None:
        self.config = config
        self._exchange: ccxt.binanceusdm | None = None

    def _create_exchange(self) -> ccxt.binanceusdm:
        options: dict[str, Any] = {
            "apiKey": self.config.api_key,
            "secret": self.config.api_secret,
            "enableRateLimit": True,
            "rateLimit": int(60_000 / self.config.rate_limit),
            "options": {
                "defaultType": "future",
            },
        }

        if self.config.testnet:
            options["options"]["demo"] = True

        return ccxt.binanceusdm(options)

    @property
    def exchange(self) -> ccxt.binanceusdm:
        if self._exchange is None:
            raise RuntimeError("Exchange not connected. Call connect() first.")
        return self._exchange

    async def connect(self) -> None:
        self._exchange = self._create_exchange()
        await self.exchange.load_markets()
        logger.info("binance_futures_connected", testnet=self.config.testnet)

    async def disconnect(self) -> None:
        if self._exchange is not None:
            await self._exchange.close()
            self._exchange = None
            logger.info("binance_futures_disconnected")

    async def get_ticker(self, symbol: str) -> dict[str, Any]:
        return await self.exchange.fetch_ticker(symbol)

    async def get_orderbook(self, symbol: str, limit: int = 20) -> dict[str, Any]:
        return await self.exchange.fetch_order_book(symbol, limit)

    async def get_balance(self) -> dict[str, Any]:
        return await self.exchange.fetch_balance()

    async def place_order(self, order: Order) -> str:
        """Place a futures order with support for reduceOnly and positionSide."""
        ccxt_type = self._map_order_type(order.order_type)
        params: dict[str, Any] = {}

        if order.order_type == OrderType.STOP_LOSS:
            params["stopPrice"] = order.stop_price
        elif order.order_type == OrderType.STOP_LIMIT:
            params["stopPrice"] = order.stop_price

        if order.reduce_only:
            params["reduceOnly"] = True

        if order.position_side:
            params["positionSide"] = order.position_side.upper()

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
            "futures_order_placed",
            exchange_order_id=exchange_order_id,
            symbol=order.symbol,
            side=order.side,
            type=ccxt_type,
            reduce_only=order.reduce_only,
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

    async def set_leverage(self, symbol: str, leverage: int) -> dict[str, Any]:
        """Set leverage for a futures symbol."""
        result = await self.exchange.set_leverage(leverage, symbol)
        logger.info("leverage_set", symbol=symbol, leverage=leverage)
        return result

    async def set_margin_mode(self, symbol: str, mode: str) -> dict[str, Any]:
        """Set margin mode (isolated or cross) for a symbol."""
        mode_lower = mode.lower()
        if mode_lower not in ("isolated", "cross"):
            raise ValueError(f"Invalid margin mode: {mode}. Must be 'isolated' or 'cross'.")
        try:
            result = await self.exchange.set_margin_mode(mode_lower, symbol)
            logger.info("margin_mode_set", symbol=symbol, mode=mode_lower)
            return result
        except ccxt.ExchangeError as e:
            if "No need to change margin type" in str(e):
                logger.info("margin_mode_unchanged", symbol=symbol, mode=mode_lower)
                return {"symbol": symbol, "mode": mode_lower, "changed": False}
            raise

    async def get_funding_rate(self, symbol: str) -> dict[str, Any]:
        """Get the current funding rate for a symbol."""
        result = await self.exchange.fetch_funding_rate(symbol)
        return {
            "symbol": symbol,
            "rate": result.get("fundingRate", 0.0),
            "timestamp": result.get("fundingTimestamp"),
            "next_funding_time": result.get("fundingDatetime"),
        }

    async def get_positions(self) -> list[dict[str, Any]]:
        """Get all open futures positions with unrealized PnL."""
        positions = await self.exchange.fetch_positions()
        open_positions = []
        for pos in positions:
            contracts = float(pos.get("contracts", 0))
            if contracts == 0:
                continue
            open_positions.append({
                "symbol": pos.get("symbol"),
                "side": pos.get("side"),
                "contracts": contracts,
                "entry_price": float(pos.get("entryPrice", 0)),
                "mark_price": float(pos.get("markPrice", 0)),
                "unrealized_pnl": float(pos.get("unrealizedPnl", 0)),
                "liquidation_price": pos.get("liquidationPrice"),
                "leverage": int(pos.get("leverage", 1)),
                "margin_mode": pos.get("marginMode", "isolated"),
                "notional": float(pos.get("notional", 0)),
            })
        return open_positions

    async def close_position(self, symbol: str) -> str:
        """Close an open position by placing a reduceOnly order in the opposite direction."""
        positions = await self.exchange.fetch_positions([symbol])
        for pos in positions:
            contracts = float(pos.get("contracts", 0))
            if contracts == 0:
                continue
            side = "sell" if pos.get("side") == "long" else "buy"
            result = await self.exchange.create_order(
                symbol=symbol,
                type="market",
                side=side,
                amount=contracts,
                params={"reduceOnly": True},
            )
            exchange_order_id = str(result["id"])
            logger.info(
                "position_closed",
                symbol=symbol,
                side=side,
                amount=contracts,
                exchange_order_id=exchange_order_id,
            )
            return exchange_order_id
        logger.warning("no_open_position", symbol=symbol)
        return ""

    @staticmethod
    def _map_order_type(order_type: OrderType) -> str:
        return map_order_type_to_ccxt(order_type)
