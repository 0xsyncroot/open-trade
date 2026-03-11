"""Application settings loaded from environment variables."""

from pydantic_settings import BaseSettings


class OpenSearchSettings(BaseSettings):
    host: str = "localhost"
    port: int = 9200
    scheme: str = "https"
    username: str = "admin"
    password: str = "admin"
    verify_certs: bool = False
    ssl_show_warn: bool = False

    model_config = {"env_prefix": "OPENSEARCH_"}

    @property
    def url(self) -> str:
        return f"{self.scheme}://{self.host}:{self.port}"


class ExchangeSettings(BaseSettings):
    """Settings for exchange connections."""

    binance_ws_url: str = "wss://stream.binance.com:9443/ws"
    binance_rest_url: str = "https://api.binance.com"
    symbols: list[str] = [
        "btcusdt", "ethusdt", "bnbusdt", "solusdt", "xrpusdt",
        "adausdt", "dogeusdt", "avaxusdt", "dotusdt", "linkusdt",
    ]
    reconnect_delay: float = 5.0
    max_reconnect_attempts: int = 10
    ping_interval: float = 20.0

    model_config = {"env_prefix": "EXCHANGE_"}


class PipelineSettings(BaseSettings):
    """Settings for data processing pipeline."""

    batch_size: int = 100
    flush_interval: float = 1.0
    indicator_window: int = 200
    aggregation_intervals: list[str] = ["1m", "5m", "15m", "1h", "4h", "1d"]

    model_config = {"env_prefix": "PIPELINE_"}


class Settings(BaseSettings):
    opensearch: OpenSearchSettings = OpenSearchSettings()
    exchange: ExchangeSettings = ExchangeSettings()
    pipeline: PipelineSettings = PipelineSettings()
    redis_url: str = "redis://localhost:6379"
    log_level: str = "INFO"

    model_config = {"env_prefix": ""}
