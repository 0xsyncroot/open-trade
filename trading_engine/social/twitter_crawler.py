"""X/Twitter social data crawler for crypto sentiment.

.. deprecated::
    This crawler is deprecated. Use ZeroClaw's native ``web_search`` / ``web_fetch``
    tools to gather Twitter data, then feed it into ``ot_ingest_sentiment``.
    See ``zeroclaw/SKILL.md`` for the recommended workflow.
"""

import os
import time
from datetime import datetime, timezone
from typing import Any

import httpx
import structlog

from trading_engine.social.base import BaseCrawler
from trading_engine.social.demo_data import DEMO_TWEETS

logger = structlog.get_logger(__name__)


class TwitterCrawler(BaseCrawler):
    """Crawls X/Twitter for crypto-related tweets using API v2."""

    def __init__(self, bearer_token: str | None = None) -> None:
        self.bearer_token = bearer_token or os.getenv("TWITTER_BEARER_TOKEN")
        self.base_url = "https://api.twitter.com/2"
        self.demo_mode = not bool(self.bearer_token)
        self._tweet_counts: dict[str, list[float]] = {}  # symbol -> timestamps

        headers = {}
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"
        super().__init__(headers=headers)

        if self.demo_mode:
            logger.info("twitter_crawler_demo_mode", reason="no bearer token configured")

    async def search_cashtags(self, symbol: str, limit: int = 100) -> list[dict[str, Any]]:
        """Search for cashtag mentions like $BTC, $ETH."""
        symbol_upper = symbol.upper().replace("USDT", "")
        logger.info("twitter_search_cashtags", symbol=symbol_upper, limit=limit)

        if self.demo_mode:
            return [t for t in DEMO_TWEETS if f"${symbol_upper}" in t["text"]][:limit]

        client = await self._get_client()
        try:
            resp = await client.get(
                f"{self.base_url}/tweets/search/recent",
                params={
                    "query": f"${symbol_upper} lang:en -is:retweet",
                    "max_results": min(limit, 100),
                    "tweet.fields": "author_id,created_at,public_metrics",
                    "expansions": "author_id",
                    "user.fields": "public_metrics",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            tweets = self._parse_tweets(data)
            self._record_volume(symbol_upper, len(tweets))
            return tweets
        except httpx.HTTPError as e:
            logger.error("twitter_search_failed", symbol=symbol_upper, error=str(e))
            return []

    async def get_kol_tweets(
        self, influencers: list[str], limit: int = 50
    ) -> list[dict[str, Any]]:
        """Track tweets from key opinion leaders."""
        logger.info("twitter_kol_fetch", influencer_count=len(influencers), limit=limit)

        if self.demo_mode:
            return DEMO_TWEETS[:limit]

        client = await self._get_client()
        all_tweets: list[dict[str, Any]] = []
        for username in influencers:
            try:
                resp = await client.get(
                    f"{self.base_url}/tweets/search/recent",
                    params={
                        "query": f"from:{username} (crypto OR bitcoin OR ethereum)",
                        "max_results": min(limit, 100),
                        "tweet.fields": "author_id,created_at,public_metrics",
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                all_tweets.extend(self._parse_tweets(data))
            except httpx.HTTPError as e:
                logger.warning("twitter_kol_failed", username=username, error=str(e))
        return all_tweets[:limit]

    async def detect_volume_spike(self, symbol: str) -> dict[str, Any]:
        """Detect unusual tweet volume for a symbol."""
        symbol_upper = symbol.upper().replace("USDT", "")
        logger.info("twitter_volume_check", symbol=symbol_upper)

        if self.demo_mode:
            return {
                "symbol": symbol_upper,
                "current_rate": 145.0,
                "average_rate": 80.0,
                "spike_ratio": 1.81,
                "is_spike": True,
                "demo": True,
            }

        timestamps = self._tweet_counts.get(symbol_upper, [])
        now = time.time()
        recent = [t for t in timestamps if now - t < 3600]
        older = [t for t in timestamps if 3600 <= now - t < 7200]
        current_rate = float(len(recent))
        avg_rate = float(len(older)) if older else current_rate
        spike_ratio = current_rate / avg_rate if avg_rate > 0 else 1.0

        return {
            "symbol": symbol_upper,
            "current_rate": current_rate,
            "average_rate": avg_rate,
            "spike_ratio": round(spike_ratio, 2),
            "is_spike": spike_ratio > 1.5,
        }

    def _parse_tweets(self, data: dict[str, Any]) -> list[dict[str, Any]]:
        """Parse Twitter API v2 response into normalized tweet dicts."""
        tweets = []
        users = {}
        for user in data.get("includes", {}).get("users", []):
            users[user["id"]] = user

        for tweet in data.get("data", []):
            metrics = tweet.get("public_metrics", {})
            author_id = tweet.get("author_id", "")
            author_info = users.get(author_id, {})
            tweets.append({
                "id": tweet["id"],
                "text": tweet.get("text", ""),
                "author": author_info.get("username", author_id),
                "followers_count": author_info.get("public_metrics", {}).get("followers_count", 0),
                "retweet_count": metrics.get("retweet_count", 0),
                "like_count": metrics.get("like_count", 0),
                "created_at": tweet.get("created_at", ""),
                "sentiment_score": 0.0,
            })
        return tweets

    def _record_volume(self, symbol: str, count: int) -> None:
        """Record tweet volume for spike detection."""
        now = time.time()
        if symbol not in self._tweet_counts:
            self._tweet_counts[symbol] = []
        self._tweet_counts[symbol].extend([now] * count)
        # Keep only last 2 hours
        cutoff = now - 7200
        self._tweet_counts[symbol] = [
            t for t in self._tweet_counts[symbol] if t > cutoff
        ]

    async def health_check(self) -> dict[str, Any]:
        """Check Twitter API connectivity."""
        if self.demo_mode:
            return {"healthy": True, "mode": "demo", "source": "twitter"}
        try:
            client = await self._get_client()
            resp = await client.get(
                f"{self.base_url}/tweets/search/recent",
                params={"query": "bitcoin", "max_results": 10},
            )
            return {
                "healthy": resp.status_code == 200,
                "mode": "live",
                "source": "twitter",
                "status_code": resp.status_code,
            }
        except Exception as e:
            return {"healthy": False, "mode": "live", "source": "twitter", "error": str(e)}
