"""Main pipeline orchestrator - connects collectors, processors, and indexers."""

import asyncio
import signal

import structlog

from .collectors.binance_ws import BinanceWebSocketCollector
from .config.settings import Settings
from .indexing.opensearch_client import OpenSearchIndexer
from .models.market_data import Kline, Trade, TickerUpdate
from .processors.batch_processor import BatchProcessor
from .processors.normalizer import DataNormalizer
from .aggregation.kline_aggregator import KlineAggregator
from .publishers.redis_publisher import RedisPublisher

logger = structlog.get_logger()


class MarketDataPipeline:
    """Orchestrates the full market data pipeline.

    Flow:
        Exchange WS -> Collector -> Normalizer -> BatchProcessor -> OpenSearch
                                      |                     |
                                 KlineAggregator       Redis Pub/Sub
                                      |                (latest prices,
                                  Indicators            event channels)
                                      |
                              OpenSearch (indicators index)
    """

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self.collector = BinanceWebSocketCollector(self.settings.exchange)
        self.normalizer = DataNormalizer()
        self.batch_processor = BatchProcessor(self.settings.pipeline, self.normalizer)
        self.indexer = OpenSearchIndexer(self.settings.opensearch)
        self.aggregator = KlineAggregator(self.settings.pipeline.indicator_window)
        self.publisher = RedisPublisher(self.settings.redis_url)
        self._running = False
        self._flush_task: asyncio.Task | None = None

    async def start(self) -> None:
        """Initialize connections and start the pipeline."""
        logger.info("pipeline.starting")

        await self.indexer.connect()
        await self.indexer.setup_templates()
        await self.publisher.connect()
        await self.collector.start()

        self._running = True
        self._flush_task = asyncio.create_task(self._periodic_flush())

        logger.info(
            "pipeline.started",
            symbols=len(self.settings.exchange.symbols),
            batch_size=self.settings.pipeline.batch_size,
        )

        await self._process_events()

    async def stop(self) -> None:
        """Gracefully shut down the pipeline."""
        logger.info("pipeline.stopping")
        self._running = False

        if self._flush_task:
            self._flush_task.cancel()

        # Flush remaining data
        remaining = self.batch_processor.flush_all()
        for index, docs in remaining:
            await self.indexer.bulk_index(index, docs)

        await self.collector.stop()
        await self.indexer.close()
        await self.publisher.close()
        logger.info("pipeline.stopped", stats=self.batch_processor.stats)

    async def _process_events(self) -> None:
        """Main event processing loop."""
        async for event in self.collector.events():
            if not self._running:
                break

            # Publish all events to Redis for trading engine consumption
            await self.publisher.publish_event(event)

            # Cache latest prices from trades and tickers
            if isinstance(event, Trade):
                await self.publisher.cache_latest_price(event.symbol, event.price)
            elif isinstance(event, TickerUpdate):
                await self.publisher.cache_latest_price(event.symbol, event.last_price)
                await self.publisher.cache_latest_ticker(
                    event.symbol, event.to_opensearch_doc()
                )

            # Process klines through aggregator for indicator enrichment
            if isinstance(event, Kline) and event.is_closed:
                aggregated = self.aggregator.process(event)
                if aggregated:
                    doc = aggregated.to_opensearch_doc()
                    doc["event_type"] = "aggregated_kline"
                    doc["unified_symbol"] = self.normalizer.normalize(event).get(
                        "unified_symbol", event.symbol
                    )
                    index = f"open-trade-indicators-{event.interval}"
                    await self.indexer.bulk_index(index, [doc])
                    await self.publisher.publish_aggregated(aggregated)

            # Standard event processing through batch pipeline
            batches = self.batch_processor.add(event)
            if batches:
                for index, docs in batches:
                    await self.indexer.bulk_index(index, docs)

    async def _periodic_flush(self) -> None:
        """Periodically flush buffers to ensure data freshness."""
        while self._running:
            await asyncio.sleep(self.settings.pipeline.flush_interval)
            batches = self.batch_processor.flush_all()
            for index, docs in batches:
                await self.indexer.bulk_index(index, docs)


async def run() -> None:
    """Entry point for the pipeline."""
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.dev.ConsoleRenderer(),
        ],
    )

    pipeline = MarketDataPipeline()
    loop = asyncio.get_event_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(pipeline.stop()))

    try:
        await pipeline.start()
    except KeyboardInterrupt:
        await pipeline.stop()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
