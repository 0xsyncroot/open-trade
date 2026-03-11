"""Crypto news aggregator from multiple sources.

.. deprecated::
    This crawler is deprecated. Use ZeroClaw's native ``web_search`` / ``web_fetch``
    tools to gather news data, then feed it into ``ot_ingest_sentiment``.
    See ``zeroclaw/SKILL.md`` for the recommended workflow.
"""

import os
from datetime import datetime, timezone, timedelta
from typing import Any

import feedparser
import httpx
import structlog

from trading_engine.social.base import BaseCrawler
from trading_engine.social.demo_data import DEMO_HEADLINES

logger = structlog.get_logger(__name__)

RSS_FEEDS = {
    "coindesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "cointelegraph": "https://cointelegraph.com/rss",
}


class NewsCrawler(BaseCrawler):
    """Aggregates crypto news from CryptoPanic, CoinDesk, and CoinTelegraph RSS."""

    def __init__(self, cryptopanic_api_key: str | None = None) -> None:
        self.cryptopanic_api_key = cryptopanic_api_key or os.getenv("CRYPTOPANIC_API_KEY")
        super().__init__(
            headers={"User-Agent": "OpenTrade/1.0"},
            follow_redirects=True,
        )

    async def get_cryptopanic_news(self, symbol: str) -> list[dict[str, Any]]:
        """Fetch news from CryptoPanic free API."""
        symbol_upper = symbol.upper().replace("USDT", "")
        logger.info("news_cryptopanic_fetch", symbol=symbol_upper)

        if not self.cryptopanic_api_key:
            logger.info("news_cryptopanic_demo", reason="no API key")
            return [h for h in DEMO_HEADLINES if h["source"] == "cryptopanic"]

        client = await self._get_client()
        try:
            resp = await client.get(
                "https://cryptopanic.com/api/v1/posts/",
                params={
                    "auth_token": self.cryptopanic_api_key,
                    "currencies": symbol_upper,
                    "kind": "news",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return [
                {
                    "id": str(item.get("id", "")),
                    "title": item.get("title", ""),
                    "source": item.get("source", {}).get("title", "cryptopanic"),
                    "url": item.get("url", ""),
                    "published": item.get("published_at", ""),
                    "sentiment": self._map_cryptopanic_sentiment(item.get("votes", {})),
                }
                for item in data.get("results", [])
            ]
        except httpx.HTTPError as e:
            logger.error("news_cryptopanic_failed", error=str(e))
            return [h for h in DEMO_HEADLINES if h["source"] == "cryptopanic"]

    async def get_rss_feeds(self, symbol: str) -> list[dict[str, Any]]:
        """Parse RSS feeds from major crypto news sites, filtered by symbol."""
        symbol_upper = symbol.upper().replace("USDT", "")
        logger.info("news_rss_fetch", symbol=symbol_upper)

        client = await self._get_client()
        all_articles: list[dict[str, Any]] = []

        for source_name, feed_url in RSS_FEEDS.items():
            try:
                resp = await client.get(feed_url)
                resp.raise_for_status()
                feed = feedparser.parse(resp.text)

                for entry in feed.entries[:50]:
                    title = entry.get("title", "")
                    summary = entry.get("summary", "")
                    if symbol_upper.lower() in title.lower() or symbol_upper.lower() in summary.lower():
                        all_articles.append({
                            "id": entry.get("id", entry.get("link", "")),
                            "title": title,
                            "source": source_name,
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                            "summary": summary[:300],
                        })
            except (httpx.HTTPError, Exception) as e:
                logger.warning("news_rss_failed", source=source_name, error=str(e))

        if not all_articles:
            return [
                h for h in DEMO_HEADLINES
                if h["source"] in ("coindesk", "cointelegraph")
            ]

        return all_articles

    async def get_recent_headlines(
        self, symbol: str, hours: int = 24
    ) -> list[dict[str, Any]]:
        """Aggregate headlines from all news sources within the time window."""
        symbol_upper = symbol.upper().replace("USDT", "")
        logger.info("news_headlines_aggregate", symbol=symbol_upper, hours=hours)

        headlines: list[dict[str, Any]] = []

        # Fetch from all sources
        cryptopanic = await self.get_cryptopanic_news(symbol)
        headlines.extend(cryptopanic)

        rss = await self.get_rss_feeds(symbol)
        headlines.extend(rss)

        # Deduplicate by title
        seen: set[str] = set()
        unique: list[dict[str, Any]] = []
        for h in headlines:
            title = h.get("title", "")
            if title and title not in seen:
                seen.add(title)
                unique.append(h)

        logger.info("news_headlines_collected", count=len(unique), symbol=symbol_upper)
        return unique

    @staticmethod
    def _map_cryptopanic_sentiment(votes: dict[str, Any]) -> str:
        """Map CryptoPanic vote counts to sentiment label."""
        positive = votes.get("positive", 0)
        negative = votes.get("negative", 0)
        if positive > negative * 2:
            return "positive"
        if negative > positive * 2:
            return "negative"
        return "neutral"

    async def health_check(self) -> dict[str, Any]:
        """Check news source connectivity."""
        results: dict[str, bool] = {}
        client = await self._get_client()

        for source_name, feed_url in RSS_FEEDS.items():
            try:
                resp = await client.get(feed_url)
                results[source_name] = resp.status_code == 200
            except Exception:
                results[source_name] = False

        has_cryptopanic = bool(self.cryptopanic_api_key)
        return {
            "healthy": any(results.values()) or has_cryptopanic,
            "mode": "live" if has_cryptopanic else "rss_only",
            "source": "news",
            "feeds": results,
            "cryptopanic_configured": has_cryptopanic,
        }
