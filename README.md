# Open Trade

Nền tảng giao dịch crypto futures tự động, tích hợp ZeroClaw AI Agent — trợ lý AI đa năng điều khiển qua Telegram.

## Tổng quan

| Service | Stack | Port |
|---------|-------|------|
| Trading Engine | Python 3.11, FastAPI, CCXT | 8080 |
| Data Pipeline | Python 3.11, WebSocket, TA-Lib | 8081 |
| Frontend Dashboard | Next.js 16, TypeScript, Tailwind | 3000 |
| ZeroClaw AI Agent | Rust, 58+ tools, Telegram | 42617 |
| OpenSearch | 2.17 (data store) | 9200 |
| Redis | 7 (cache + pubsub) | 6379 |
| Grafana | 11.1 (monitoring) | 3001 |

## Yêu cầu

- **Docker Desktop** (Mac/Windows) hoặc Docker Engine (Linux)
- **Git**
- **8GB RAM** trở lên (recommend 16GB)

## Cài đặt nhanh

### 1. Clone repo

```bash
git clone https://github.com/0xsyncroot/open-trade.git
cd open-trade
```

### 2. Chạy script setup (Mac/Linux)

```bash
chmod +x scripts/setup-mac.sh
./scripts/setup-mac.sh
```

Script sẽ tự động:
- Clone & build ZeroClaw từ source
- Tạo file `.env` và hướng dẫn cấu hình
- Build tất cả Docker images
- Start full stack

### 3. Hoặc cài thủ công

```bash
# Tạo .env từ template
cp .env.example .env

# Sửa .env (xem hướng dẫn bên dưới)
nano .env

# Build ZeroClaw base image (cần clone zeroclaw repo trước)
cd ../
git clone https://github.com/0xsyncroot/zeroclaw.git
cd zeroclaw
git checkout theonlyhennygod/pr-1903-skills-tool-handler-mainfix
docker build --target dev -t zeroclaw:dev .

# Quay lại open-trade, build & start
cd ../open-trade
docker compose up --build -d
```

## Cấu hình .env

Copy `.env.example` thành `.env` rồi sửa các giá trị:

### Bắt buộc

| Key | Mô tả | Ví dụ |
|-----|--------|-------|
| `LLM_API_KEY` | API key cho AI model | `sk-or-v1-xxx` (OpenRouter) hoặc `xai-xxx` (xAI/Grok) |
| `LLM_PROVIDER` | Provider AI | `openrouter`, `anthropic`, `grok` |
| `ZEROCLAW_MODEL` | Model AI sử dụng | `anthropic/claude-sonnet-4-20250514` (OpenRouter) hoặc `grok-4-1-fast-non-reasoning` (xAI) |

### Telegram (để điều khiển bot qua chat)

