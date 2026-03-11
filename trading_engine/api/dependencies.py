"""Shared API dependencies and app state."""

from __future__ import annotations

from typing import TYPE_CHECKING

from trading_engine.api.websocket_manager import WebSocketManager
from trading_engine.cache.redis_client import RedisClient
from trading_engine.cache.price_cache import PriceCache
from trading_engine.cache.pubsub import PubSubManager
from trading_engine.core.engine import TradingEngine
from trading_engine.core.order_manager import OrderManager

if TYPE_CHECKING:
    from trading_engine.utils.opensearch_client import OpenSearchClient


class AppState:
    """Holds shared application state for dependency injection."""

    def __init__(self) -> None:
        self.engine: TradingEngine | None = None
        self.order_manager: OrderManager = OrderManager()
        self.redis: RedisClient | None = None
        self.price_cache: PriceCache | None = None
        self.pubsub: PubSubManager | None = None
        self.ws_manager: WebSocketManager = WebSocketManager()
        self.opensearch: OpenSearchClient | None = None
        self.start_time: float = 0.0
        self._strategies: dict[str, dict] = {}  # strategy_id -> config

    @property
    def strategies(self) -> dict[str, dict]:
        return self._strategies


# Singleton
app_state = AppState()
