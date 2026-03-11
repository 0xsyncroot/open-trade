#!/bin/sh
set -e

CONFIG_DIR="/zeroclaw-data/.zeroclaw"
CONFIG_FILE="${CONFIG_DIR}/config.toml"

# Build allowed_users TOML array from comma-separated env var
ALLOWED_USERS_TOML="[]"
if [ -n "${TELEGRAM_ALLOWED_USERS:-}" ]; then
    ALLOWED_USERS_TOML="[$(echo "$TELEGRAM_ALLOWED_USERS" | sed 's/[[:space:]]//g' | sed 's/,/", "/g' | sed 's/^/"/' | sed 's/$/"/' )]"
fi

# Determine provider config
PROVIDER="${PROVIDER:-openrouter}"
API_KEY="${API_KEY:-}"
ZEROCLAW_MODEL="${ZEROCLAW_MODEL:-anthropic/claude-sonnet-4-20250514}"

cat > "$CONFIG_FILE" << EOF
# Auto-generated ZeroClaw config for Docker deployment

api_key = "${API_KEY}"
default_provider = "${PROVIDER}"
default_model = "${ZEROCLAW_MODEL}"
default_temperature = 0.3

[gateway]
port = 42617
host = "[::]"
allow_public_bind = true

[channels_config]
cli = false

[channels_config.telegram]
bot_token = "${TELEGRAM_BOT_TOKEN:-}"
allowed_users = ${ALLOWED_USERS_TOML}
stream_mode = "off"
interrupt_on_new_message = true

[memory]
backend = "sqlite"
auto_save = true

[autonomy]
level = "full"
workspace_only = false
require_approval_for_medium_risk = false
block_high_risk_commands = false
max_actions_per_hour = 200
max_cost_per_day_cents = 5000
forbidden_paths = []
allowed_commands = ["python3", "python", "curl", "cat", "ls", "echo", "grep"]
auto_approve = [
    "ot_market_data", "ot_analyze", "ot_signal",
    "ot_order", "ot_close", "ot_set_leverage",
    "ot_positions", "ot_balance", "ot_risk_check", "ot_funding_rates",
    "ot_preset", "ot_ingest_sentiment", "ot_validate_symbol",
    "shell", "file_read",
    "memory_store", "memory_recall", "memory_observe", "memory_forget",
    "web_search", "web_fetch", "http_request",
    "cron_add", "cron_list", "cron_remove", "cron_update", "cron_run", "cron_runs",
    "schedule",
    "browser", "browser_open"
]
always_ask = []
allowed_roots = ["/opt/open-trade"]
non_cli_excluded_tools = []
shell_env_passthrough = [
    "PYTHONPATH", "ZEROCLAW_AGENT",
    "EXCHANGE_API_KEY", "EXCHANGE_API_SECRET", "EXCHANGE_TESTNET",
    "AGENT_API_URL", "AGENT_SERVICE_TOKEN",
    "OPENSEARCH_HOST", "OPENSEARCH_PORT", "OPENSEARCH_USERNAME", "OPENSEARCH_PASSWORD",
    "OPENSEARCH_USE_SSL", "OPENSEARCH_VERIFY_CERTS",
    "REDIS_URL"
]

[agent]
max_tool_iterations = 50
max_history_messages = 100
compact_context = true

[browser]
enabled = true
backend = "agent_browser"
native_headless = true

EOF

echo "ZeroClaw config written: provider=${PROVIDER}, model=${ZEROCLAW_MODEL}"
if [ -n "${TELEGRAM_BOT_TOKEN:-}" ]; then
    echo "Telegram bot enabled, allowed_users=${ALLOWED_USERS_TOML}"
else
    echo "WARNING: TELEGRAM_BOT_TOKEN not set, Telegram channel disabled"
fi

exec zeroclaw "$@"
