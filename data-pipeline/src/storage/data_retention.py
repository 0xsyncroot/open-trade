"""Data retention policy management for OpenSearch indices.

Retention policies:
  - Raw tick data (trades, orderbook): 7 days
  - Kline data: 1 year (365 days)
  - Aggregated indicators: permanent (no deletion)

Implements both ISM (Index State Management) policy creation and
a manual cleanup fallback for deleting old indices by date pattern.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import structlog

from ..indexing.opensearch_client import OpenSearchIndexer

logger = structlog.get_logger()


@dataclass
class RetentionPolicy:
    """Defines how long data is retained for an index pattern."""

    index_pattern: str
    retention_days: int  # 0 = permanent
    description: str


# Default retention policies per architecture spec
DEFAULT_POLICIES = [
    RetentionPolicy(
        index_pattern="open-trade-trades-*",
        retention_days=7,
        description="Raw trade tick data - 7 day retention",
    ),
    RetentionPolicy(
        index_pattern="open-trade-orderbook-*",
        retention_days=7,
        description="Order book snapshots - 7 day retention",
    ),
    RetentionPolicy(
        index_pattern="open-trade-tickers-*",
        retention_days=7,
        description="Ticker updates - 7 day retention",
    ),
    RetentionPolicy(
        index_pattern="open-trade-klines-*",
        retention_days=365,
        description="Candlestick data - 1 year retention",
    ),
    RetentionPolicy(
        index_pattern="open-trade-indicators-*",
        retention_days=0,
        description="Aggregated indicators - permanent retention",
    ),
]


def _build_ism_policy(policy_name: str, retention_days: int) -> dict:
    """Build an OpenSearch ISM policy for index lifecycle management."""
    if retention_days == 0:
        # Permanent: only rollover, no delete
        return {
            "policy": {
                "description": f"ISM policy for {policy_name} (permanent)",
                "default_state": "hot",
                "states": [
                    {
                        "name": "hot",
                        "actions": [{"rollover": {"min_index_age": "30d"}}],
                        "transitions": [
                            {"state_name": "warm", "conditions": {"min_index_age": "30d"}}
                        ],
                    },
                    {
                        "name": "warm",
                        "actions": [
                            {"replica_count": {"number_of_replicas": 1}},
                            {"force_merge": {"max_num_segments": 1}},
                        ],
                        "transitions": [],
                    },
                ],
                "ism_template": [{"index_patterns": [f"open-trade-indicators-*"]}],
            }
        }

    return {
        "policy": {
            "description": f"ISM policy for {policy_name} ({retention_days}d retention)",
            "default_state": "hot",
            "states": [
                {
                    "name": "hot",
                    "actions": [],
                    "transitions": [
                        {
                            "state_name": "delete",
                            "conditions": {"min_index_age": f"{retention_days}d"},
                        }
                    ],
                },
                {
                    "name": "delete",
                    "actions": [{"delete": {}}],
                    "transitions": [],
                },
            ],
            "ism_template": [{"index_patterns": [policy_name]}],
        }
    }


class DataRetentionManager:
    """Manages data retention for OpenSearch indices.

    Supports two modes:
      1. ISM policies (preferred): Creates OpenSearch ISM policies that
         automatically manage index lifecycle.
      2. Manual cleanup: Directly deletes indices older than retention period
         based on date suffix parsing. Use as a fallback or for immediate cleanup.
    """

    def __init__(self, indexer: OpenSearchIndexer, policies: list[RetentionPolicy] | None = None):
        self.indexer = indexer
        self.policies = policies or DEFAULT_POLICIES

    async def setup_ism_policies(self) -> None:
        """Create ISM policies in OpenSearch for automatic index lifecycle management."""
        client = self.indexer._client
        if not client:
            logger.error("retention.no_client")
            return

        for policy in self.policies:
            policy_name = self._policy_name(policy.index_pattern)
            ism_body = _build_ism_policy(policy.index_pattern, policy.retention_days)

            try:
                await client.transport.perform_request(
                    "PUT",
                    f"/_plugins/_ism/policies/{policy_name}",
                    body=ism_body,
                )
                logger.info(
                    "retention.ism_policy_created",
                    name=policy_name,
                    retention_days=policy.retention_days,
                    pattern=policy.index_pattern,
                )
            except Exception as e:
                # Policy may already exist, try update
                try:
                    existing = await client.transport.perform_request(
                        "GET", f"/_plugins/_ism/policies/{policy_name}"
                    )
                    seq_no = existing.get("_seq_no", 0)
                    primary_term = existing.get("_primary_term", 1)
                    await client.transport.perform_request(
                        "PUT",
                        f"/_plugins/_ism/policies/{policy_name}"
                        f"?if_seq_no={seq_no}&if_primary_term={primary_term}",
                        body=ism_body,
                    )
                    logger.info("retention.ism_policy_updated", name=policy_name)
                except Exception as update_err:
                    logger.warning(
                        "retention.ism_policy_error",
                        name=policy_name,
                        error=str(update_err),
                    )

    async def cleanup_old_indices(self, dry_run: bool = False) -> dict:
        """Manually delete indices that exceed their retention period.

        Parses date suffixes from index names (e.g., open-trade-trades-2024.01.15)
        and deletes indices older than the configured retention.

        Args:
            dry_run: If True, only report what would be deleted without acting.

        Returns:
            Summary dict with deleted/skipped/errors counts and index lists.
        """
        client = self.indexer._client
        if not client:
            logger.error("retention.no_client")
            return {"error": "no client connection"}

        now = datetime.now(timezone.utc)
        result = {"deleted": [], "skipped": [], "permanent": [], "errors": []}

        for policy in self.policies:
            if policy.retention_days == 0:
                # Permanent retention - never delete
                try:
                    indices = await client.indices.get(index=policy.index_pattern)
                    result["permanent"].extend(list(indices.keys()))
                except Exception:
                    pass
                continue

            cutoff = now - timedelta(days=policy.retention_days)

            try:
                indices = await client.indices.get(index=policy.index_pattern)
            except Exception:
                continue

            for index_name in indices:
                index_date = self._parse_index_date(index_name)
                if index_date is None:
                    result["skipped"].append(index_name)
                    continue

                if index_date < cutoff:
                    if dry_run:
                        result["deleted"].append(index_name)
                        logger.info("retention.would_delete", index=index_name,
                                    age_days=(now - index_date).days)
                    else:
                        try:
                            await client.indices.delete(index=index_name)
                            result["deleted"].append(index_name)
                            logger.info("retention.deleted", index=index_name,
                                        age_days=(now - index_date).days)
                        except Exception as e:
                            result["errors"].append({"index": index_name, "error": str(e)})
                            logger.error("retention.delete_error",
                                         index=index_name, error=str(e))
                else:
                    result["skipped"].append(index_name)

        logger.info(
            "retention.cleanup_complete",
            deleted=len(result["deleted"]),
            skipped=len(result["skipped"]),
            permanent=len(result["permanent"]),
            errors=len(result["errors"]),
            dry_run=dry_run,
        )
        return result

    def _parse_index_date(self, index_name: str) -> datetime | None:
        """Extract date from index name suffix.

        Supports formats:
          - open-trade-trades-2024.01.15  (dot-separated)
          - open-trade-trades-2024-01-15  (dash-separated)
        """
        # First try dot-separated date in last segment
        last_segment = index_name.rsplit("-", 1)[-1]
        date_parts = last_segment.split(".")
        if len(date_parts) == 3:
            try:
                return datetime(
                    int(date_parts[0]), int(date_parts[1]), int(date_parts[2]),
                    tzinfo=timezone.utc,
                )
            except (ValueError, IndexError):
                pass

        # Try dash-separated: take last 3 dash-segments as YYYY-MM-DD
        parts = index_name.rsplit("-", 3)
        if len(parts) >= 4:
            try:
                date_str = "-".join(parts[-3:])
                return datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except (ValueError, IndexError):
                pass

        return None

    def _policy_name(self, index_pattern: str) -> str:
        """Generate ISM policy name from index pattern."""
        return index_pattern.rstrip("*").rstrip("-") + "-policy"

    def get_policy_summary(self) -> list[dict]:
        """Return human-readable summary of all retention policies."""
        return [
            {
                "pattern": p.index_pattern,
                "retention": f"{p.retention_days} days" if p.retention_days > 0 else "permanent",
                "description": p.description,
            }
            for p in self.policies
        ]
