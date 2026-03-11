"""OpenSearch client for indexing market data."""

from opensearchpy import AsyncOpenSearch, helpers
import structlog

from ..config.settings import OpenSearchSettings
from .index_templates import ALL_TEMPLATES

logger = structlog.get_logger()


class OpenSearchIndexer:
    """Manages OpenSearch connection and bulk indexing of market data."""

    def __init__(self, settings: OpenSearchSettings):
        self.settings = settings
        self._client: AsyncOpenSearch | None = None

    async def connect(self) -> None:
        self._client = AsyncOpenSearch(
            hosts=[{"host": self.settings.host, "port": self.settings.port}],
            http_auth=(self.settings.username, self.settings.password),
            use_ssl=self.settings.scheme == "https",
            verify_certs=self.settings.verify_certs,
            ssl_show_warn=self.settings.ssl_show_warn,
            timeout=30,
            max_retries=3,
            retry_on_timeout=True,
        )
        info = await self._client.info()
        logger.info("opensearch.connected", version=info["version"]["number"])

    async def close(self) -> None:
        if self._client:
            await self._client.close()
            self._client = None

    async def setup_templates(self) -> None:
        """Create or update all index templates."""
        for name, template in ALL_TEMPLATES.items():
            try:
                await self._client.indices.put_index_template(name=name, body=template)
                logger.info("opensearch.template_created", name=name)
            except Exception as e:
                logger.error("opensearch.template_error", name=name, error=str(e))

    async def bulk_index(self, index: str, documents: list[dict]) -> dict:
        """Bulk index documents into OpenSearch."""
        if not documents:
            return {"indexed": 0, "errors": 0}

        actions = [
            {"_index": index, "_source": doc}
            for doc in documents
        ]

        try:
            success, errors = await helpers.async_bulk(
                self._client,
                actions,
                raise_on_error=False,
                raise_on_exception=False,
                max_retries=2,
            )
            if errors:
                logger.warning("opensearch.bulk_errors", index=index, error_count=len(errors))
            return {"indexed": success, "errors": len(errors) if errors else 0}
        except Exception as e:
            logger.error("opensearch.bulk_failed", index=index, error=str(e))
            return {"indexed": 0, "errors": len(documents)}

    async def search(self, index: str, query: dict, size: int = 100) -> dict:
        """Execute a search query."""
        return await self._client.search(index=index, body=query, size=size)

    async def get_latest(self, index: str, symbol: str, count: int = 200) -> list[dict]:
        """Get the latest N documents for a symbol."""
        query = {
            "query": {"term": {"symbol": symbol.upper()}},
            "sort": [{"timestamp": {"order": "desc"}}],
            "size": count,
        }
        result = await self._client.search(index=index, body=query)
        return [hit["_source"] for hit in result["hits"]["hits"]]
