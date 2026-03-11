"""Reddit crypto sentiment crawler.

.. deprecated::
    This crawler is deprecated. Use ZeroClaw's native ``web_fetch`` / ``http_request``
    tools to gather Reddit data, then feed it into ``ot_ingest_sentiment``.
    See ``zeroclaw/SKILL.md`` for the recommended workflow.
"""

from typing import Any

import httpx
import structlog

from trading_engine.social.base import BaseCrawler
from trading_engine.social.demo_data import DEMO_POSTS

logger = structlog.get_logger(__name__)

DEFAULT_SUBREDDITS = ["cryptocurrency", "bitcoin", "ethtrader", "CryptoMarkets"]


class RedditCrawler(BaseCrawler):
    """Crawls Reddit for crypto sentiment using the public JSON API."""

    def __init__(self) -> None:
        super().__init__(
            headers={"User-Agent": "OpenTrade/1.0 (crypto sentiment crawler)"},
            follow_redirects=True,
        )

    async def get_hot_posts(
        self, subreddit: str = "cryptocurrency", limit: int = 25
    ) -> list[dict[str, Any]]:
        """Get hot posts from a subreddit."""
        logger.info("reddit_fetch_hot", subreddit=subreddit, limit=limit)

        client = await self._get_client()
        try:
            resp = await client.get(
                f"https://www.reddit.com/r/{subreddit}/hot.json",
                params={"limit": limit},
            )
            resp.raise_for_status()
            data = resp.json()
            return self._parse_posts(data, subreddit)
        except httpx.HTTPError as e:
            logger.warning("reddit_fetch_failed", subreddit=subreddit, error=str(e))
            return [p for p in DEMO_POSTS if p["subreddit"] == subreddit][:limit]

    async def get_symbol_mentions(
        self, symbol: str, subreddits: list[str] | None = None
    ) -> dict[str, Any]:
        """Count mentions of a symbol across subreddits."""
        symbol_upper = symbol.upper().replace("USDT", "")
        subs = subreddits or DEFAULT_SUBREDDITS
        logger.info("reddit_symbol_mentions", symbol=symbol_upper, subreddits=subs)

        client = await self._get_client()
        mention_counts: dict[str, int] = {}
        total = 0

        for sub in subs:
            try:
                resp = await client.get(
                    f"https://www.reddit.com/r/{sub}/search.json",
                    params={"q": symbol_upper, "restrict_sr": "on", "sort": "new", "limit": 25},
                )
                resp.raise_for_status()
                data = resp.json()
                count = len(data.get("data", {}).get("children", []))
                mention_counts[sub] = count
                total += count
            except httpx.HTTPError as e:
                logger.warning("reddit_search_failed", subreddit=sub, error=str(e))
                mention_counts[sub] = 0

        if total == 0:
            return {
                "symbol": symbol_upper,
                "total_mentions": 8,
                "by_subreddit": {"cryptocurrency": 4, "bitcoin": 2, "CryptoMarkets": 2},
                "demo": True,
            }

        return {
            "symbol": symbol_upper,
            "total_mentions": total,
            "by_subreddit": mention_counts,
        }

    async def get_sentiment_threads(self, symbol: str) -> dict[str, Any]:
        """Estimate bullish/bearish ratio from recent threads."""
        symbol_upper = symbol.upper().replace("USDT", "")
        logger.info("reddit_sentiment_threads", symbol=symbol_upper)

        client = await self._get_client()
        bullish = 0
        bearish = 0
        neutral = 0
        bullish_words = {"bullish", "moon", "pump", "buy", "long", "ath", "breakout", "accumulate"}
        bearish_words = {"bearish", "dump", "crash", "sell", "short", "fud", "scam", "rug"}

        try:
            resp = await client.get(
                f"https://www.reddit.com/r/cryptocurrency/search.json",
                params={"q": symbol_upper, "sort": "new", "limit": 50, "restrict_sr": "on"},
            )
            resp.raise_for_status()
            data = resp.json()

            for child in data.get("data", {}).get("children", []):
                post = child.get("data", {})
                title_lower = post.get("title", "").lower()
                if any(w in title_lower for w in bullish_words):
                    bullish += 1
                elif any(w in title_lower for w in bearish_words):
                    bearish += 1
                else:
                    neutral += 1
        except httpx.HTTPError:
            return {
                "symbol": symbol_upper,
                "bullish": 12,
                "bearish": 5,
                "neutral": 8,
                "ratio": 2.4,
                "demo": True,
            }

        total = bullish + bearish + neutral
        if bearish > 0:
            ratio = bullish / bearish
        elif bullish > 0:
            ratio = float(bullish)
        else:
            ratio = 1.0

        return {
            "symbol": symbol_upper,
            "bullish": bullish,
            "bearish": bearish,
            "neutral": neutral,
            "ratio": round(ratio, 2),
            "total_analyzed": total,
        }

    @staticmethod
    def _parse_posts(data: dict[str, Any], subreddit: str) -> list[dict[str, Any]]:
        """Parse Reddit JSON API response into normalized post dicts."""
        posts = []
        for child in data.get("data", {}).get("children", []):
            post = child.get("data", {})
            if post.get("stickied"):
                continue
            posts.append({
                "id": post.get("id", ""),
                "title": post.get("title", ""),
                "subreddit": subreddit,
                "author": post.get("author", ""),
                "score": post.get("score", 0),
                "num_comments": post.get("num_comments", 0),
                "upvote_ratio": post.get("upvote_ratio", 0),
                "url": f"https://reddit.com{post.get('permalink', '')}",
                "created_utc": post.get("created_utc", 0),
            })
        return posts

    async def health_check(self) -> dict[str, Any]:
        """Check Reddit API connectivity."""
        try:
            client = await self._get_client()
            resp = await client.get(
                "https://www.reddit.com/r/cryptocurrency/hot.json",
                params={"limit": 1},
            )
            return {
                "healthy": resp.status_code == 200,
                "mode": "live",
                "source": "reddit",
                "status_code": resp.status_code,
            }
        except Exception as e:
            return {"healthy": False, "mode": "live", "source": "reddit", "error": str(e)}
