"""Tests for the WebSocket endpoint and manager."""

import pytest
from fastapi.testclient import TestClient

from trading_engine.api.app import create_app
from trading_engine.api.dependencies import app_state
from trading_engine.api.websocket_manager import WebSocketManager
from trading_engine.core.order_manager import OrderManager


@pytest.fixture(autouse=True)
def reset_state():
    app_state.order_manager = OrderManager()
    app_state.ws_manager = WebSocketManager()
    yield


@pytest.fixture
def client():
    app = create_app()
    return TestClient(app)


class TestWebSocketManager:
    @pytest.mark.asyncio
    async def test_active_connections_count(self) -> None:
        mgr = WebSocketManager()
        assert mgr.active_connections == 0


class TestWebSocketEndpoint:
    def test_connect_and_ping(self, client: TestClient) -> None:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "ping"})
            resp = ws.receive_json()
            assert resp["type"] == "pong"

    def test_subscribe_channels(self, client: TestClient) -> None:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({
                "type": "subscribe",
                "channels": ["ticker:BTCUSDT", "kline:BTCUSDT:1m"],
            })
            resp = ws.receive_json()
            assert resp["type"] == "subscribed"
            assert "ticker:BTCUSDT" in resp["channels"]

    def test_unsubscribe(self, client: TestClient) -> None:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({
                "type": "subscribe",
                "channels": ["ticker:BTCUSDT"],
            })
            ws.receive_json()

            ws.send_json({
                "type": "unsubscribe",
                "channels": ["ticker:BTCUSDT"],
            })
            resp = ws.receive_json()
            assert resp["type"] == "unsubscribed"

    def test_invalid_json(self, client: TestClient) -> None:
        with client.websocket_connect("/ws") as ws:
            ws.send_text("not valid json")
            resp = ws.receive_json()
            assert resp["type"] == "error"
