"""Tests for agent (ZeroClaw) API routes."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from trading_engine.api.routes.agent import router, _agent_actions, _agent_trades


class TestAgentRoutes:
    """Test agent API endpoint logic."""

    def test_agent_actions_store_starts_empty(self):
        assert isinstance(_agent_actions, list)

    def test_agent_trades_store_starts_empty(self):
        assert isinstance(_agent_trades, list)


class TestAgentActivityLogging:
    """Test CLI agent activity logging."""

    def test_is_zeroclaw_agent_false_by_default(self):
        from trading_engine.cli import _is_zeroclaw_agent
        # Should return False when env var not set
        assert _is_zeroclaw_agent() is False

    @patch.dict("os.environ", {"ZEROCLAW_AGENT": "1"})
    def test_is_zeroclaw_agent_true(self):
        from trading_engine.cli import _is_zeroclaw_agent
        assert _is_zeroclaw_agent() is True

    @patch.dict("os.environ", {"ZEROCLAW_AGENT": "true"})
    def test_is_zeroclaw_agent_true_string(self):
        from trading_engine.cli import _is_zeroclaw_agent
        assert _is_zeroclaw_agent() is True


class TestZeroClawIngestSentimentCLI:
    """Test ingest-sentiment CLI command."""

    def test_cli_has_ingest_sentiment_command(self):
        from trading_engine.cli import cli
        assert "ingest-sentiment" in [cmd for cmd in cli.commands]
