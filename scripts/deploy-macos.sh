#!/bin/bash
# Open Trade + ZeroClaw Deployment Script for macOS
# Usage: bash scripts/deploy-macos.sh [--setup|--start|--stop|--status]

set -euo pipefail

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENV_DIR="$PROJECT_DIR/.venv"
ZEROCLAW_CONFIG="$HOME/.zeroclaw/config.toml"
SKILL_DIR="$HOME/.zeroclaw/workspace/skills/open-trade"

log() { echo -e "${GREEN}[✓]${NC} $1"; }
warn() { echo -e "${YELLOW}[!]${NC} $1"; }
err() { echo -e "${RED}[✗]${NC} $1"; }
info() { echo -e "${BLUE}[i]${NC} $1"; }

# ============================================================
# Setup: Install all dependencies
# ============================================================
setup() {
    echo ""
    echo "═══════════════════════════════════════════════════"
    echo "  Open Trade + ZeroClaw - macOS Setup"
    echo "═══════════════════════════════════════════════════"
    echo ""

    # Check macOS
    if [[ "$(uname)" != "Darwin" ]]; then
        warn "This script is designed for macOS. Proceeding anyway..."
    fi

    # Check Homebrew
    if ! command -v brew &>/dev/null; then
        info "Installing Homebrew..."
        /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    fi
    log "Homebrew ready"

    # Install Python 3.11+
    if ! command -v python3 &>/dev/null || [[ "$(python3 -c 'import sys; print(sys.version_info >= (3, 11))')" != "True" ]]; then
        info "Installing Python 3.11..."
        brew install python@3.11
    fi
    log "Python $(python3 --version) ready"

    # Install Redis
    if ! command -v redis-server &>/dev/null; then
        info "Installing Redis..."
        brew install redis
    fi
    log "Redis ready"

    # Start Redis
    if ! pgrep -x redis-server &>/dev/null; then
        info "Starting Redis..."
        brew services start redis
    fi
    log "Redis running"

    # Install ZeroClaw
    if ! command -v zeroclaw &>/dev/null; then
        info "Installing ZeroClaw..."
        if command -v cargo &>/dev/null; then
            cargo install zeroclaw 2>/dev/null || {
                warn "Cargo install failed, trying binary download..."
                curl -fsSL https://raw.githubusercontent.com/zeroclaw-labs/zeroclaw/main/install.sh | bash
            }
        else
            curl -fsSL https://raw.githubusercontent.com/zeroclaw-labs/zeroclaw/main/install.sh | bash
        fi
    fi
    log "ZeroClaw ready"

    # Create Python virtualenv
    if [[ ! -d "$VENV_DIR" ]]; then
        info "Creating Python virtualenv..."
        python3 -m venv "$VENV_DIR"
    fi
    log "Virtualenv at $VENV_DIR"

    # Install Python dependencies
    info "Installing Python dependencies..."
    "$VENV_DIR/bin/pip" install --quiet --upgrade pip
    "$VENV_DIR/bin/pip" install --quiet \
        ccxt \
        click \
        pydantic \
        pydantic-settings \
        numpy \
        httpx \
        feedparser \
        redis \
        structlog \
        uvicorn \
        fastapi
    log "Python dependencies installed"

    # Setup OpenSearch (Docker)
    if command -v docker &>/dev/null; then
        if ! docker ps --format '{{.Names}}' | grep -q ot-opensearch; then
            info "Starting OpenSearch in Docker..."
            docker run -d \
                --name ot-opensearch \
                -p 9200:9200 \
                -e "discovery.type=single-node" \
                -e "DISABLE_SECURITY_PLUGIN=true" \
                -e "OPENSEARCH_JAVA_OPTS=-Xms256m -Xmx256m" \
                opensearchproject/opensearch:2.17.0 2>/dev/null || true
        fi
        log "OpenSearch running on port 9200"
    else
        warn "Docker not found. Install Docker Desktop for OpenSearch support."
    fi

    # Copy ZeroClaw skill
    info "Installing Open Trade skill..."
    mkdir -p "$SKILL_DIR"
    cp "$PROJECT_DIR/config/zeroclaw-config.toml" "$ZEROCLAW_CONFIG.template"
    cp -r "$PROJECT_DIR/../.zeroclaw/workspace/skills/open-trade/"* "$SKILL_DIR/" 2>/dev/null || \
        cp -r "$HOME/.zeroclaw/workspace/skills/open-trade/"* "$SKILL_DIR/" 2>/dev/null || true
    log "Skill installed at $SKILL_DIR"

    # Create .env if not exists
    if [[ ! -f "$PROJECT_DIR/.env" ]]; then
        info "Creating .env from template..."
        if [[ -f "$PROJECT_DIR/.env.example" ]]; then
            cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
        else
            cat > "$PROJECT_DIR/.env" << 'EOF'
# Exchange Configuration
EXCHANGE_NAME=binance
EXCHANGE_API_KEY=
EXCHANGE_API_SECRET=
EXCHANGE_TESTNET=true
EXCHANGE_RATE_LIMIT=1200

# Trading (paper trading by default)
TRADING_ENABLE_PAPER_TRADING=true
TRADING_DEFAULT_LEVERAGE=3
TRADING_MARGIN_MODE=isolated

# Social Data API Keys (optional - demo mode without keys)
TWITTER_BEARER_TOKEN=
CRYPTOPANIC_API_KEY=
WHALE_ALERT_API_KEY=
ETHERSCAN_API_KEY=
TELEGRAM_API_ID=
TELEGRAM_API_HASH=

# Infrastructure
REDIS_URL=redis://localhost:6379
OPENSEARCH_HOST=localhost
OPENSEARCH_PORT=9200

# ZeroClaw
ZEROCLAW_API_KEY=
ZEROCLAW_TELEGRAM_BOT_TOKEN=
ZEROCLAW_TELEGRAM_USER_IDS=
EOF
        fi
        log ".env created (fill in your API keys!)"
    fi

    echo ""
    echo "═══════════════════════════════════════════════════"
    echo "  Setup complete!"
    echo "═══════════════════════════════════════════════════"
    echo ""
    info "Next steps:"
    echo "  1. Edit $PROJECT_DIR/.env with your API keys"
    echo "  2. Copy $ZEROCLAW_CONFIG.template to $ZEROCLAW_CONFIG"
    echo "  3. Fill in ZeroClaw config (Telegram bot token, LLM API key)"
    echo "  4. Run: bash scripts/deploy-macos.sh --start"
    echo ""
}

