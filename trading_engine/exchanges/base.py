"""Abstract base class for exchange connectors."""

from abc import ABC, abstractmethod
from typing import Any

from trading_engine.core.models import Order


class BaseExchange(ABC):
    """Interface for exchange connectors."""

    @abstractmethod
    async def connect(self) -> None:
        """Initialize exchange connection."""

    @abstractmethod
    async def disconnect(self) -> None:
        """Close exchange connection."""

    @abstractmethod
    async def get_ticker(self, symbol: str) -> dict[str, Any]:
        """Get current ticker data for a symbol."""

    @abstractmethod
    async def get_orderbook(self, symbol: str, limit: int = 20) -> dict[str, Any]:
        """Get order book for a symbol."""

    @abstractmethod
    async def get_balance(self) -> dict[str, Any]:
        """Get account balance."""

    @abstractmethod
    async def place_order(self, order: Order) -> str:
        """Place an order on the exchange. Returns exchange order ID."""

    @abstractmethod
    async def cancel_order(self, exchange_order_id: str, symbol: str) -> bool:
        """Cancel an order on the exchange."""

    @abstractmethod
    async def get_order_status(self, exchange_order_id: str, symbol: str) -> dict[str, Any]:
        """Get order status from exchange."""

    @abstractmethod
    async def get_ohlcv(
        self, symbol: str, timeframe: str = "1h", limit: int = 100
    ) -> list[list[float]]:
        """Get OHLCV candlestick data."""

    async def set_leverage(self, symbol: str, leverage: int) -> dict[str, Any]:
        """Set leverage for a symbol. Override in futures exchanges."""
        raise NotImplementedError("set_leverage not supported on this exchange")

    async def get_positions(self) -> list[dict[str, Any]]:
        """Get open futures positions. Override in futures exchanges."""
        raise NotImplementedError("get_positions not supported on this exchange")

    async def get_funding_rate(self, symbol: str) -> dict[str, Any]:
        """Get current funding rate for a symbol. Override in futures exchanges."""
        raise NotImplementedError("get_funding_rate not supported on this exchange")

    async def set_margin_mode(self, symbol: str, mode: str) -> dict[str, Any]:
        """Set margin mode (isolated/cross) for a symbol. Override in futures exchanges."""
        raise NotImplementedError("set_margin_mode not supported on this exchange")
