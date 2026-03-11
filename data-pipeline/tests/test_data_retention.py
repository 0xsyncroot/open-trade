"""Tests for data retention policy management."""

from datetime import datetime, timezone

from src.storage.data_retention import (
    DataRetentionManager,
    RetentionPolicy,
    DEFAULT_POLICIES,
    _build_ism_policy,
)


class TestRetentionPolicies:
    def test_default_policies(self):
        assert len(DEFAULT_POLICIES) == 5

        patterns = {p.index_pattern for p in DEFAULT_POLICIES}
        assert "open-trade-trades-*" in patterns
        assert "open-trade-orderbook-*" in patterns
        assert "open-trade-tickers-*" in patterns
        assert "open-trade-klines-*" in patterns
        assert "open-trade-indicators-*" in patterns

    def test_trade_retention_7_days(self):
        trade_policy = next(p for p in DEFAULT_POLICIES if "trades" in p.index_pattern)
        assert trade_policy.retention_days == 7

    def test_kline_retention_365_days(self):
        kline_policy = next(p for p in DEFAULT_POLICIES if "klines" in p.index_pattern)
        assert kline_policy.retention_days == 365

    def test_indicators_permanent(self):
        ind_policy = next(p for p in DEFAULT_POLICIES if "indicators" in p.index_pattern)
        assert ind_policy.retention_days == 0


class TestISMPolicy:
    def test_build_ism_with_retention(self):
        policy = _build_ism_policy("open-trade-trades-*", 7)
        states = policy["policy"]["states"]
        state_names = [s["name"] for s in states]
        assert "hot" in state_names
        assert "delete" in state_names

        # Delete state should have delete action
        delete_state = next(s for s in states if s["name"] == "delete")
        assert {"delete": {}} in delete_state["actions"]

        # Hot state should transition after 7 days
        hot_state = next(s for s in states if s["name"] == "hot")
        transition = hot_state["transitions"][0]
        assert transition["conditions"]["min_index_age"] == "7d"

    def test_build_ism_permanent(self):
        policy = _build_ism_policy("open-trade-indicators-*", 0)
        states = policy["policy"]["states"]
        state_names = [s["name"] for s in states]
        assert "hot" in state_names
        assert "warm" in state_names
        assert "delete" not in state_names


class TestDateParsing:
    def setup_method(self):
        self.manager = DataRetentionManager.__new__(DataRetentionManager)
        self.manager.policies = DEFAULT_POLICIES

    def test_parse_dot_date(self):
        dt = self.manager._parse_index_date("open-trade-trades-2024.01.15")
        assert dt == datetime(2024, 1, 15, tzinfo=timezone.utc)

    def test_parse_dot_date_different(self):
        dt = self.manager._parse_index_date("open-trade-orderbook-2024.06.30")
        assert dt == datetime(2024, 6, 30, tzinfo=timezone.utc)

    def test_parse_invalid_returns_none(self):
        dt = self.manager._parse_index_date("open-trade-klines-1m")
        assert dt is None

    def test_parse_invalid_date_returns_none(self):
        dt = self.manager._parse_index_date("open-trade-trades-abc")
        assert dt is None


class TestPolicyName:
    def setup_method(self):
        self.manager = DataRetentionManager.__new__(DataRetentionManager)

    def test_policy_name_generation(self):
        assert self.manager._policy_name("open-trade-trades-*") == "open-trade-trades-policy"
        assert self.manager._policy_name("open-trade-klines-*") == "open-trade-klines-policy"


class TestPolicySummary:
    def test_get_summary(self):
        manager = DataRetentionManager.__new__(DataRetentionManager)
        manager.policies = DEFAULT_POLICIES
        summary = manager.get_policy_summary()
        assert len(summary) == 5

        trade_summary = next(s for s in summary if "trades" in s["pattern"])
        assert trade_summary["retention"] == "7 days"

        ind_summary = next(s for s in summary if "indicators" in s["pattern"])
        assert ind_summary["retention"] == "permanent"
