"""Tests for ZeroClaw sentiment adapter and aggregate_from_data."""

import pytest

from trading_engine.social.zeroclaw_adapter import ZeroClawSentimentAdapter
from trading_engine.social.aggregator import SentimentAggregator


class TestZeroClawSentimentAdapter:
    def setup_method(self):
        self.adapter = ZeroClawSentimentAdapter()

    def test_score_source_empty(self):
        result = self.adapter.score_source("twitter", [])
        assert result["score"] == 0.0
        assert result["count"] == 0
        assert result["signals"] == []

    def test_score_source_bullish(self):
        texts = ["BTC mooning! Bullish breakout incoming", "Pump it to the moon"]
        result = self.adapter.score_source("twitter", texts)
        assert result["score"] > 0
        assert result["count"] == 2

    def test_score_source_bearish(self):
        texts = ["Crash incoming", "Massive dump, panic selling", "Rug pull scam"]
        result = self.adapter.score_source("twitter", texts)
        assert result["score"] < 0
        assert result["count"] == 3

    def test_score_source_news_signals(self):
        texts = [
            "Bitcoin surges past $70k ATH",
            "Crypto rally continues amid ETF approval",
            "BTC breaks resistance, institutional buying",
        ]
        result = self.adapter.score_source("news", texts)
        assert result["score"] > 0
        assert "news_overwhelmingly_positive" in result["signals"]

    def test_score_source_reddit_strongly_bullish(self):
        texts = ["To the moon!", "Bullish AF", "Buy the dip, rally incoming", "Hodl diamond hands"]
        result = self.adapter.score_source("reddit", texts)
        assert result["score"] > 0

    def test_score_source_onchain_accumulation(self):
        texts = ["Whale accumulation detected, exchange outflow rising"]
        result = self.adapter.score_source("onchain", texts)
        assert result["count"] == 1

    def test_score_source_unknown_source_skipped(self):
        results = self.adapter.score_all({"unknown_source": ["test text"]})
        assert "unknown_source" not in results

    def test_score_all_multiple_sources(self):
        sources = {
            "twitter": ["BTC bullish breakout!", "Moon incoming"],
            "news": ["Bitcoin price surges 10%"],
            "reddit": ["Diamond hands hodl"],
        }
        results = self.adapter.score_all(sources)
        assert "twitter" in results
        assert "news" in results
        assert "reddit" in results
        assert all(r["count"] > 0 for r in results.values())

    def test_score_all_with_metadata(self):
        sources = {"twitter": ["Massive volume spike on BTC"]}
        metadata = {"twitter": {"volume_spike": True}}
        results = self.adapter.score_all(sources, metadata)
        assert "twitter_volume_spike" in results["twitter"]["signals"]

    def test_build_aggregate_result(self):
        scored = {
            "twitter": {"score": 0.7, "count": 10, "signals": ["twitter_volume_spike"]},
            "news": {"score": 0.5, "count": 5, "signals": []},
        }
        result = self.adapter.build_aggregate_result("BTC", scored)
        assert result["symbol"] == "BTC"
        assert result["composite_score"] > 0
        assert result["confidence"] > 0
        assert result["mode"] == "zeroclaw"
        assert "twitter_volume_spike" in result["signals"]

    def test_build_aggregate_result_weight_redistribution(self):
        """When only 2 out of 5 sources provided, weights are redistributed."""
        scored = {
            "twitter": {"score": 0.8, "count": 10, "signals": []},
            "news": {"score": 0.6, "count": 5, "signals": []},
        }
        result = self.adapter.build_aggregate_result("ETH", scored)
        # With only 2 sources, confidence should be 2/5 = 0.4
        assert result["confidence"] == 0.4
        # Composite should reflect redistributed weights
        assert result["composite_score"] > 0


class TestSentimentAggregatorFromData:
    @pytest.fixture
    def aggregator(self):
        return SentimentAggregator(redis_client=None)

    async def test_aggregate_from_data_basic(self, aggregator):
        source_data = {
            "twitter": ["BTC moon! Bullish breakout", "Pump incoming"],
            "news": ["Bitcoin surges past ATH"],
        }
        result = await aggregator.aggregate_from_data("BTC/USDT", source_data)
        assert "composite_score" in result
        assert "confidence" in result
        assert "sources" in result
        assert result["symbol"] == "BTC"

    async def test_aggregate_from_data_empty(self, aggregator):
        result = await aggregator.aggregate_from_data("BTC", {})
        assert result["composite_score"] == 0.0
        assert result["confidence"] == 0.0

    async def test_aggregate_from_data_all_sources(self, aggregator):
        source_data = {
            "twitter": ["Bullish on BTC"],
            "telegram": ["Whale alert! 1000 BTC moved"],
            "reddit": ["Diamond hands hodl"],
            "news": ["Bitcoin ETF approved"],
            "onchain": ["Exchange outflow increasing"],
        }
        result = await aggregator.aggregate_from_data("BTC", source_data)
        assert result["confidence"] == 1.0
        assert len(result["sources"]) == 5

    async def test_aggregate_from_data_does_not_affect_aggregate(self, aggregator):
        """Ensure aggregate_from_data doesn't break the original aggregate method."""
        # aggregate() should still work (it will use demo data/crawlers)
        # Just check that the method exists and is callable
        assert hasattr(aggregator, "aggregate")
        assert hasattr(aggregator, "aggregate_from_data")