# ============================================================
# Start: Launch all services
# ============================================================
start() {
    echo ""
    info "Starting Open Trade + ZeroClaw..."

    # Ensure Redis is running
    if ! pgrep -x redis-server &>/dev/null; then
        brew services start redis
    fi
    log "Redis running"

    # Ensure OpenSearch is running
    if command -v docker &>/dev/null; then
        docker start ot-opensearch 2>/dev/null || true
    fi

    # Start ZeroClaw daemon
    if ! pgrep -x zeroclaw &>/dev/null; then
        info "Starting ZeroClaw agent..."
        nohup zeroclaw > "$PROJECT_DIR/logs/zeroclaw.log" 2>&1 &
        log "ZeroClaw started (PID: $!)"
    else
        log "ZeroClaw already running"
    fi

    echo ""
    log "All services started!"
    info "ZeroClaw is now listening on Telegram. Send a message to your bot!"
}

# ============================================================
# Stop: Gracefully shutdown
# ============================================================
stop() {
    info "Stopping services..."

    # Stop ZeroClaw
    pkill -f zeroclaw 2>/dev/null && log "ZeroClaw stopped" || warn "ZeroClaw not running"

    echo ""
    log "Services stopped. Redis and OpenSearch left running."
    info "To stop infrastructure: brew services stop redis && docker stop ot-opensearch"
}

# ============================================================
# Status: Check all services
# ============================================================
status() {
    echo ""
    echo "═══════════════════════════════════════════════════"
    echo "  Open Trade + ZeroClaw Status"
    echo "═══════════════════════════════════════════════════"
    echo ""

    # ZeroClaw
    if pgrep -x zeroclaw &>/dev/null; then
        log "ZeroClaw: Running (PID: $(pgrep -x zeroclaw))"
    else
        err "ZeroClaw: Stopped"
    fi

    # Redis
    if pgrep -x redis-server &>/dev/null; then
        log "Redis: Running"
    else
        err "Redis: Stopped"
    fi

    # OpenSearch
    if command -v docker &>/dev/null && docker ps --format '{{.Names}}' | grep -q ot-opensearch; then
        log "OpenSearch: Running"
    else
        warn "OpenSearch: Not running (optional)"
    fi

    # Python env
    if [[ -d "$VENV_DIR" ]]; then
        log "Python venv: $VENV_DIR"
    else
        err "Python venv: Not found"
    fi

    # Skill
    if [[ -f "$SKILL_DIR/SKILL.toml" ]]; then
        log "Skill: Installed at $SKILL_DIR"
    else
        err "Skill: Not installed"
    fi

    # Config
    if [[ -f "$ZEROCLAW_CONFIG" ]]; then
        log "Config: $ZEROCLAW_CONFIG"
    else
        warn "Config: Not found (copy from template)"
    fi

    echo ""
}

# ============================================================
# Main
# ============================================================
case "${1:-}" in
    --setup)  setup ;;
    --start)  start ;;
    --stop)   stop ;;
    --status) status ;;
    *)
        echo "Usage: $0 [--setup|--start|--stop|--status]"
        echo ""
        echo "  --setup   Install all dependencies (Python, Redis, ZeroClaw, etc.)"
        echo "  --start   Start all services"
        echo "  --stop    Stop all services"
        echo "  --status  Check service status"
        ;;
esac
