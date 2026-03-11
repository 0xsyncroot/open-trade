# Open Trade - Tài liệu Mô tả Dự án

> Phiên bản: 1.0 | Cập nhật: 2026-03-10

---

## Mục lục

1. [Tổng quan](#1-tổng-quan)
2. [Vấn đề cần giải quyết](#2-vấn-đề-cần-giải-quyết)
3. [Kiến trúc hệ thống](#3-kiến-trúc-hệ-thống)
4. [Các thành phần đã xây dựng](#4-các-thành-phần-đã-xây-dựng)
5. [Security module trong trading_engine](#5-security-module-trong-trading_engine)
6. [Các bài toán đã giải quyết](#6-các-bài-toán-đã-giải-quyết)
7. [Tích hợp với OpenClaw / ZeroClaw](#7-tích-hợp-với-openclaw--zeroclaw)
8. [Công nghệ sử dụng](#8-công-nghệ-sử-dụng)
9. [Hướng dẫn vận hành](#9-hướng-dẫn-vận-hành)

---

## 1. Tổng quan

**Open Trade** là nền tảng giao dịch tiền mã hóa (crypto) tự động, được thiết kế theo kiến trúc microservices, hướng sự kiện (event-driven). Hệ thống hỗ trợ:

- Giao dịch tự động trên **100+ sàn** (Binance, OKX, Bybit...) thông qua thư viện CCXT
- Thu thập dữ liệu thị trường **real-time** qua WebSocket
- Tính toán **15 chỉ báo kỹ thuật** (SMA, EMA, RSI, MACD, Bollinger Bands...)
- Quản lý rủi ro, quản lý vị thế, backtesting chiến lược
- Dashboard web hiện đại với biểu đồ nến, P&L, quản lý danh mục

**Quy mô dự án:**

| Chỉ số | Giá trị |
|--------|---------|
| File mã nguồn | 149+ |
| Hàm test | 171+ |
| API endpoints | 40+ |
| WebSocket channels | 5 |
| Docker services | 10 |
| Sàn giao dịch hỗ trợ | 100+ |

---

## 2. Vấn đề cần giải quyết

### 2.1. Vấn đề chính

Trader thủ công gặp các khó khăn:

1. **Không thể theo dõi 24/7** - Thị trường crypto hoạt động liên tục, con người cần nghỉ ngơi
2. **Cảm xúc chi phối** - FOMO, panic sell dẫn đến quyết định sai lầm
3. **Tốc độ phản ứng chậm** - Cơ hội giao dịch xuất hiện và biến mất trong mili-giây
4. **Khó quản lý nhiều sàn** - Mỗi sàn API khác nhau, khó đồng bộ
5. **Thiếu phân tích dữ liệu** - Không có hệ thống lưu trữ và phân tích lịch sử giao dịch

### 2.2. Giải pháp Open Trade

| Vấn đề | Giải pháp |
|--------|-----------|
| Không thể 24/7 | Trading engine chạy liên tục, tự động thực thi chiến lược |
| Cảm xúc | Chiến lược dựa trên chỉ báo kỹ thuật, loại bỏ yếu tố tâm lý |
| Tốc độ | WebSocket real-time, xử lý async non-blocking |
| Đa sàn | CCXT abstraction layer thống nhất API 100+ sàn |
| Phân tích | OpenSearch lưu trữ time-series, 15 chỉ báo kỹ thuật tự động |

---

## 3. Kiến trúc hệ thống

### 3.1. Sơ đồ tổng quan

```
┌─────────────────────────────────────────────────────────────────┐
│                        Frontend (Next.js 16)                     │
│                    Dashboard / Trading / P&L                     │
│                         Port 3000                                │
└────────────────────┬───────────────────┬────────────────────────┘
                     │ REST API          │ WebSocket
                     ▼                   ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Trading Engine (FastAPI)                       │
│             Order Manager / Strategies / Risk                    │
│                         Port 8080                                │
│                                                                  │
│  ┌──────────┐  ┌──────────┐  ┌───────────┐  ┌──────────────┐   │
│  │ Core     │  │ Exchange │  │ Strategies│  │ Backtesting  │   │
│  │ Engine   │  │ (CCXT)   │  │ Framework │  │ Engine       │   │
│  └──────────┘  └──────────┘  └───────────┘  └──────────────┘   │
└──────────┬──────────────────────────┬───────────────────────────┘
           │                          │
           ▼                          ▼
┌──────────────────┐    ┌──────────────────────────────────────┐
│   Redis 7        │    │      Data Pipeline (Python)          │
│   Cache/PubSub   │◄───│   WebSocket Collector → Processor    │
│   Port 6379      │    │   → Indicators → Indexer             │
└──────────────────┘    │            Port 8081                 │
           │            └──────────────┬───────────────────────┘
           │                           │
           ▼                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                  OpenSearch 2.17 (2-node cluster)                │
│          Time-series: trades, klines, orderbook, tickers         │
│                    Ports 9200, 5601                               │
└─────────────────────────────────────────────────────────────────┘
           │
           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Monitoring Stack                               │
│         Prometheus (9090) + Grafana (3001) + Node Exporter       │
└─────────────────────────────────────────────────────────────────┘
```

### 3.2. Luồng dữ liệu

```
Sàn giao dịch (Binance WS)
    │
    ▼
Data Pipeline (thu thập, chuẩn hóa, tính indicator)
    │
    ├──► OpenSearch (lưu trữ lịch sử)
    │
    └──► Redis PubSub (phát real-time)
              │
              ├──► Trading Engine (nhận tín hiệu → ra lệnh)
              │         │
              │         └──► Sàn giao dịch (đặt lệnh)
              │
              └──► Frontend WebSocket (hiển thị cho user)
```

### 3.3. Giao tiếp giữa các service

| Từ | Đến | Giao thức | Mục đích |
|----|-----|-----------|----------|
| Frontend | Trading Engine | REST + WS | Giao diện người dùng |
| Data Pipeline | OpenSearch | HTTP Bulk | Lưu dữ liệu thị trường |
| Data Pipeline | Redis | PubSub | Phát dữ liệu real-time |
| Trading Engine | Redis | PubSub | Nhận dữ liệu thị trường |
| Trading Engine | Sàn giao dịch | REST (CCXT) | Đặt/hủy lệnh |
| Binance | Data Pipeline | WebSocket | Dữ liệu thị trường |

---

## 4. Các thành phần đã xây dựng

### 4.1. Trading Engine (`trading_engine/`)

**Ngôn ngữ:** Python 3.11 | **Framework:** FastAPI | **Port:** 8080

Đây là **bộ não** của hệ thống, chịu trách nhiệm:

| Module | Chức năng |
|--------|-----------|
| `core/engine.py` | Điều phối chiến lược, quản lý vòng lặp trading |
| `core/order_manager.py` | Quản lý lệnh: validate → submit → track → P&L |
| `core/models.py` | Mô hình dữ liệu: Order, Signal, Position, Trade |
| `exchanges/` | Adapter CCXT cho Binance, OKX, Bybit (100+ sàn) |
| `strategies/` | Framework chiến lược có thể mở rộng (pluggable) |
| `signals/` | Lọc và xác thực tín hiệu trước khi ra lệnh |
| `backtesting/` | Chạy thử chiến lược trên dữ liệu lịch sử |
| `api/` | REST endpoints + WebSocket server |
| `cache/` | Redis cache (giá, PubSub) |

**Quản lý rủi ro tích hợp:**
- Tối đa 10 lệnh mở cùng lúc
- Rủi ro mỗi lệnh ≤ 2% danh mục
- Slippage tối đa 0.5%
- Paper trading mặc định (an toàn khi phát triển)

### 4.2. Data Pipeline (`data-pipeline/`)

**Ngôn ngữ:** Python 3.11 | **Port:** 8081

Pipeline thu thập và xử lý dữ liệu thị trường:

```
Binance WebSocket → Collector → Normalizer → BatchProcessor → OpenSearch
                                                    ↓
                                         KlineAggregator (15 chỉ báo)
                                                    ↓
                                          Redis PubSub (real-time)
```

**15 chỉ báo kỹ thuật được tính tự động:**
- SMA (7, 25, 99), EMA (12, 26)
- RSI (14), MACD (12, 26, 9)
- Bollinger Bands (20, 2σ)
- ATR (14), OBV, VWAP

**10 symbol mặc định:** BTC, ETH, BNB, SOL, XRP, ADA, DOGE, AVAX, DOT, LINK (tất cả cặp /USDT)

**Khoảng thời gian nến:** 1m, 5m, 15m, 1h, 4h, 1d

### 4.3. Frontend (`frontend/`)

**Framework:** Next.js 16 + TypeScript + Tailwind CSS | **Port:** 3000

| Trang | Chức năng |
|-------|-----------|
| `/` (Dashboard) | Tổng quan: ticker bar, danh mục, biểu đồ, vị thế, cảnh báo |
| `/trading` | Giao dịch: form đặt lệnh, sổ lệnh, lịch sử lệnh |
| `/portfolio` | Danh mục: bảng vị thế, phân bổ tài sản, P&L |
| `/pnl` | Lãi/Lỗ: biểu đồ time-series |
| `/strategies` | Chiến lược: CRUD, bật/tắt, backtest |
| `/alerts` | Cảnh báo rủi ro và thông báo |
| `/settings` | Cài đặt: API key, tùy chọn người dùng |

**Thư viện biểu đồ:**
- `lightweight-charts v5` - Biểu đồ nến (candlestick)
- `Recharts` - Biểu đồ P&L, phân tích

**Tính năng kỹ thuật:**
- WebSocket auto-reconnect
- JWT auth với refresh token
- Zustand state management
- Error boundary + loading states

### 4.4. Bảo mật (`security/`)

| Tính năng | Chi tiết |
|-----------|----------|
| Mã hóa API key | AES-256-GCM, PBKDF2 (100K iterations) |
| Xác thực | JWT HS256, access 15 phút, refresh 7 ngày |
| Phân quyền RBAC | admin, trader, viewer, api_service |
| Rate limiting | 100 req/phút (API), 10 req/15 phút (auth), 5 req/giờ (rút tiền) |
| Audit logging | JSON có cấu trúc, lưu 90 ngày |
| Wallet security | Hot wallet max $10K, cold transfer >$5K, multi-sig >$1K |

### 4.5. Monitoring

- **Prometheus** (port 9090) - Thu thập metrics
- **Grafana** (port 3001) - Dashboard giám sát
- **Node Exporter** (port 9100) - Metrics hạ tầng

### 4.6. Testing

| Loại | Số test | Mô tả |
|------|---------|-------|
| Unit | 47+ | Models, order manager, API, WebSocket, risk controls |
| Integration | 60+ | Pipeline → OpenSearch, Pipeline → Redis, Engine signals |
| Stress | 10+ | High-volume throughput, concurrent orders |
| **Tổng** | **171+** | **0 failures** |

---

## 5. Security module trong `trading_engine/`

Lớp bảo mật (security layer) nằm trong `trading_engine/security/`, bao gồm:

| Module | Vai trò |
|--------|---------|
| `trading_engine/security/risk_controls.py` | Pre-trade risk checks, daily loss halt, drawdown halt |
| `trading_engine/security/jwt_verifier.py` | JWT token verification, role-based access control |
| `trading_engine/security/api_key_vault.py` | Encrypted exchange API key management (AES-256-GCM) |

Import: `from trading_engine.security import RiskController, KeyVault, verify_token`

Thư mục `security/` (root level) chứa lớp bảo mật bằng TypeScript (cho frontend/API gateway).

---

## 6. Các bài toán đã giải quyết

### Bài toán 1: Thu thập dữ liệu real-time đa sàn

**Vấn đề:** Cần thu thập tick data, orderbook, klines từ nhiều sàn đồng thời, xử lý hàng nghìn event/giây.

**Giải pháp:**
- WebSocket collector với auto-reconnect (tối đa 10 lần, delay 5s)
- Batch aggregation (100 events hoặc flush mỗi 1 giây)
- Normalizer chuẩn hóa dữ liệu từ các sàn khác nhau về format thống nhất
- OpenSearch bulk indexing với time-based indices

### Bài toán 2: Tính toán chỉ báo kỹ thuật tự động

**Vấn đề:** Trader cần 15+ chỉ báo kỹ thuật được tính trên nhiều timeframe cho nhiều symbol.

**Giải pháp:**
- `KlineAggregator` tự động tính 15 chỉ báo mỗi khi có kline mới
- Hỗ trợ 6 timeframe (1m → 1d) × 10 symbol = 60 stream song song
- Kết quả được index riêng vào `open-trade-indicators-{interval}`

### Bài toán 3: Quản lý lệnh an toàn

**Vấn đề:** Giao dịch tự động cần kiểm soát rủi ro chặt chẽ, tránh lỗi gây mất tiền.

**Giải pháp:**
- Pre-trade validation: kiểm tra max orders, slippage, balance
- Position sizing tự động dựa trên % rủi ro danh mục
- Paper trading mặc định - không giao dịch thật khi phát triển
- Audit trail cho mọi hành động giao dịch

### Bài toán 4: Backtesting chiến lược

**Vấn đề:** Cần kiểm tra chiến lược trên dữ liệu lịch sử trước khi chạy thật.

**Giải pháp:**
- Backtesting engine sử dụng dữ liệu lịch sử từ OpenSearch
- API endpoint `POST /v1/strategies/:id/backtest`
- Báo cáo P&L, win rate, drawdown

### Bài toán 5: Giao diện real-time

**Vấn đề:** Trader cần dashboard cập nhật giá, P&L, vị thế theo thời gian thực.

**Giải pháp:**
- WebSocket từ Trading Engine → Frontend
- Channel-based subscription (chỉ nhận data cần thiết)
- Biểu đồ nến real-time (lightweight-charts v5)
- Auto-reconnect khi mất kết nối

### Bài toán 6: Bảo mật exchange API keys

**Vấn đề:** API key sàn giao dịch cực kỳ nhạy cảm, nếu lộ sẽ mất toàn bộ tài sản.

**Giải pháp:**
- Mã hóa AES-256-GCM tại rest
- Key derivation PBKDF2 (100K iterations, SHA-512)
- Key rotation không downtime
- Phân quyền: read / trade / withdraw
- Rate limiting nghiêm ngặt cho mọi endpoint

### Bài toán 7: Monitoring và alerting

**Vấn đề:** Hệ thống chạy 24/7 cần giám sát liên tục, phát hiện sự cố sớm.

**Giải pháp:**
- Prometheus thu thập metrics từ tất cả services
- Grafana dashboard trực quan
- Health check endpoint cho mỗi service
- `make health` kiểm tra nhanh trạng thái hệ thống

### Bài toán 8: Triển khai và vận hành

**Vấn đề:** 10 services cần được quản lý, triển khai, cập nhật dễ dàng.

**Giải pháp:**
- Docker Compose với 2 profile: production và development
- Makefile với 40+ targets (setup, dev, test, deploy, logs, clean...)
- Dev mode có hot reload cho tất cả services
- Backup/restore cho OpenSearch data

---

## 7. Tích hợp với OpenClaw / ZeroClaw

### 7.1. OpenClaw và ZeroClaw là gì?

> **Quan trọng:** OpenClaw/ZeroClaw **KHÔNG phải** fork của OpenSearch. Đây là các **AI agent runtime** - nền tảng chạy tác tử AI tự chủ.

| | OpenClaw | ZeroClaw |
|---|---------|----------|
| **Loại** | AI agent runtime (mã nguồn mở) | AI agent runtime (Rust) |
| **Ngôn ngữ** | Đa ngôn ngữ | Rust |
| **Kích thước** | Lớn | 3.4MB binary, <5MB RAM |
| **Triển khai** | Server/Cloud | Edge/IoT |
| **Cộng đồng** | 186K+ GitHub stars | Mới nổi |
| **Bảo mật** | Có CVE nghiêm trọng (RCE, auth bypass) | Thiết kế bảo mật từ đầu |

### 7.2. Open Trade có tích hợp được không?

**CÓ.** Open Trade được thiết kế microservices nên rất dễ tích hợp thêm AI agent. Dưới đây là các kịch bản tích hợp:

#### Kịch bản 1: AI Trading Assistant

```
                    ┌─────────────────────┐
                    │  OpenClaw/ZeroClaw   │
                    │   AI Agent Runtime   │
                    │                      │
                    │  ┌────────────────┐  │
                    │  │ Trading Agent  │  │
                    │  │ - Phân tích    │  │
                    │  │ - Ra tín hiệu  │  │
                    │  │ - Điều chỉnh   │  │
                    │  └───────┬────────┘  │
                    └──────────┼───────────┘
                               │
                    ┌──────────▼───────────┐
                    │   Redis PubSub       │
                    │   ot:trade_signals   │
                    └──────────┬───────────┘
                               │
                    ┌──────────▼───────────┐
                    │   Trading Engine     │
                    │   (thực thi lệnh)    │
                    └──────────────────────┘
```

**Cách hoạt động:**
- AI agent chạy trên OpenClaw/ZeroClaw, đọc dữ liệu thị trường từ Redis/OpenSearch
- Agent phân tích dữ liệu, tạo trading signal
- Signal được publish lên Redis channel `ot:trade_signals`
- Trading Engine nhận signal và thực thi (sau khi qua risk checks)

#### Kịch bản 2: Market Analysis Agent

```
OpenClaw Agent ──► Đọc OpenSearch (dữ liệu lịch sử)
                   ──► Phân tích sentiment, pattern recognition
                   ──► Gửi cảnh báo qua Redis channel ot:alerts
                   ──► Frontend hiển thị alerts
```

#### Kịch bản 3: Portfolio Management Agent

```
ZeroClaw Agent ──► Theo dõi portfolio real-time qua Redis
                   ──► Tự động rebalance khi lệch allocation
                   ──► Cảnh báo drawdown vượt ngưỡng
                   ──► Đề xuất hedge positions
```

#### Kịch bản 4: DevOps Agent

```
ZeroClaw Agent ──► Giám sát Prometheus metrics
                   ──► Tự động scale services
                   ──► Phát hiện anomaly, restart service lỗi
                   ──► Báo cáo incident
```

### 7.3. Điểm tích hợp cụ thể

Open Trade cung cấp sẵn các điểm tích hợp:

| Điểm tích hợp | Giao thức | Mục đích |
|----------------|-----------|----------|
| `ot:market_data` | Redis PubSub | Agent nhận dữ liệu thị trường real-time |
| `ot:trade_signals` | Redis PubSub | Agent gửi tín hiệu giao dịch |
| `ot:order_updates` | Redis PubSub | Agent theo dõi trạng thái lệnh |
| `ot:alerts` | Redis PubSub | Agent gửi cảnh báo |
| REST API `/v1/*` | HTTP | Agent gọi API đặt lệnh, query data |
| WebSocket `/ws` | WS | Agent nhận data streaming |
| OpenSearch | HTTP | Agent query dữ liệu lịch sử |

### 7.4. Khuyến nghị

| Tiêu chí | OpenClaw | ZeroClaw |
|-----------|----------|----------|
| Prototype nhanh | ✅ Phù hợp | |
| Production trading | | ✅ Phù hợp (nhẹ, bảo mật) |
| Edge deployment | | ✅ 3.4MB, chạy trên Raspberry Pi |
| Cộng đồng/plugin | ✅ Hệ sinh thái lớn | Đang phát triển |
| Bảo mật | ⚠️ Có CVE, cần cập nhật | ✅ Thiết kế an toàn |

**Khuyến nghị:** Sử dụng **ZeroClaw** cho trading agent trong production (nhẹ, bảo mật, phù hợp chạy liên tục). Dùng **OpenClaw** cho prototype và phát triển nhanh nhờ hệ sinh thái plugin phong phú.

---

## 8. Công nghệ sử dụng

### Backend

| Công nghệ | Phiên bản | Vai trò |
|-----------|-----------|---------|
| Python | 3.11 | Ngôn ngữ chính cho backend |
| FastAPI | Latest | REST API + WebSocket server |
| CCXT | Latest | Kết nối 100+ sàn giao dịch |
| Pydantic | v2 | Data validation & settings |
| OpenSearch | 2.17 | Lưu trữ time-series & analytics |
| Redis | 7 | Cache & PubSub messaging |

### Frontend

| Công nghệ | Phiên bản | Vai trò |
|-----------|-----------|---------|
| Next.js | 16 | React framework |
| TypeScript | Latest | Type-safe JavaScript |
| Tailwind CSS | Latest | Styling |
| lightweight-charts | v5 | Biểu đồ nến |
| Recharts | Latest | Biểu đồ P&L |
| Zustand | Latest | State management |

### Infrastructure

| Công nghệ | Vai trò |
|-----------|---------|
| Docker & Docker Compose | Container orchestration |
| Prometheus | Metrics collection |
| Grafana | Monitoring dashboard |
| GitHub Actions | CI/CD pipeline |

---

## 9. Hướng dẫn vận hành

### Khởi chạy lần đầu

```bash
make setup          # Tạo .env, khởi động hạ tầng
make dev            # Chạy tất cả services (dev mode, hot reload)
```

### Các lệnh thường dùng

```bash
# Phát triển
make dev            # Chạy dev mode
make dev-detach     # Chạy nền
make dev-infra      # Chỉ chạy hạ tầng (OpenSearch, Redis)

# Testing
make test           # Chạy tất cả tests
make test-engine    # Test trading engine
make test-pipeline  # Test data pipeline

# Giám sát
make logs           # Xem log tất cả services
make status         # Trạng thái services
make health         # Kiểm tra sức khỏe hệ thống

# Triển khai
make build          # Build Docker images
make deploy         # Build + chạy production

# Dọn dẹp
make clean          # Dừng containers
make clean-all      # Xóa toàn bộ (containers, volumes, images)
```

### Truy cập services

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| Trading Engine API | http://localhost:8080/v1 |
| OpenSearch | http://localhost:9200 |
| OpenSearch Dashboards | http://localhost:5601 |
| Grafana | http://localhost:3001 |
| Prometheus | http://localhost:9090 |

---

---

## 10. ZeroClaw Integration (MỚI)

### 10.1. Open Trade là Skill của ZeroClaw

Open Trade đã được tích hợp làm **skill** cho ZeroClaw AI agent runtime. Agent tự động giao dịch Binance Futures (long/short) thông qua Telegram.

### 10.2. Kiến trúc tích hợp

```
User (Telegram) ──► ZeroClaw Agent (Rust daemon)
                         │
                         ├─► ot_signal   ──► CLI ──► TA + Sentiment
                         ├─► ot_order    ──► CLI ──► Binance Futures
                         ├─► ot_positions──► CLI ──► Position tracking
                         ├─► ot_risk_check─► CLI ──► Risk manager
                         │
                    Cron (*/15 min) ──► Autonomous trading loop
```

### 10.3. Các module mới đã xây dựng

| Module | File | Mô tả |
|--------|------|-------|
| **Binance Futures** | `trading_engine/exchanges/binance_futures.py` | CCXT binanceusdm: long/short, leverage, funding rate, liquidation |
| **Risk Manager** | `trading_engine/core/risk_manager.py` | Leverage adaptive, circuit breaker, position sizing, correlation guard |
| **Trading Presets** | `trading_engine/core/presets.py` | 4 presets: Scalp, Swing, Trend, Sniper + user customization |
| **CLI Bridge** | `trading_engine/cli.py` | 12 commands JSON output cho ZeroClaw shell tools |
| **Twitter Crawler** | `trading_engine/social/twitter_crawler.py` | X API v2, cashtag search, KOL tracking |
| **Telegram Crawler** | `trading_engine/social/telegram_crawler.py` | Whale alerts, alpha groups monitoring |
| **Reddit Crawler** | `trading_engine/social/reddit_crawler.py` | r/cryptocurrency, r/bitcoin sentiment |
| **News Crawler** | `trading_engine/social/news_crawler.py` | CryptoPanic + RSS feeds |
| **On-chain Tracker** | `trading_engine/social/onchain_tracker.py` | Whale movements, exchange inflow/outflow |
| **Sentiment Analyzer** | `trading_engine/social/sentiment_analyzer.py` | Keyword lexicon + LLM classification |
| **Aggregator** | `trading_engine/social/aggregator.py` | Weighted composite: X 30%, TG 25%, Reddit 15%, News 15%, On-chain 15% |
| **SKILL.toml** | `~/.zeroclaw/workspace/skills/open-trade/SKILL.toml` | 13 tools registered cho ZeroClaw |
| **SKILL.md** | `~/.zeroclaw/workspace/skills/open-trade/SKILL.md` | Trading persona, decision framework, risk rules |

### 10.4. Leverage Risk-Adaptive

Agent tự tính leverage dựa trên 4 yếu tố (KHÔNG hardcap cứng):

```
leverage = signal_strength × 15 × vol_modifier × (1 + sentiment_boost) × (1 - drawdown_penalty)
```

| Tình huống | Leverage |
|---|---|
| BTC breakout, vol thấp, bullish sentiment | 15x |
| ETH sideway, vol trung bình, neutral | 5x |
| SOL dump risk, vol cao, bearish | 1x |

### 10.5. Trading Presets

| Preset | Timeframe | Leverage | Hold |
|---|---|---|---|
| **Scalp** | 1m-5m | 5x-20x | Giây-phút |
| **Swing** | 1h-4h | 3x-10x | Giờ-ngày |
| **Trend** | 4h-1d | 2x-7x | Ngày-tuần |
| **Sniper** | Event-driven | 10x-25x | Phút |

User customize qua Telegram: "aggressive mode", "chỉ long", "max 10x", "chỉ trade BTC ETH"

### 10.6. Triển khai trên macOS

```bash
bash scripts/deploy-macos.sh --setup   # Cài đặt tất cả
bash scripts/deploy-macos.sh --start   # Khởi chạy
bash scripts/deploy-macos.sh --status  # Kiểm tra trạng thái
```

### 10.7. Thống kê cập nhật

| Chỉ số | Trước | Sau |
|--------|-------|-----|
| File mã nguồn | 149+ | 169+ |
| Tests | 171 | 232 |
| Sàn hỗ trợ | Spot only | Spot + Futures |
| Social sources | 0 | 5 (X, TG, Reddit, News, On-chain) |
| CLI commands | 0 | 12 |
| ZeroClaw tools | 0 | 13 |
| Trading presets | 0 | 4 |

---

> **Ghi chú:** Tài liệu này mô tả trạng thái dự án tại thời điểm 2026-03-10. Paper trading được bật mặc định - hệ thống KHÔNG giao dịch tiền thật trừ khi được cấu hình rõ ràng.
