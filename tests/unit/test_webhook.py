"""Tests for webhook endpoints."""

import os
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from trading_engine.api.app import create_app
from trading_engine.api.auth import get_current_user
from trading_engine.api.dependencies import app_state
from trading_engine.core.order_manager import OrderManager
from trading_engine.security.jwt_verifier import UserPayload

_test_user = UserPayload(
    user_id="test-user-1",
    email="test@example.com",
    roles=["admin"],
    permissions=["trade", "read"],
)


@pytest.fixture(autouse=True)
def reset_state():
    app_state.order_manager = OrderManager()
    yield


@pytest.fixture
def client():
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: _test_user
    return TestClient(app)


class TestWebhookSignal:
    def test_receive_signal_ok(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/signal", json={
            "symbol": "BTC/USDT",
            "action": "buy",
            "price": 50000.0,
            "source": "test",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "received"
        assert data["symbol"] == "BTC/USDT"
        assert data["action"] == "buy"

    def test_receive_signal_sell(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/signal", json={
            "symbol": "ETH/USDT",
            "action": "sell",
        })
        assert resp.status_code == 200
        assert resp.json()["action"] == "sell"

    def test_receive_signal_close(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/signal", json={
            "symbol": "SOL/USDT",
            "action": "close",
        })
        assert resp.status_code == 200
        assert resp.json()["action"] == "close"

    def test_receive_signal_missing_symbol(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/signal", json={
            "action": "buy",
        })
        assert resp.status_code == 400

    def test_receive_signal_invalid_action(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/signal", json={
            "symbol": "BTC/USDT",
            "action": "invalid",
        })
        assert resp.status_code == 400

    def test_receive_signal_missing_action(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/signal", json={
            "symbol": "BTC/USDT",
        })
        assert resp.status_code == 400

    def test_signal_symbol_uppercased(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/signal", json={
            "symbol": "btc/usdt",
            "action": "buy",
        })
        assert resp.status_code == 200
        assert resp.json()["symbol"] == "BTC/USDT"

    def test_signal_optional_fields(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/signal", json={
            "symbol": "BTC/USDT",
            "action": "buy",
            "price": 50000.0,
            "quantity": 0.1,
            "stop_loss": 49000.0,
            "take_profit": 52000.0,
            "message": "EMA cross up",
        })
        assert resp.status_code == 200
        assert "timestamp" in resp.json()


class TestWebhookTradingView:
    def test_tradingview_simple_message(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/tradingview", json={
            "message": "buy BTC/USDT",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["symbol"] == "BTC/USDT"
        assert data["action"] == "buy"

    def test_tradingview_sell_message(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/tradingview", json={
            "message": "sell ETH/USDT at 3000",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["symbol"] == "ETH/USDT"
        assert data["action"] == "sell"

    def test_tradingview_structured_payload(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/tradingview", json={
            "symbol": "BTC/USDT",
            "action": "buy",
            "message": "",
        })
        assert resp.status_code == 200

    def test_tradingview_source_default(self, client: TestClient) -> None:
        resp = client.post("/v1/webhook/tradingview", json={
            "message": "buy SOL/USDT",
        })
        assert resp.status_code == 200


class TestWebhookAuth:
    def test_webhook_rejected_with_wrong_secret(self) -> None:
        with patch.dict(os.environ, {"WEBHOOK_SECRET": "correct-secret"}):
            app = create_app()
            app.dependency_overrides[get_current_user] = lambda: _test_user
            client = TestClient(app)

            resp = client.post(
                "/v1/webhook/signal",
                json={"symbol": "BTC/USDT", "action": "buy"},
                headers={"X-Webhook-Secret": "wrong-secret"},
            )
            assert resp.status_code == 401

    def test_webhook_rejected_without_secret(self) -> None:
        with patch.dict(os.environ, {"WEBHOOK_SECRET": "correct-secret"}):
            app = create_app()
            app.dependency_overrides[get_current_user] = lambda: _test_user
            client = TestClient(app)

            resp = client.post(
                "/v1/webhook/signal",
                json={"symbol": "BTC/USDT", "action": "buy"},
            )
            assert resp.status_code == 401

    def test_webhook_allowed_with_correct_secret(self) -> None:
        with patch.dict(os.environ, {"WEBHOOK_SECRET": "correct-secret"}):
            app = create_app()
            app.dependency_overrides[get_current_user] = lambda: _test_user
            client = TestClient(app)

            resp = client.post(
                "/v1/webhook/signal",
                json={"symbol": "BTC/USDT", "action": "buy"},
                headers={"X-Webhook-Secret": "correct-secret"},
            )
            assert resp.status_code == 200

    def test_webhook_allowed_when_no_secret_configured(self, client: TestClient) -> None:
        """When WEBHOOK_SECRET is not set, webhooks are open (dev mode)."""
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("WEBHOOK_SECRET", None)
            resp = client.post(
                "/v1/webhook/signal",
                json={"symbol": "BTC/USDT", "action": "buy"},
            )
            assert resp.status_code == 200
