"""Tests for the FastAPI REST endpoints."""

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
    roles=["admin", "trader"],
    permissions=["trade", "read"],
)


@pytest.fixture(autouse=True)
def reset_state():
    """Reset app state before each test."""
    app_state.order_manager = OrderManager()
    app_state.strategies.clear()
    yield


@pytest.fixture
def client():
    app = create_app()
    # Override auth dependency so tests don't need real JWT tokens
    app.dependency_overrides[get_current_user] = lambda: _test_user
    return TestClient(app)


class TestHealthEndpoint:
    def test_health_check(self, client: TestClient) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("healthy", "degraded")
        assert data["version"] == "0.1.0"
        assert "services" in data


class TestOrderEndpoints:
    def test_create_market_order(self, client: TestClient) -> None:
        resp = client.post("/v1/orders", json={
            "symbol": "BTC/USDT",
            "side": "buy",
            "type": "market",
            "quantity": 0.01,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["symbol"] == "BTC/USDT"
        assert data["side"] == "buy"
        assert data["status"] == "open"

    def test_create_limit_order(self, client: TestClient) -> None:
        resp = client.post("/v1/orders", json={
            "symbol": "ETH/USDT",
            "side": "sell",
            "type": "limit",
            "quantity": 1.0,
            "price": 3500.0,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["price"] == 3500.0

    def test_create_order_invalid_side(self, client: TestClient) -> None:
        resp = client.post("/v1/orders", json={
            "symbol": "BTC/USDT",
            "side": "invalid",
            "type": "market",
            "quantity": 0.01,
        })
        assert resp.status_code == 400

    def test_list_orders(self, client: TestClient) -> None:
        # Create 2 orders
        client.post("/v1/orders", json={
            "symbol": "BTC/USDT", "side": "buy", "type": "market", "quantity": 0.01,
        })
        client.post("/v1/orders", json={
            "symbol": "ETH/USDT", "side": "sell", "type": "market", "quantity": 1.0,
        })

        resp = client.get("/v1/orders")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        assert len(data["orders"]) == 2

    def test_list_orders_filter_by_symbol(self, client: TestClient) -> None:
        client.post("/v1/orders", json={
            "symbol": "BTC/USDT", "side": "buy", "type": "market", "quantity": 0.01,
        })
        client.post("/v1/orders", json={
            "symbol": "ETH/USDT", "side": "buy", "type": "market", "quantity": 1.0,
        })

        resp = client.get("/v1/orders?symbol=BTC/USDT")
        data = resp.json()
        assert data["total"] == 1
        assert data["orders"][0]["symbol"] == "BTC/USDT"

    def test_get_order_by_id(self, client: TestClient) -> None:
        create_resp = client.post("/v1/orders", json={
            "symbol": "BTC/USDT", "side": "buy", "type": "market", "quantity": 0.01,
        })
        order_id = create_resp.json()["orderId"]

        resp = client.get(f"/v1/orders/{order_id}")
        assert resp.status_code == 200
        assert resp.json()["orderId"] == order_id

    def test_get_order_not_found(self, client: TestClient) -> None:
        resp = client.get("/v1/orders/nonexistent")
        assert resp.status_code == 404

    def test_cancel_order(self, client: TestClient) -> None:
        create_resp = client.post("/v1/orders", json={
            "symbol": "BTC/USDT", "side": "buy", "type": "market", "quantity": 0.01,
        })
        order_id = create_resp.json()["orderId"]

        resp = client.delete(f"/v1/orders/{order_id}")
        assert resp.status_code == 200
        assert resp.json()["status"] == "cancelled"

    def test_cancel_order_not_found(self, client: TestClient) -> None:
        resp = client.delete("/v1/orders/nonexistent")
        assert resp.status_code == 404


class TestTradeEndpoints:
    def test_list_trades_empty(self, client: TestClient) -> None:
        resp = client.get("/v1/trades")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["trades"] == []

    def test_get_trade_not_found(self, client: TestClient) -> None:
        resp = client.get("/v1/trades/nonexistent")
        assert resp.status_code == 404


class TestPortfolioEndpoints:
    def test_get_portfolio_empty(self, client: TestClient) -> None:
        resp = client.get("/v1/portfolio")
        assert resp.status_code == 200
        data = resp.json()
        assert data["totalValueUsd"] == 0
        assert data["assets"] == []

    def test_get_pnl(self, client: TestClient) -> None:
        resp = client.get("/v1/portfolio/pnl")
        assert resp.status_code == 200
        data = resp.json()
        assert "realized" in data
        assert "unrealized" in data

    def test_get_portfolio_history(self, client: TestClient) -> None:
        resp = client.get("/v1/portfolio/history")
        assert resp.status_code == 200


class TestStrategyEndpoints:
    def test_create_strategy(self, client: TestClient) -> None:
        resp = client.post("/v1/strategies", json={
            "name": "RSI Mean Reversion",
            "description": "Buy low RSI, sell high RSI",
            "symbols": ["BTC/USDT"],
            "parameters": {"rsiPeriod": 14},
            "enabled": False,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "RSI Mean Reversion"
        assert data["status"] == "inactive"

    def test_list_strategies(self, client: TestClient) -> None:
        client.post("/v1/strategies", json={
            "name": "Test", "symbols": ["BTC/USDT"],
        })
        resp = client.get("/v1/strategies")
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_start_stop_strategy(self, client: TestClient) -> None:
        create_resp = client.post("/v1/strategies", json={
            "name": "Test", "symbols": ["BTC/USDT"],
        })
        sid = create_resp.json()["strategyId"]

        resp = client.post(f"/v1/strategies/{sid}/start")
        assert resp.json()["status"] == "active"

        resp = client.post(f"/v1/strategies/{sid}/stop")
        assert resp.json()["status"] == "inactive"

    def test_strategy_not_found(self, client: TestClient) -> None:
        resp = client.get("/v1/strategies/nonexistent")
        assert resp.status_code == 404


class TestSystemEndpoints:
    def test_get_settings(self, client: TestClient) -> None:
        resp = client.get("/v1/system/settings")
        assert resp.status_code == 200
        data = resp.json()
        assert "trading" in data
        assert "exchange" in data
        assert data["trading"]["paperTradingEnabled"] is True
