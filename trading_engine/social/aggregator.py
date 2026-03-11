"""Aggregate sentiment from all sources with configurable weights."""

import json
import time
from typing import Any

import structlog

from trading_engine.cache.redis_client import RedisClient
from trading_engine.social.twitter_crawler import TwitterCrawler
from trading_engine.social.telegram_crawler import TelegramCrawler
from trading_engine.social.reddit_crawler import RedditCrawler
from trading_engine.social.news_crawler import NewsCrawler
from trading_engine.social.onchain_tracker import OnchainTracker
from trading_engine.social.sentiment_analyzer import SentimentAnalyzer

logger = structlog.get_logger(__name__)

DEFAULT_WEIGHTS: dict[str, float] = {
    "twitter": 0.30,
    "telegram": 0.25,
    "reddit": 0.15,
    "news": 0.15,
    "onchain": 0.15,
}

CACHE_KEY_PREFIX = "ot:sentiment:"
DEFAULT_TTL = 300  # 5 minutes


class SentimentAggregator:
    """Aggregates sentiment from all social/on-chain sources with weighted scoring."""

    def __init__(
        self,
        redis_client: RedisClient | None = None,
        weights: dict[str, float] | None = None,
    ) -> None:
        self.redis = redis_client
        self.weights = weights or DEFAULT_WEIGHTS.copy()
        self.analyzer = SentimentAnalyzer()
        self.twitter = TwitterCrawler()
        self.telegram = TelegramCrawler()
        self.reddit = RedditCrawler()
        self.news = NewsCrawler()
        self.onchain = OnchainTracker()

    async def close(self) -> None:
        """Close all crawler HTTP clients."""
        await self.twitter.close()
        await self.telegram.close()
        await self.reddit.close()
        await self.news.close()
        await self.onchain.close()

    async def aggregate(self, symbol: str) -> dict[str, Any]:
        """Fetch sentiment from all sources and compute a weighted composite score."""
        symbol_upper = symbol.upper().replace("USDT", "")
        logger.info("sentiment_aggregate_start", symbol=symbol_upper)

        # Check cache first
        cached = await self.get_cached(symbol_upper)
        if cached is not None:
            logger.info("sentiment_cache_hit", symbol=symbol_upper)
            return cached

        sources: dict[str, dict[str, Any]] = {}
        active_weights: dict[str, float] = {}
        signals: list[str] = []

        # Fetch from each source, handle failures gracefully
        source_results = await self._fetch_all_sources(symbol_upper)

        for source_name, result in source_results.items():
            if result is not None:
                sources[source_name] = result
                active_weights[source_name] = self.weights[source_name]

        # Redistribute weights only if some sources failed
        if active_weights and len(active_weights) < len(self.weights):
            total_weight = sum(active_weights.values())
            if total_weight > 0:
                active_weights = {
                    k: v / total_weight for k, v in active_weights.items()
                }

        # Compute weighted composite score
        composite_score = 0.0
        for source_name, weight in active_weights.items():
            source_score = sources[source_name].get("score", 0.0)
            composite_score += source_score * weight

        # Collect signals
        for source_name, data in sources.items():
            signals.extend(data.get("signals", []))

        # Confidence based on how many sources responded
        confidence = len(sources) / len(self.weights)

        result = {
            "symbol": symbol_upper,
            "composite_score": round(composite_score, 3),
            "confidence": round(confidence, 2),
            "sources": sources,
            "signals": signals,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

        # Cache the result
        await self.cache_result(symbol_upper, result)

        logger.info(
            "sentiment_aggregate_complete",
            symbol=symbol_upper,
            score=result["composite_score"],
            confidence=result["confidence"],
            sources=list(sources.keys()),
        )
        return result

    async def _fetch_all_sources(
        self, symbol: str
    ) -> dict[str, dict[str, Any] | None]:
        """Fetch sentiment data from all sources with error handling."""
        results: dict[str, dict[str, Any] | None] = {}

        # Twitter
        results["twitter"] = await self._fetch_twitter(symbol)

        # Telegram
        results["telegram"] = await self._fetch_telegram(symbol)

        # Reddit
        results["reddit"] = await self._fetch_reddit(symbol)

        # News
        results["news"] = await self._fetch_news(symbol)

        # On-chain
        results["onchain"] = await self._fetch_onchain(symbol)

        return results

    async def _fetch_twitter(self, symbol: str) -> dict[str, Any] | None:
        try:
            tweets = await self.twitter.search_cashtags(symbol, limit=50)
            if not tweets:
                return None
            texts = [t["text"] for t in tweets]
            score = self.analyzer.analyze_batch(texts)
            volume = await self.twitter.detect_volume_spike(symbol)
            signals = []
            if volume.get("is_spike"):
                signals.append("twitter_volume_spike")
            return {"score": score, "count": len(tweets), "signals": signals}
        except Exception as e:
            logger.warning("sentiment_twitter_failed", symbol=symbol, error=str(e))
            return None

    async def _fetch_telegram(self, symbol: str) -> dict[str, Any] | None:
        try:
            messages = await self.telegram.monitor_channels(["whale_alert", "crypto_signals"])
            if not messages:
                return None
            texts = [m["text"] for m in messages]
            score = self.analyzer.analyze_batch(texts)
            whale_alerts = self.telegram.detect_whale_alerts(messages)
            signals = []
            if whale_alerts:
                signals.append("telegram_whale_alerts")
            return {"score": score, "count": len(messages), "signals": signals}
        except Exception as e:
            logger.warning("sentiment_telegram_failed", symbol=symbol, error=str(e))
            return None

    async def _fetch_reddit(self, symbol: str) -> dict[str, Any] | None:
        try:
            sentiment = await self.reddit.get_sentiment_threads(symbol)
            ratio = sentiment.get("ratio", 1.0)
            # Convert ratio to -1..1 score: ratio > 1 = bullish, < 1 = bearish
            if ratio >= 1.0:
                score = min((ratio - 1.0) / 3.0, 1.0)
            else:
                score = max(-(1.0 - ratio) / 1.0, -1.0)
            total = sentiment.get("bullish", 0) + sentiment.get("bearish", 0) + sentiment.get("neutral", 0)
            signals = []
            if ratio > 3.0:
                signals.append("reddit_strongly_bullish")
            elif ratio < 0.5:
                signals.append("reddit_strongly_bearish")
            return {"score": round(score, 3), "count": total, "signals": signals}
        except Exception as e:
            logger.warning("sentiment_reddit_failed", symbol=symbol, error=str(e))
            return None

    async def _fetch_news(self, symbol: str) -> dict[str, Any] | None:
        try:
            headlines = await self.news.get_recent_headlines(symbol, hours=24)
            if not headlines:
                return None
            texts = [h.get("title", "") for h in headlines]
            score = self.analyzer.analyze_batch(texts)
            signals = []
            classified = [self.analyzer.classify_news(t) for t in texts]
            positive_count = sum(1 for c in classified if c["label"] == "positive")
            negative_count = sum(1 for c in classified if c["label"] == "negative")
            if positive_count > negative_count * 2:
                signals.append("news_overwhelmingly_positive")
            elif negative_count > positive_count * 2:
                signals.append("news_overwhelmingly_negative")
            return {"score": score, "count": len(headlines), "signals": signals}
        except Exception as e:
            logger.warning("sentiment_news_failed", symbol=symbol, error=str(e))
            return None

    async def _fetch_onchain(self, symbol: str) -> dict[str, Any] | None:
        try:
            accumulation = await self.onchain.detect_accumulation(symbol)
            distribution = await self.onchain.detect_distribution(symbol)
            signals = []

            acc_conf = accumulation.get("confidence", 0.0)
            dist_conf = distribution.get("confidence", 0.0)

            if accumulation.get("signal") == "accumulation" and acc_conf > 0.3:
                signals.append("whale_accumulation")
                score = acc_conf * 0.8
            elif distribution.get("signal") == "distribution" and dist_conf > 0.3:
                signals.append("whale_distribution")
                score = -dist_conf * 0.8
            else:
                score = 0.0

            flow = await self.onchain.get_exchange_flow(symbol)
            return {
                "score": round(score, 3),
                "count": 1,
                "net_flow": flow.get("net_flow", 0.0),
                "signals": signals,
            }
        except Exception as e:
            logger.warning("sentiment_onchain_failed", symbol=symbol, error=str(e))
            return None

    async def aggregate_from_data(
        self, symbol: str, source_data: dict[str, list[str]]
    ) -> dict[str, Any]:
        """Aggregate sentiment from pre-fetched data (ZeroClaw mode).

        Instead of crawling sources via HTTP, accepts text data already gathered
        by ZeroClaw's native tools (web_fetch, web_search, etc.).

        Args:
            symbol: Trading pair symbol (e.g., "BTC/USDT" or "BTC")
            source_data: Dict of source_name -> list of text strings.
                Keys: "twitter", "telegram", "reddit", "news", "onchain"

        Returns:
            Same format as aggregate(): {symbol, composite_score, confidence, sources, signals, timestamp}
        """
        from trading_engine.social.zeroclaw_adapter import ZeroClawSentimentAdapter

        symbol_upper = symbol.upper().replace("USDT", "").replace("/", "")
        logger.info("sentiment_aggregate_from_data_start", symbol=symbol_upper)

        # Check cache first
        cached = await self.get_cached(symbol_upper)
        if cached is not None:
            logger.info("sentiment_cache_hit", symbol=symbol_upper)
            return cached

        adapter = ZeroClawSentimentAdapter()
        scored_sources = adapter.score_all(source_data)
        result = adapter.build_aggregate_result(symbol_upper, scored_sources, self.weights)

        # Cache the result
        await self.cache_result(symbol_upper, result)

        logger.info(
            "sentiment_aggregate_from_data_complete",
            symbol=symbol_upper,
            score=result["composite_score"],
            confidence=result["confidence"],
            sources=list(scored_sources.keys()),
        )
        return result

    async def get_cached(self, symbol: str) -> dict[str, Any] | None:
        """Check Redis cache for recent sentiment data."""
        if self.redis is None:
            return None
        try:
            data = await self.redis.get(f"{CACHE_KEY_PREFIX}{symbol}")
            if data:
                return json.loads(data)
        except Exception as e:
            logger.warning("sentiment_cache_read_failed", error=str(e))
        return None

    async def cache_result(
        self, symbol: str, result: dict[str, Any], ttl: int = DEFAULT_TTL
    ) -> None:
        """Cache sentiment result in Redis."""
        if self.redis is None:
            return
        try:
            await self.redis.set(
                f"{CACHE_KEY_PREFIX}{symbol}",
                json.dumps(result),
                ex=ttl,
            )
            logger.debug("sentiment_cached", symbol=symbol, ttl=ttl)
        except Exception as e:
            logger.warning("sentiment_cache_write_failed", error=str(e))
