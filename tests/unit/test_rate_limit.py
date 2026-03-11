"""Tests for rate limiting middleware."""

import pytest
from fastapi.testclient import TestClient

from trading_engine.api.app import create_app
from trading_engine.api.auth import get_current_user
from trading_engine.api.dependencies import app_state
from trading_engine.api.rate_limit import RateLimitMiddleware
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


class TestRateLimitMiddleware:
    def test_token_bucket_consume(self) -> None:
        """Test token bucket allows requests up to capacity."""
        from fastapi import FastAPI
        limiter = RateLimitMiddleware(FastAPI(), requests_per_minute=60, burst=10)

        # First request should be allowed
        assert limiter._consume("1.2.3.4") is True

    def test_token_bucket_exhaustion(self) -> None:
        """Test bucket exhausts after max_tokens consumed."""
        from fastapi import FastAPI
        limiter = RateLimitMiddleware(FastAPI(), requests_per_minute=6, burst=0)
        # max_tokens = 6 + 0 = 6

        for _ in range(6):
            assert limiter._consume("10.0.0.1") is True

        # 7th request should be rejected
        assert limiter._consume("10.0.0.1") is False

    def test_different_ips_independent(self) -> None:
        """Different IPs have separate buckets."""
        from fastapi import FastAPI
        limiter = RateLimitMiddleware(FastAPI(), requests_per_minute=6, burst=0)

        for _ in range(6):
            limiter._consume("ip-1")

        # ip-1 exhausted, ip-2 should still work
        assert limiter._consume("ip-1") is False
        assert limiter._consume("ip-2") is True

    def test_health_endpoint_skips_rate_limit(self) -> None:
        """Health check should bypass rate limiting."""
        app = create_app()
        app.dependency_overrides[get_current_user] = lambda: _test_user
        client = TestClient(app)

        # Health endpoint should always work
        for _ in range(5):
            resp = client.get("/health")
            assert resp.status_code == 200

    def test_rate_limit_returns_429(self) -> None:
        """Verify 429 response when rate limit is exceeded."""
        from fastapi import FastAPI
        from starlette.testclient import TestClient as StarletteTestClient

        inner_app = FastAPI()

        @inner_app.get("/test")
        async def test_endpoint():
            return {"ok": True}

        # Very low limit: 2 requests + 0 burst
        inner_app.add_middleware(RateLimitMiddleware, requests_per_minute=2, burst=0)
        test_client = StarletteTestClient(inner_app)

        # First 2 should pass
        assert test_client.get("/test").status_code == 200
        assert test_client.get("/test").status_code == 200

        # 3rd should be rate limited
        resp = test_client.get("/test")
        assert resp.status_code == 429
        assert resp.json()["code"] == "RATE_LIMITED"
        assert "Retry-After" in resp.headers

    def test_rate_limit_error_format(self) -> None:
        """Verify 429 response body matches API error format."""
        from fastapi import FastAPI
        from starlette.testclient import TestClient as StarletteTestClient

        inner_app = FastAPI()

        @inner_app.get("/test")
        async def test_endpoint():
            return {"ok": True}

        inner_app.add_middleware(RateLimitMiddleware, requests_per_minute=1, burst=0)
        test_client = StarletteTestClient(inner_app)

        test_client.get("/test")  # consume the only token
        resp = test_client.get("/test")
        data = resp.json()
        assert "error" in data
        assert "detail" in data
        assert "code" in data


class TestIdempotencyKey:
    """Test idempotency key support in order creation."""

    def _make_client(self):
        app = create_app()
        app.dependency_overrides[get_current_user] = lambda: _test_user
        return TestClient(app)

    def test_idempotency_returns_same_response(self) -> None:
        client = self._make_client()
        payload = {
            "symbol": "BTC/USDT",
            "side": "buy",
            "type": "market",
            "quantity": 0.01,
            "idempotencyKey": "unique-key-1",
        }

        resp1 = client.post("/v1/orders", json=payload)
        assert resp1.status_code == 201
        order_id_1 = resp1.json()["orderId"]

        resp2 = client.post("/v1/orders", json=payload)
        assert resp2.status_code == 200 or resp2.status_code == 201
        order_id_2 = resp2.json()["orderId"]

        # Same idempotency key should return the same order
        assert order_id_1 == order_id_2

    def test_different_idempotency_keys_create_different_orders(self) -> None:
        client = self._make_client()
        base = {
            "symbol": "BTC/USDT",
            "side": "buy",
            "type": "market",
            "quantity": 0.01,
        }

        resp1 = client.post("/v1/orders", json={**base, "idempotencyKey": "key-a"})
        resp2 = client.post("/v1/orders", json={**base, "idempotencyKey": "key-b"})

        assert resp1.json()["orderId"] != resp2.json()["orderId"]

    def test_no_idempotency_key_creates_new_each_time(self) -> None:
        client = self._make_client()
        payload = {
            "symbol": "BTC/USDT",
            "side": "buy",
            "type": "market",
            "quantity": 0.01,
        }

        resp1 = client.post("/v1/orders", json=payload)
        resp2 = client.post("/v1/orders", json=payload)

        assert resp1.json()["orderId"] != resp2.json()["orderId"]
