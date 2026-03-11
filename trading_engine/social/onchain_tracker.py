"""On-chain data tracking for whale movements and exchange flows.

.. deprecated::
    This crawler is deprecated. Use ZeroClaw's native ``http_request``
    tools to gather on-chain data (Whale Alert, Etherscan APIs), then feed it
    into ``ot_ingest_sentiment``. See ``zeroclaw/SKILL.md`` for the recommended workflow.
"""

import os
from typing import Any

import httpx
import structlog

from trading_engine.social.base import BaseCrawler
from trading_engine.social.demo_data import DEMO_WHALE_TXS, DEMO_EXCHANGE_FLOW

logger = structlog.get_logger(__name__)

# Known exchange wallet labels for flow detection
EXCHANGE_LABELS = {
    "binance", "coinbase", "kraken", "bitfinex", "huobi", "okx",
    "bybit", "kucoin", "gate.io", "gemini",
}


class OnchainTracker(BaseCrawler):
    """Tracks on-chain data: whale transactions, exchange flows, accumulation/distribution."""

    def __init__(
        self,
        whale_alert_key: str | None = None,
        etherscan_key: str | None = None,
    ) -> None:
        self.whale_alert_key = whale_alert_key or os.getenv("WHALE_ALERT_API_KEY")
        self.etherscan_key = etherscan_key or os.getenv("ETHERSCAN_API_KEY")
        self.demo_mode = not bool(self.whale_alert_key)

        super().__init__(headers={"User-Agent": "OpenTrade/1.0"})

        if self.demo_mode:
            logger.info("onchain_tracker_demo_mode", reason="no whale alert key")

    async def get_whale_transactions(
        self, symbol: str, min_usd: float = 1_000_000
    ) -> list[dict[str, Any]]:
        """Get large transfers above the USD threshold."""
        symbol_upper = symbol.upper().replace("USDT", "")
        logger.info("onchain_whale_txs", symbol=symbol_upper, min_usd=min_usd)

        if self.demo_mode:
            return [
                tx for tx in DEMO_WHALE_TXS
                if tx["symbol"] == symbol_upper and tx["usd_value"] >= min_usd
            ]

        client = await self._get_client()
        try:
            import time
            resp = await client.get(
                "https://api.whale-alert.io/v1/transactions",
                params={
                    "api_key": self.whale_alert_key,
                    "min_value": int(min_usd),
                    "currency": symbol_upper.lower(),
                    "start": int(time.time()) - 86400,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return self._parse_whale_transactions(data, symbol_upper)
        except httpx.HTTPError as e:
            logger.error("onchain_whale_txs_failed", error=str(e))
            return [
                tx for tx in DEMO_WHALE_TXS
                if tx["symbol"] == symbol_upper and tx["usd_value"] >= min_usd
            ]

    async def get_exchange_flow(self, symbol: str) -> dict[str, Any]:
        """Get exchange inflow/outflow for a symbol (net flow analysis)."""
        symbol_upper = symbol.upper().replace("USDT", "")
        logger.info("onchain_exchange_flow", symbol=symbol_upper)

        if self.demo_mode:
            flow = {**DEMO_EXCHANGE_FLOW, "symbol": symbol_upper}
            return flow

        txs = await self.get_whale_transactions(symbol, min_usd=500_000)
        inflow = 0.0
        outflow = 0.0

        for tx in txs:
            direction = tx.get("direction", "")
            amount = tx.get("amount", 0.0)
            if direction == "exchange_inflow":
                inflow += amount
            elif direction == "exchange_outflow":
                outflow += amount

        net_flow = inflow - outflow
        return {
            "symbol": symbol_upper,
            "inflow": round(inflow, 4),
            "outflow": round(outflow, 4),
            "net_flow": round(net_flow, 4),
            "interpretation": "net_inflow" if net_flow > 0 else "net_outflow",
            "period_hours": 24,
        }

    async def detect_accumulation(self, symbol: str) -> dict[str, Any]:
        """Detect accumulation signal: large outflows from exchanges = buying pressure."""
        symbol_upper = symbol.upper().replace("USDT", "")
        logger.info("onchain_accumulation_check", symbol=symbol_upper)

        flow = await self.get_exchange_flow(symbol)
        net_flow = flow.get("net_flow", 0.0)
        is_accumulation = net_flow < 0  # Net outflow = coins leaving exchanges

        return {
            "symbol": symbol_upper,
            "signal": "accumulation" if is_accumulation else "neutral",
            "confidence": min(abs(net_flow) / 5000.0, 1.0),
            "net_flow": net_flow,
            "interpretation": (
                "Coins leaving exchanges - holders accumulating"
                if is_accumulation
                else "No significant accumulation signal"
            ),
        }

    async def detect_distribution(self, symbol: str) -> dict[str, Any]:
        """Detect distribution signal: large inflows to exchanges = sell pressure."""
        symbol_upper = symbol.upper().replace("USDT", "")
        logger.info("onchain_distribution_check", symbol=symbol_upper)

        flow = await self.get_exchange_flow(symbol)
        net_flow = flow.get("net_flow", 0.0)
        is_distribution = net_flow > 0  # Net inflow = coins entering exchanges

        return {
            "symbol": symbol_upper,
            "signal": "distribution" if is_distribution else "neutral",
            "confidence": min(abs(net_flow) / 5000.0, 1.0),
            "net_flow": net_flow,
            "interpretation": (
                "Coins entering exchanges - potential sell pressure"
                if is_distribution
                else "No significant distribution signal"
            ),
        }

    def _parse_whale_transactions(
        self, data: dict[str, Any], symbol: str
    ) -> list[dict[str, Any]]:
        """Parse Whale Alert API response."""
        txs = []
        for tx in data.get("transactions", []):
            from_label = tx.get("from", {}).get("owner", "unknown_wallet")
            to_label = tx.get("to", {}).get("owner", "unknown_wallet")
            direction = self._classify_direction(from_label, to_label)
            txs.append({
                "id": tx.get("id", ""),
                "hash": tx.get("hash", ""),
                "symbol": symbol,
                "amount": tx.get("amount", 0.0),
                "usd_value": tx.get("amount_usd", 0.0),
                "from_label": from_label,
                "to_label": to_label,
                "direction": direction,
                "timestamp": tx.get("timestamp", ""),
            })
        return txs

    @staticmethod
    def _classify_direction(from_label: str, to_label: str) -> str:
        """Classify transaction direction based on exchange labels."""
        from_is_exchange = from_label.lower() in EXCHANGE_LABELS
        to_is_exchange = to_label.lower() in EXCHANGE_LABELS
        if to_is_exchange and not from_is_exchange:
            return "exchange_inflow"
        if from_is_exchange and not to_is_exchange:
            return "exchange_outflow"
        if from_is_exchange and to_is_exchange:
            return "inter_exchange"
        return "transfer"

    async def health_check(self) -> dict[str, Any]:
        """Check on-chain API connectivity."""
        if self.demo_mode:
            return {"healthy": True, "mode": "demo", "source": "onchain"}
        try:
            client = await self._get_client()
            resp = await client.get(
                "https://api.whale-alert.io/v1/status",
                params={"api_key": self.whale_alert_key},
            )
            return {
                "healthy": resp.status_code == 200,
                "mode": "live",
                "source": "onchain",
                "status_code": resp.status_code,
            }
        except Exception as e:
            return {"healthy": False, "mode": "live", "source": "onchain", "error": str(e)}
