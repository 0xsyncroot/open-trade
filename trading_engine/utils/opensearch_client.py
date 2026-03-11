"""OpenSearch client for storing and querying trade data."""

from typing import Any

import structlog
from opensearchpy import AsyncOpenSearch

from config.settings import OpenSearchConfig
from trading_engine.core.models import Order, Trade

logger = structlog.get_logger(__name__)


class OpenSearchClient:
    """Async OpenSearch client for trade data persistence."""

    def __init__(self, config: OpenSearchConfig) -> None:
        self.config = config
        self._client: AsyncOpenSearch | None = None

    @property
    def client(self) -> AsyncOpenSearch:
        if self._client is None:
            raise RuntimeError("OpenSearch client not connected. Call connect() first.")
        return self._client

    async def connect(self) -> None:
        self._client = AsyncOpenSearch(
            hosts=[{"host": self.config.host, "port": self.config.port}],
            http_auth=(self.config.username, self.config.password),
            use_ssl=self.config.use_ssl,
            verify_certs=self.config.verify_certs,
        )
        logger.info("opensearch_connected", host=self.config.host, port=self.config.port)

    async def disconnect(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None

    async def ensure_indices(self) -> None:
        """Create indices if they don't exist."""
        for name, mapping in self._index_mappings().items():
            index = f"{self.config.index_prefix}-{name}"
            exists = await self.client.indices.exists(index)
            if not exists:
                await self.client.indices.create(index, body=mapping)
                logger.info("index_created", index=index)

    async def index_trade(self, trade: Trade) -> None:
        """Index a trade document."""
        index = f"{self.config.index_prefix}-trades"
        await self.client.index(
            index=index,
            id=trade.id,
            body=trade.model_dump(mode="json"),
        )

    async def index_order(self, order: Order) -> None:
        """Index an order document."""
        index = f"{self.config.index_prefix}-orders"
        await self.client.index(
            index=index,
            id=order.id,
            body=order.model_dump(mode="json"),
        )

    # ── Agent actions ────────────────────────────────────────────

    async def index_agent_action(self, action: dict[str, Any]) -> None:
        """Persist an agent action to OpenSearch."""
        doc_id = action.get("actionId") or None
        await self.client.index(index="ot-agent-actions", id=doc_id, body=action)

    async def search_agent_actions(
        self, limit: int = 50, offset: int = 0
    ) -> tuple[list[dict[str, Any]], int]:
        """Query agent actions, returns (items, total)."""
        try:
            result = await self.client.search(
                index="ot-agent-actions",
                body={
                    "query": {"match_all": {}},
                    "size": limit,
                    "from": offset,
                    "sort": [{"timestamp": {"order": "desc"}}],
                },
            )
            hits = result["hits"]
            return [h["_source"] for h in hits["hits"]], hits["total"]["value"]
        except Exception:
            return [], 0

    # ── Strategies ─────────────────────────────────────────────

    async def index_strategy(self, strategy_id: str, data: dict[str, Any]) -> None:
        """Persist a strategy config to OpenSearch."""
        await self.client.index(index="ot-strategies", id=strategy_id, body=data)

    async def list_strategies(self) -> list[dict[str, Any]]:
        """Load all strategies from OpenSearch."""
        try:
            result = await self.client.search(
                index="ot-strategies",
                body={"query": {"match_all": {}}, "size": 200},
            )
            return [h["_source"] for h in result["hits"]["hits"]]
        except Exception:
            return []

    async def delete_strategy(self, strategy_id: str) -> None:
        """Delete a strategy from OpenSearch."""
        try:
            await self.client.delete(index="ot-strategies", id=strategy_id)
        except Exception:
            pass

    async def search_trades(
        self, symbol: str | None = None, limit: int = 100, **filters: Any
    ) -> list[dict[str, Any]]:
        """Search trade history."""
        index = f"{self.config.index_prefix}-trades"
        query: dict[str, Any] = {"bool": {"must": []}}

        if symbol:
            query["bool"]["must"].append({"match": {"symbol": symbol}})
        for key, value in filters.items():
            query["bool"]["must"].append({"match": {key: value}})

        if not query["bool"]["must"]:
            query = {"match_all": {}}

        result = await self.client.search(
            index=index,
            body={"query": query, "size": limit, "sort": [{"timestamp": {"order": "desc"}}]},
        )
        return [hit["_source"] for hit in result["hits"]["hits"]]

    def _index_mappings(self) -> dict[str, dict[str, Any]]:
        return {
            "trades": {
                "mappings": {
                    "properties": {
                        "id": {"type": "keyword"},
                        "order_id": {"type": "keyword"},
                        "exchange": {"type": "keyword"},
                        "symbol": {"type": "keyword"},
                        "side": {"type": "keyword"},
                        "quantity": {"type": "double"},
                        "price": {"type": "double"},
                        "fee": {"type": "double"},
                        "fee_currency": {"type": "keyword"},
                        "timestamp": {"type": "date"},
                    }
                }
            },
            "orders": {
                "mappings": {
                    "properties": {
                        "id": {"type": "keyword"},
                        "exchange": {"type": "keyword"},
                        "symbol": {"type": "keyword"},
                        "side": {"type": "keyword"},
                        "order_type": {"type": "keyword"},
                        "quantity": {"type": "double"},
                        "price": {"type": "double"},
                        "status": {"type": "keyword"},
                        "strategy_id": {"type": "keyword"},
                        "created_at": {"type": "date"},
                        "updated_at": {"type": "date"},
                    }
                }
            },
        }
