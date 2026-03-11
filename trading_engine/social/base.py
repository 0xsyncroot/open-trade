"""Base crawler with shared HTTP client management."""

from typing import Any

import httpx
import structlog

logger = structlog.get_logger(__name__)


class BaseCrawler:
    """Base class for all social/data crawlers with shared httpx client lifecycle."""

    def __init__(self, headers: dict[str, str] | None = None, follow_redirects: bool = False) -> None:
        self._client: httpx.AsyncClient | None = None
        self._default_headers = headers or {}
        self._follow_redirects = follow_redirects

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                headers=self._default_headers,
                timeout=httpx.Timeout(30.0),
                follow_redirects=self._follow_redirects,
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None