| Key | Mô tả | Cách lấy |
|-----|--------|----------|
| `TELEGRAM_BOT_TOKEN` | Token bot Telegram | Message [@BotFather](https://t.me/BotFather) → `/newbot` |
| `TELEGRAM_CHAT_ID` | Chat ID của bạn | Message [@userinfobot](https://t.me/userinfobot) |
| `TELEGRAM_ALLOWED_USERS` | Username được phép dùng bot | `your_username` (không có @, phân cách bằng dấu phẩy) |

### Trading (tùy chọn — không có vẫn chạy được)

| Key | Mô tả | Ghi chú |
|-----|--------|---------|
| `BINANCE_API_KEY` | Binance Futures API key | Lấy từ [Binance API Management](https://www.binance.com/en/my/settings/api-management) |
| `BINANCE_API_SECRET` | Binance Futures API secret | Cùng trang trên |
| `EXCHANGE_TESTNET` | Dùng testnet | `true` (demo) hoặc `false` (thật) |

> **Lưu ý:** Không có API key Binance thì bot vẫn hoạt động bình thường — chỉ tính năng trading bị disable. Tất cả tool khác (web search, memory, cron, browser...) đều dùng được.

### Bảo mật (tự động generate nếu dùng setup script)

| Key | Mô tả |
|-----|--------|
| `JWT_SECRET` | Chuỗi random cho JWT auth |
| `AGENT_SERVICE_TOKEN` | Token xác thực giữa services |
| `WEBHOOK_SECRET` | Secret cho webhook |

Tự generate: `openssl rand -hex 32`

### Cấu hình khác (giữ mặc định)

| Key | Mặc định | Mô tả |
|-----|----------|--------|
| `TRADING_RISK_PER_TRADE_PCT` | `2.0` | % rủi ro mỗi lệnh |
| `TRADING_MAX_POSITION_SIZE_PCT` | `10.0` | % tối đa 1 vị thế |
| `TRADING_MAX_DRAWDOWN_PCT` | `15.0` | % drawdown tối đa → circuit breaker |
| `OPENSEARCH_PASSWORD` | `OpenTrade2025Secure` | Mật khẩu OpenSearch |
| `LOG_LEVEL` | `INFO` | Mức log |

## Sử dụng

### Khởi động

```bash
# Start toàn bộ
docker compose up -d

# Hoặc chỉ infra (OpenSearch + Redis)
docker compose up -d opensearch-node1 redis

# Xem logs
docker compose logs -f

# Xem logs 1 service
docker compose logs -f zeroclaw
```

### Truy cập

| Service | URL |
|---------|-----|
| Frontend Dashboard | http://localhost:3000 |
| Trading API | http://localhost:8080 |
| ZeroClaw Gateway | http://localhost:42617 |
| OpenSearch | https://localhost:9200 |
| Grafana | http://localhost:3001 (admin/admin) |

### Telegram

Sau khi start, message bot Telegram của bạn. San San (AI assistant) sẽ trả lời. Ví dụ:

- `giá BTC` → lấy giá real-time
- `phân tích ETH` → phân tích kỹ thuật 20+ indicators
- `mở long BTC 5x` → đặt lệnh (cần Binance API key)
- `tìm kiếm tin tức crypto hôm nay` → web search
- `nhớ rằng tôi thích trade SOL` → lưu vào memory
- `mỗi 30 phút check giá BTC` → tạo cron job
- `xem portfolio` → xem vị thế + số dư

### Makefile

```bash
make dev          # Start với hot reload
make test         # Chạy tests (232+ tests)
make lint         # Lint code
make health       # Health check tất cả services
make logs         # Xem logs
make stop         # Dừng tất cả
make deploy-skill # Deploy ZeroClaw skill (dev mode)
```

## Kiến trúc

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Telegram    │────▶│  ZeroClaw    │────▶│  Trading    │
│  (User)      │◀────│  AI Agent    │◀────│  Engine     │
└─────────────┘     └──────┬───────┘     └──────┬──────┘
                           │                     │
                    ┌──────┴───────┐     ┌──────┴──────┐
                    │  58+ Tools   │     │  Binance    │
                    │  web, memory │     │  Futures    │
                    │  cron, shell │     │  (CCXT)     │
                    └──────────────┘     └─────────────┘
                                               │
┌─────────────┐     ┌──────────────┐     ┌─────┴───────┐
│  Frontend   │────▶│  OpenSearch  │◀────│  Data       │
│  Dashboard  │     │  (Storage)   │     │  Pipeline   │
└─────────────┘     └──────────────┘     └─────────────┘
                           │
                    ┌──────┴───────┐
                    │  Redis       │
                    │  (Pub/Sub)   │
                    └──────────────┘
```

### ZeroClaw AI Agent

ZeroClaw là AI runtime viết bằng Rust, có 58+ tool tích hợp sẵn:

- **Web**: `web_search`, `web_fetch`, `http_request`, `browser`
- **Memory**: `memory_store`, `memory_recall`, `memory_observe`, `memory_forget`
- **Cron**: `cron_add`, `cron_list`, `cron_remove`, `cron_update`
- **System**: `shell`, `file_read`
- **Trading** (Open Trade skill): 14 tool giao dịch qua CLI

Trading chỉ là 1 trong nhiều skill. Bot hoạt động đầy đủ ngay cả khi không có Binance API key.

## Cấu trúc thư mục

```
open-trade/
├── trading_engine/     # Trading engine (Python/FastAPI)
│   ├── api/            # REST API + WebSocket
│   ├── core/           # Engine, risk manager, presets
│   ├── exchanges/      # Binance Futures (CCXT)
│   ├── social/         # Sentiment analyzer
│   ├── cli.py          # CLI cho ZeroClaw (13 commands)
│   └── ...
├── data-pipeline/      # Real-time market data pipeline
├── frontend/           # Next.js dashboard (8 routes)
├── zeroclaw/           # ZeroClaw skill config
│   ├── SKILL.toml      # 14 tool definitions
│   ├── SKILL.md        # Skill documentation
│   ├── IDENTITY.md     # Bot personality (San San)
│   └── BOOTSTRAP.md    # Startup instructions
├── docker/             # Dockerfiles + entrypoint
├── monitoring/         # Prometheus + Grafana configs
├── scripts/            # Setup & deploy scripts
├── config/             # App config + OpenSearch templates
├── docs/               # Documentation
├── tests/              # Unit + integration + stress tests
├── docker-compose.yml  # Production compose
├── .env.example        # Template cấu hình
└── Makefile            # Dev commands
```

## Troubleshooting

### OpenSearch không start
```bash
# Mac cần tăng vm.max_map_count
sudo sysctl -w vm.max_map_count=262144
# Hoặc thêm vào Docker Desktop Settings → Resources → Advanced
```

### ZeroClaw không connect trading engine
```bash
# Check trading engine đang chạy
docker compose ps
docker compose logs trading-engine
```

### Bot không trả lời trên Telegram
1. Check `TELEGRAM_BOT_TOKEN` trong `.env`
2. Check `TELEGRAM_ALLOWED_USERS` có đúng username không
3. `docker compose logs zeroclaw` xem error

### Muốn đổi AI model
Sửa trong `.env`:
```bash
# Dùng Grok (xAI)
LLM_PROVIDER=grok
LLM_API_KEY=xai-xxxx
ZEROCLAW_MODEL=grok-4-1-fast-non-reasoning

# Dùng OpenRouter
LLM_PROVIDER=openrouter
LLM_API_KEY=sk-or-v1-xxxx
ZEROCLAW_MODEL=anthropic/claude-sonnet-4-20250514

# Dùng Anthropic trực tiếp
LLM_PROVIDER=anthropic
LLM_API_KEY=sk-ant-xxxx
ZEROCLAW_MODEL=claude-sonnet-4-20250514
```

## License

Private repository.
