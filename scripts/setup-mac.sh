#!/bin/bash
# =============================================================================
# Open Trade — Full Stack Setup for macOS
# =============================================================================
# This script sets up the entire Open Trade stack on macOS:
#   - ZeroClaw AI Agent (Rust binary, built via Docker)
#   - Trading Engine (Python/FastAPI)
#   - Data Pipeline (Python/WebSocket)
#   - Frontend Dashboard (Next.js)
#   - OpenSearch, Redis, Prometheus, Grafana
#
# Prerequisites: Docker Desktop for Mac, Git
# Usage: ./scripts/setup-mac.sh
# =============================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

info()  { echo -e "${CYAN}[INFO]${NC} $1"; }
ok()    { echo -e "${GREEN}[OK]${NC} $1"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ZEROCLAW_DIR="${ZEROCLAW_DIR:-$PROJECT_DIR/../zeroclaw}"
ZEROCLAW_REPO="https://github.com/zeroclaw-labs/zeroclaw.git"
ZEROCLAW_BRANCH="theonlyhennygod/pr-1903-skills-tool-handler-mainfix"

# =============================================================================
# Step 0: Check prerequisites
# =============================================================================
echo ""
echo "============================================"
echo "  Open Trade — Full Stack Setup (macOS)"
echo "============================================"
echo ""

# Check Docker
if ! command -v docker &>/dev/null; then
    error "Docker not found. Install Docker Desktop for Mac: https://docs.docker.com/desktop/install/mac-install/"
fi

if ! docker info &>/dev/null; then
    error "Docker daemon not running. Start Docker Desktop first."
fi

ok "Docker is running"

# Check Docker Compose
if docker compose version &>/dev/null; then
    COMPOSE="docker compose"
elif command -v docker-compose &>/dev/null; then
    COMPOSE="docker-compose"
else
    error "Docker Compose not found. It should come with Docker Desktop."
fi

ok "Docker Compose available ($COMPOSE)"

# Check Git
if ! command -v git &>/dev/null; then
    error "Git not found. Install: brew install git"
fi

ok "Git available"

# Check available memory
echo ""
info "Recommended: Docker Desktop → Settings → Resources → Memory ≥ 8GB"
info "Current Docker resources:"
docker system info 2>/dev/null | grep -E "Total Memory|CPUs" || true

# =============================================================================
# Step 1: Clone/update ZeroClaw
# =============================================================================
echo ""
echo "--------------------------------------------"
echo "  Step 1: ZeroClaw AI Agent"
echo "--------------------------------------------"

if [ -d "$ZEROCLAW_DIR" ] && [ -f "$ZEROCLAW_DIR/Cargo.toml" ]; then
    ok "ZeroClaw found at $ZEROCLAW_DIR"
    cd "$ZEROCLAW_DIR"
    CURRENT_BRANCH=$(git branch --show-current 2>/dev/null || echo "unknown")
    if [ "$CURRENT_BRANCH" != "$ZEROCLAW_BRANCH" ]; then
        warn "Current branch: $CURRENT_BRANCH (expected: $ZEROCLAW_BRANCH)"
        read -p "Switch to $ZEROCLAW_BRANCH? [Y/n] " -r
        if [[ ! $REPLY =~ ^[Nn]$ ]]; then
            git fetch origin
            git checkout "$ZEROCLAW_BRANCH" 2>/dev/null || git checkout -b "$ZEROCLAW_BRANCH" "origin/$ZEROCLAW_BRANCH"
            ok "Switched to $ZEROCLAW_BRANCH"
        fi
    else
        ok "Already on branch $ZEROCLAW_BRANCH"
    fi
else
    info "Cloning ZeroClaw..."
    git clone "$ZEROCLAW_REPO" "$ZEROCLAW_DIR"
    cd "$ZEROCLAW_DIR"
    git checkout "$ZEROCLAW_BRANCH" 2>/dev/null || git checkout -b "$ZEROCLAW_BRANCH" "origin/$ZEROCLAW_BRANCH"
    ok "ZeroClaw cloned to $ZEROCLAW_DIR"
fi

# Build zeroclaw:dev Docker image
info "Building zeroclaw:dev Docker image (this may take 5-10 minutes on first run)..."
cd "$ZEROCLAW_DIR"
docker build --target dev -t zeroclaw:dev . 2>&1 | tail -5
ok "zeroclaw:dev image built"

# =============================================================================
# Step 2: Setup .env
# =============================================================================
echo ""
echo "--------------------------------------------"
echo "  Step 2: Environment Configuration"
echo "--------------------------------------------"

cd "$PROJECT_DIR"

if [ ! -f ".env" ]; then
    cp .env.example .env
    ok "Created .env from .env.example"
    echo ""
    warn "You MUST edit .env before starting. Required keys:"
    echo "  - LLM_API_KEY        (OpenRouter/Anthropic/xAI API key)"
    echo "  - TELEGRAM_BOT_TOKEN (from @BotFather on Telegram)"
    echo "  - TELEGRAM_ALLOWED_USERS (your Telegram username)"
    echo ""
    echo "  Optional (for live/testnet trading):"
    echo "  - BINANCE_API_KEY"
    echo "  - BINANCE_API_SECRET"
    echo ""

    # Interactive setup
    read -p "Configure .env now? [Y/n] " -r
    if [[ ! $REPLY =~ ^[Nn]$ ]]; then
        echo ""
        read -p "LLM Provider (openrouter/anthropic/grok) [openrouter]: " LLM_PROV
        LLM_PROV=${LLM_PROV:-openrouter}
        sed -i.bak "s|^LLM_PROVIDER=.*|LLM_PROVIDER=$LLM_PROV|" .env

        read -p "LLM API Key: " LLM_KEY
        if [ -n "$LLM_KEY" ]; then
            sed -i.bak "s|^LLM_API_KEY=.*|LLM_API_KEY=$LLM_KEY|" .env
        fi

        if [ "$LLM_PROV" = "grok" ]; then
            read -p "Model [grok-4-1-fast-non-reasoning]: " MODEL
            MODEL=${MODEL:-grok-4-1-fast-non-reasoning}
        else
            read -p "Model [anthropic/claude-sonnet-4-20250514]: " MODEL
            MODEL=${MODEL:-anthropic/claude-sonnet-4-20250514}
        fi
        sed -i.bak "s|^ZEROCLAW_MODEL=.*|ZEROCLAW_MODEL=$MODEL|" .env

        read -p "Telegram Bot Token (optional): " TG_TOKEN
        if [ -n "$TG_TOKEN" ]; then
            sed -i.bak "s|^TELEGRAM_BOT_TOKEN=.*|TELEGRAM_BOT_TOKEN=$TG_TOKEN|" .env
        fi

        read -p "Telegram Allowed Users (comma-separated, optional): " TG_USERS
        if [ -n "$TG_USERS" ]; then
            sed -i.bak "s|^TELEGRAM_ALLOWED_USERS=.*|TELEGRAM_ALLOWED_USERS=$TG_USERS|" .env
        fi

        # Generate random secrets
        JWT_SEC=$(openssl rand -hex 32 2>/dev/null || head -c 64 /dev/urandom | base64 | tr -d '=+/' | head -c 64)
        AGENT_SEC=$(openssl rand -hex 32 2>/dev/null || head -c 64 /dev/urandom | base64 | tr -d '=+/' | head -c 64)
        sed -i.bak "s|^JWT_SECRET=.*|JWT_SECRET=$JWT_SEC|" .env
        sed -i.bak "s|^AGENT_SERVICE_TOKEN=.*|AGENT_SERVICE_TOKEN=$AGENT_SEC|" .env

        rm -f .env.bak
        ok ".env configured"
    fi
else
    ok ".env already exists"
fi

# =============================================================================
# Step 3: Build full stack
# =============================================================================
echo ""
echo "--------------------------------------------"
echo "  Step 3: Build Docker Images"
echo "--------------------------------------------"

cd "$PROJECT_DIR"
info "Building all services (first build may take 10-15 minutes)..."
$COMPOSE build 2>&1 | tail -20
ok "All images built"

# =============================================================================
# Step 4: Start services
# =============================================================================
echo ""
echo "--------------------------------------------"
echo "  Step 4: Start Services"
echo "--------------------------------------------"

read -p "Start all services now? [Y/n] " -r
if [[ ! $REPLY =~ ^[Nn]$ ]]; then
    info "Starting infrastructure (OpenSearch, Redis)..."
    $COMPOSE up -d opensearch-node1 redis

    info "Waiting for OpenSearch to be healthy..."
    for i in $(seq 1 30); do
        if docker exec ot-opensearch-node1 curl -sk https://localhost:9200 -u admin:OpenTrade2025Secure 2>/dev/null | grep -q opensearch; then
            break
        fi
        sleep 5
        echo -n "."
    done
    echo ""
    ok "OpenSearch ready"

    info "Starting application services..."
    $COMPOSE up -d
    ok "All services started"

    echo ""
    echo "============================================"
    echo "  Setup Complete!"
    echo "============================================"
    echo ""
    echo "  Services:"
    echo "    Frontend Dashboard:  http://localhost:3000"
    echo "    Trading Engine API:  http://localhost:8080"
    echo "    Data Pipeline:       http://localhost:8081"
    echo "    ZeroClaw Agent:      http://localhost:42617"
    echo "    OpenSearch:          https://localhost:9200"
    echo "    Grafana:             http://localhost:3001"
    echo ""
    echo "  Commands:"
    echo "    View logs:     docker compose logs -f"
    echo "    Stop:          docker compose down"
    echo "    Restart:       docker compose restart"
    echo "    Status:        docker compose ps"
    echo ""
    if [ -n "$TG_TOKEN" ]; then
        echo "  Telegram: Message your bot to start chatting with San San!"
    else
        echo "  Tip: Set TELEGRAM_BOT_TOKEN in .env to enable Telegram"
    fi
    echo ""
else
    echo ""
    ok "Setup complete! Run 'docker compose up -d' when ready."
fi
