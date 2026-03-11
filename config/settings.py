"""Application settings loaded from environment variables."""

from pydantic_settings import BaseSettings


class ExchangeConfig(BaseSettings):
    """Exchange API credentials and settings."""

    model_config = {"env_prefix": "EXCHANGE_"}

    name: str = "binance"
    api_key: str = ""
    api_secret: str = ""
    testnet: bool = True
    rate_limit: int = 1200  # requests per minute


class OpenSearchConfig(BaseSettings):
    """OpenSearch connection settings."""

    model_config = {"env_prefix": "OPENSEARCH_"}

    host: str = "localhost"
    port: int = 9200
    username: str = "admin"
    password: str = "admin"
    use_ssl: bool = True
    verify_certs: bool = False
    index_prefix: str = "open-trade"


class TradingConfig(BaseSettings):
    """Trading engine settings."""

    model_config = {"env_prefix": "TRADING_"}

    max_open_orders: int = 10
    default_order_size_pct: float = 1.0  # % of portfolio per trade
    max_slippage_pct: float = 0.5
    risk_per_trade_pct: float = 2.0
    enable_paper_trading: bool = True
    default_leverage: int = 3
    margin_mode: str = "isolated"
    max_position_size_pct: float = 30.0
    atr_high_threshold: float = 5.0
    max_drawdown_pct: float = 10.0
    daily_loss_limit_pct: float = 5.0


class AppSettings(BaseSettings):
    """Root application settings."""

    exchange: ExchangeConfig = ExchangeConfig()
    opensearch: OpenSearchConfig = OpenSearchConfig()
    trading: TradingConfig = TradingConfig()
    log_level: str = "INFO"
    debug: bool = False


def get_settings() -> AppSettings:
    """Return application settings instance."""
    return AppSettings()
