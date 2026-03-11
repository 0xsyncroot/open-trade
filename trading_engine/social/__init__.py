"""Social data crawling and sentiment analysis modules."""

from trading_engine.social.base import BaseCrawler
from trading_engine.social.twitter_crawler import TwitterCrawler
from trading_engine.social.telegram_crawler import TelegramCrawler
from trading_engine.social.reddit_crawler import RedditCrawler
from trading_engine.social.news_crawler import NewsCrawler
from trading_engine.social.onchain_tracker import OnchainTracker
from trading_engine.social.sentiment_analyzer import SentimentAnalyzer
from trading_engine.social.aggregator import SentimentAggregator
from trading_engine.social.zeroclaw_adapter import ZeroClawSentimentAdapter

__all__ = [
    "BaseCrawler",
    "TwitterCrawler",
    "TelegramCrawler",
    "RedditCrawler",
    "NewsCrawler",
    "OnchainTracker",
    "SentimentAnalyzer",
    "SentimentAggregator",
    "ZeroClawSentimentAdapter",
]
