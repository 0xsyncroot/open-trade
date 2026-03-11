"""Thin adapter for ZeroClaw-provided sentiment data.

ZeroClaw fetches raw text data using its native tools (web_fetch, web_search,
http_request, browser). This adapter scores that pre-fetched data through
the existing SentimentAnalyzer and returns results compatible with
SentimentAggregator's source format.
"""

import time
from typing import Any

import structlog

from trading_engine.social.sentiment_analyzer import SentimentAnalyzer

logger = structlog.get_logger(__name__)

VALID_SOURCES = {"twitter", "telegram", "reddit", "news", "onchain"}


class ZeroClawSentimentAdapter:
    """Accepts raw text data fetched by ZeroClaw tools and scores it."""

    def __init__(self) -> None:
        self.analyzer = SentimentAnalyzer()

    def score_source(
        self,
        source_name: str,
        texts: list[str],
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Score a batch of texts from a single source.

        Returns dict compatible with SentimentAggregator source format:
            {"score": float, "count": int, "signals": list[str]}
        """
        if not texts:
            return {"score": 0.0, "count": 0, "signals": []}

        score = self.analyzer.analyze_batch(texts)

        signals: list[str] = []
        meta = metadata or {}

        # Detect notable signals from metadata or score thresholds
        if source_name == "twitter" and meta.get("volume_spike"):
            signals.append("twitter_volume_spike")
        if source_name == "telegram" and meta.get("whale_alerts"):
            signals.append("telegram_whale_alerts")
        if source_name == "reddit":
            if score > 0.5:
                signals.append("reddit_strongly_bullish")
            elif score < -0.5:
                signals.append("reddit_strongly_bearish")
        if source_name == "news":
            classified = [self.analyzer.classify_news(t) for t in texts]
            pos = sum(1 for c in classified if c["label"] == "positive")
            neg = sum(1 for c in classified if c["label"] == "negative")
            if pos > neg * 2:
                signals.append("news_overwhelmingly_positive")
            elif neg > pos * 2:
                signals.append("news_overwhelmingly_negative")
        if source_name == "onchain":
            if score > 0.3:
                signals.append("whale_accumulation")
            elif score < -0.3:
                signals.append("whale_distribution")

        result = {
            "score": round(score, 3),
            "count": len(texts),
            "signals": signals,
        }

        # Pass through extra metadata (e.g., net_flow for onchain)
        if source_name == "onchain" and "net_flow" in meta:
            result["net_flow"] = meta["net_flow"]

        logger.info(
            "zeroclaw_adapter_scored",
            source=source_name,
            count=len(texts),
            score=result["score"],
        )
        return result

    def score_all(
        self,
        sources: dict[str, list[str]],
        metadata: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Score all sources at once.

        Args:
            sources: {"twitter": ["text1", ...], "news": ["headline1", ...], ...}
            metadata: Optional per-source metadata {"twitter": {"volume_spike": true}, ...}

        Returns:
            Dict of source_name -> scored result.
        """
        meta = metadata or {}
        results: dict[str, dict[str, Any]] = {}

        for source_name, texts in sources.items():
            if source_name not in VALID_SOURCES:
                logger.warning("zeroclaw_adapter_unknown_source", source=source_name)
                continue
            results[source_name] = self.score_source(
                source_name, texts, meta.get(source_name)
            )

        return results

    def build_aggregate_result(
        self,
        symbol: str,
        scored_sources: dict[str, dict[str, Any]],
        weights: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        """Build a final aggregate result from scored sources.

        Mirrors the output format of SentimentAggregator.aggregate().
        """
        from trading_engine.social.aggregator import DEFAULT_WEIGHTS

        w = weights or DEFAULT_WEIGHTS.copy()

        active_weights: dict[str, float] = {}
        for name in scored_sources:
            if name in w:
                active_weights[name] = w[name]

        # Redistribute weights if some sources missing
        if active_weights and len(active_weights) < len(w):
            total = sum(active_weights.values())
            if total > 0:
                active_weights = {k: v / total for k, v in active_weights.items()}

        composite_score = 0.0
        for name, weight in active_weights.items():
            composite_score += scored_sources[name].get("score", 0.0) * weight

        signals: list[str] = []
        for data in scored_sources.values():
            signals.extend(data.get("signals", []))

        confidence = len(scored_sources) / max(len(w), 1)

        return {
            "symbol": symbol.upper().replace("USDT", "").replace("/", ""),
            "composite_score": round(composite_score, 3),
            "confidence": round(confidence, 2),
            "sources": scored_sources,
            "signals": signals,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "mode": "zeroclaw",
        }
