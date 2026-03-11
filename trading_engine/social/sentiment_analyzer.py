"""Multi-source sentiment analysis with weighted scoring."""

import re
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# Crypto-specific lexicon: word -> sentiment score (-1.0 to 1.0)
BULLISH_LEXICON: dict[str, float] = {
    "bullish": 0.7,
    "moon": 0.8,
    "mooning": 0.8,
    "pump": 0.6,
    "pumping": 0.7,
    "breakout": 0.7,
    "accumulate": 0.6,
    "accumulation": 0.6,
    "buy": 0.5,
    "buying": 0.5,
    "long": 0.5,
    "rocket": 0.7,
    "ath": 0.8,
    "all-time high": 0.8,
    "support held": 0.6,
    "support holding": 0.6,
    "reversal": 0.4,
    "undervalued": 0.5,
    "oversold": 0.5,
    "recovery": 0.5,
    "rally": 0.7,
    "surge": 0.7,
    "surging": 0.7,
    "adoption": 0.5,
    "institutional": 0.4,
    "etf": 0.4,
    "approval": 0.5,
    "bullrun": 0.8,
    "bull run": 0.8,
    "diamond hands": 0.6,
    "hodl": 0.5,
    "golden cross": 0.7,
    "upgrade": 0.4,
    "partnership": 0.4,
}

BEARISH_LEXICON: dict[str, float] = {
    "bearish": -0.7,
    "dump": -0.7,
    "dumping": -0.8,
    "crash": -0.8,
    "crashing": -0.9,
    "sell": -0.5,
    "selling": -0.5,
    "short": -0.5,
    "shorting": -0.6,
    "fud": -0.6,
    "scam": -0.8,
    "rug": -0.9,
    "rugpull": -0.9,
    "rug pull": -0.9,
    "liquidation": -0.7,
    "liquidated": -0.7,
    "resistance": -0.3,
    "overvalued": -0.5,
    "overbought": -0.5,
    "correction": -0.4,
    "dip": -0.3,
    "dipping": -0.4,
    "plunge": -0.8,
    "collapse": -0.9,
    "hack": -0.8,
    "hacked": -0.9,
    "exploit": -0.8,
    "vulnerability": -0.6,
    "ban": -0.7,
    "regulation": -0.3,
    "sec": -0.2,
    "lawsuit": -0.6,
    "death cross": -0.7,
    "capitulation": -0.8,
    "panic": -0.7,
    "fear": -0.5,
}

# Build lookup sorted by length (longest first) so multi-word phrases match before substrings.
# Single words use word-boundary regex; multi-word phrases use plain substring match.
_ALL_WORDS = {**BULLISH_LEXICON, **BEARISH_LEXICON}
_SORTED_ENTRIES: list[tuple[str, float, re.Pattern[str] | None]] = []
for _phrase, _score in sorted(_ALL_WORDS.items(), key=lambda x: -len(x[0])):
    if " " not in _phrase:
        _SORTED_ENTRIES.append((_phrase, _score, re.compile(r"\b" + re.escape(_phrase) + r"\b")))
    else:
        _SORTED_ENTRIES.append((_phrase, _score, None))


class SentimentAnalyzer:
    """Crypto-specific sentiment analyzer using keyword lexicon scoring."""

    def analyze_text(self, text: str) -> float:
        """Analyze a single text and return sentiment score from -1.0 to 1.0."""
        if not text:
            return 0.0

        text_lower = text.lower()
        scores: list[float] = []

        # Check multi-word phrases (longest first), then single words with word boundaries
        for phrase, score, pattern in _SORTED_ENTRIES:
            if pattern is not None:
                if pattern.search(text_lower):
                    scores.append(score)
            else:
                if phrase in text_lower:
                    scores.append(score)

        if not scores:
            return 0.0

        # Average of matched scores, clamped to [-1.0, 1.0]
        avg = sum(scores) / len(scores)
        return max(-1.0, min(1.0, round(avg, 3)))

    def analyze_batch(self, texts: list[str]) -> float:
        """Compute average sentiment across multiple texts."""
        if not texts:
            return 0.0

        scores = [self.analyze_text(t) for t in texts]
        non_zero = [s for s in scores if s != 0.0]

        if not non_zero:
            return 0.0

        avg = sum(non_zero) / len(non_zero)
        logger.info("sentiment_batch", total=len(texts), scored=len(non_zero), average=round(avg, 3))
        return round(avg, 3)

    def classify_news(self, headline: str) -> dict[str, Any]:
        """Classify a news headline as positive/negative/neutral with confidence."""
        score = self.analyze_text(headline)

        if score > 0.15:
            label = "positive"
        elif score < -0.15:
            label = "negative"
        else:
            label = "neutral"

        # Confidence based on score magnitude
        confidence = min(abs(score) / 0.7, 1.0)

        return {
            "headline": headline,
            "label": label,
            "score": score,
            "confidence": round(confidence, 3),
        }
