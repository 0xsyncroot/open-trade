"""Batch processor for buffering and flushing market events."""

import asyncio
import time

import structlog

from ..collectors.base import MarketEvent
from ..config.settings import PipelineSettings
from .normalizer import DataNormalizer

logger = structlog.get_logger()


class BatchProcessor:
    """Buffers market events and flushes them in batches to the indexer."""

    def __init__(self, settings: PipelineSettings, normalizer: DataNormalizer):
        self.settings = settings
        self.normalizer = normalizer
        self._buffers: dict[str, list[dict]] = {}
        self._last_flush = time.monotonic()
        self._total_processed = 0

    def add(self, event: MarketEvent) -> list[tuple[str, list[dict]]] | None:
        """Add an event to the buffer. Returns batch(es) ready for flushing, or None."""
        doc = self.normalizer.normalize(event)
        index = self.normalizer.get_index_name(event)

        if index not in self._buffers:
            self._buffers[index] = []
        self._buffers[index].append(doc)
        self._total_processed += 1

        return self._check_flush()

    def _check_flush(self) -> list[tuple[str, list[dict]]] | None:
        """Check if any buffers need flushing."""
        now = time.monotonic()
        elapsed = now - self._last_flush
        results = []

        for index, docs in list(self._buffers.items()):
            if len(docs) >= self.settings.batch_size or elapsed >= self.settings.flush_interval:
                results.append((index, docs))
                self._buffers[index] = []

        if results:
            self._last_flush = now
            logger.debug(
                "batch.flush",
                batches=len(results),
                total_docs=sum(len(d) for _, d in results),
                total_processed=self._total_processed,
            )

        return results if results else None

    def flush_all(self) -> list[tuple[str, list[dict]]]:
        """Force flush all buffers."""
        results = []
        for index, docs in self._buffers.items():
            if docs:
                results.append((index, docs))
        self._buffers.clear()
        self._last_flush = time.monotonic()
        return results

    @property
    def stats(self) -> dict:
        return {
            "total_processed": self._total_processed,
            "buffered": sum(len(d) for d in self._buffers.values()),
            "buffer_indices": list(self._buffers.keys()),
        }
