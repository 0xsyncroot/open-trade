"""Tests for Binance Futures extension: models, exchange, risk manager."""

import pytest
from trading_engine.core.models import (
    Order, Position, PositionSide, FundingRate, OrderSide, OrderType, OrderStatus,
)
from trading_engine.core.risk_manager import RiskManager
from trading_engine.core.presets import (
    get_preset, list_presets, TradingPreset, PRESETS, PresetName,
)


# ============================================================
# Model Tests
# ============================================================

class TestPositionSide:
    def test_enum_values(self):
        assert PositionSide.LONG == "long"
        assert PositionSide.SHORT == "short"
        assert PositionSide.BOTH == "both"

    def test_enum_from_string(self):
        assert PositionSide("long") == PositionSide.LONG
        assert PositionSide("short") == PositionSide.SHORT


class TestFundingRate:
    def test_create(self):
        fr = FundingRate(symbol="BTCUSDT", rate=0.0001)
        assert fr.symbol == "BTCUSDT"
        assert fr.rate == 0.0001
        assert fr.next_funding_time is None

    def test_with_timestamp(self):
        fr = FundingRate(symbol="ETHUSDT", rate=-0.0005)
        assert fr.rate == -0.0005
        assert fr.timestamp is not None  # Auto-set to now


class TestOrderFuturesFields:
    def test_default_futures_fields(self):
        o = Order(
            exchange="binance", symbol="BTCUSDT",
            side="buy", order_type="market", quantity=0.01,
        )
        assert o.leverage is None
        assert o.reduce_only is False
        assert o.position_side is None

    def test_futures_order(self):
        o = Order(
            exchange="binance", symbol="BTCUSDT",
            side="buy", order_type="limit", quantity=0.05,
            leverage=10, reduce_only=False, position_side="long",
        )
        assert o.leverage == 10
        assert o.reduce_only is False
        assert o.position_side == "long"

    def test_close_order(self):
        o = Order(
            exchange="binance", symbol="ETHUSDT",
            side="sell", order_type="market", quantity=1.0,
            reduce_only=True, position_side="long",
        )
        assert o.reduce_only is True


class TestPositionFuturesFields:
    def test_default_values(self):
        p = Position(symbol="BTCUSDT", exchange="binance", side="buy")
        assert p.leverage == 1
        assert p.margin_mode == "isolated"
        assert p.liquidation_price is None
        assert p.funding_fee_accumulated == 0.0
        assert p.position_side == "both"

    def test_futures_position(self):
        p = Position(
            symbol="BTCUSDT", exchange="binance", side="buy",
            leverage=15, margin_mode="cross",
            liquidation_price=25000.0,
            funding_fee_accumulated=12.5,
            position_side="long",
        )
        assert p.leverage == 15
        assert p.margin_mode == "cross"
        assert p.liquidation_price == 25000.0
        assert p.funding_fee_accumulated == 12.5
        assert p.position_side == "long"


# ============================================================
# Risk Manager Tests
# ============================================================

class TestRiskManager:
    def setup_method(self):
        self.rm = RiskManager()

    # Leverage calculation
    def test_leverage_strong_signal_low_vol(self):
        lev = self.rm.calculate_leverage(0.9, 1.0, 0.8, 0.0)
        assert lev >= 10, f"Strong signal should give high leverage, got {lev}"

    def test_leverage_weak_signal_high_vol(self):
        lev = self.rm.calculate_leverage(0.3, 8.0, 0.2, 5.0)
        assert lev <= 3, f"Weak signal should give low leverage, got {lev}"

    def test_leverage_minimum_is_1(self):
        lev = self.rm.calculate_leverage(0.0, 10.0, 0.0, 10.0)
        assert lev == 1

    def test_leverage_drawdown_reduces(self):
        lev_no_dd = self.rm.calculate_leverage(0.7, 2.0, 0.5, 0.0)
        lev_with_dd = self.rm.calculate_leverage(0.7, 2.0, 0.5, 8.0)
        assert lev_with_dd < lev_no_dd

    def test_leverage_sentiment_boosts(self):
        lev_no_sent = self.rm.calculate_leverage(0.7, 2.0, 0.0, 0.0)
        lev_with_sent = self.rm.calculate_leverage(0.7, 2.0, 0.9, 0.0)
        assert lev_with_sent >= lev_no_sent

    # Position sizing
    def test_position_size_basic(self):
        size = self.rm.calculate_position_size(
            balance=10000, risk_pct=2.0,
            entry_price=50000, stop_loss_price=49000, leverage=5,
        )
        assert size > 0
        assert isinstance(size, float)

    def test_position_size_zero_risk(self):
        size = self.rm.calculate_position_size(
            balance=10000, risk_pct=2.0,
            entry_price=50000, stop_loss_price=50000, leverage=5,
        )
        assert size == 0

    # Circuit breaker
    def test_circuit_breaker_scalp(self):
        assert self.rm.check_circuit_breaker(4.0, "scalp") is True
        assert self.rm.check_circuit_breaker(2.0, "scalp") is False

    def test_circuit_breaker_swing(self):
        assert self.rm.check_circuit_breaker(6.0, "swing") is True
        assert self.rm.check_circuit_breaker(4.0, "swing") is False

    def test_circuit_breaker_trend(self):
        assert self.rm.check_circuit_breaker(9.0, "trend") is True
        assert self.rm.check_circuit_breaker(7.0, "trend") is False

    # Liquidation distance
    def test_liquidation_distance_safe(self):
        p = Position(
            symbol="BTC", exchange="binance", side="buy",
            entry_price=50000, quantity=1.0,
            liquidation_price=30000,
        )
        alerts = self.rm.check_liquidation_distance([p])
        assert len(alerts) == 0

    def test_liquidation_distance_danger(self):
        p = Position(
            symbol="BTC", exchange="binance", side="buy",
            entry_price=50000, current_price=50000, quantity=1.0,
            liquidation_price=48000,  # 4% away, within 20% threshold
        )
        alerts = self.rm.check_liquidation_distance([p])
        assert len(alerts) >= 1

    # Funding rate
    def test_funding_rate_ok(self):
        p = Position(symbol="BTC", exchange="binance", side="buy", quantity=1.0)
        rates = {"BTC": 0.0001}  # Positive = longs receive, not unfavorable
        alerts = self.rm.check_funding_rate([p], rates)
        assert len(alerts) == 0

    def test_funding_rate_unfavorable(self):
        p = Position(symbol="BTC", exchange="binance", side="buy", quantity=1.0)
        rates = {"BTC": -0.002}  # Negative = longs pay, unfavorable
        alerts = self.rm.check_funding_rate([p], rates)
        assert len(alerts) >= 1


# ============================================================
# Preset Tests
# ============================================================

class TestPresets:
    def test_all_presets_exist(self):
        assert len(PRESETS) == 4
        assert "scalp" in PRESETS
        assert "swing" in PRESETS
        assert "trend" in PRESETS
        assert "sniper" in PRESETS

    def test_get_preset(self):
        p = get_preset("swing")
        assert p.name == "swing"
        assert p.leverage_min == 3
        assert p.leverage_max == 10

    def test_get_preset_case_insensitive(self):
        p = get_preset("SCALP")
        assert p.name == "scalp"

    def test_get_preset_invalid(self):
        with pytest.raises(ValueError, match="Unknown preset"):
            get_preset("invalid")

    def test_get_preset_returns_copy(self):
        p1 = get_preset("swing")
        p2 = get_preset("swing")
        p1.aggression_multiplier = 99
        assert p2.aggression_multiplier == 1.0

    def test_list_presets(self):
        presets = list_presets()
        assert len(presets) == 4
        names = [p["name"] for p in presets]
        assert "scalp" in names
        assert "swing" in names

    def test_effective_leverage(self):
        p = get_preset("swing")
        # Within range
        assert p.effective_leverage(5) == 5
        # Below min
        assert p.effective_leverage(1) == 3
        # Above max
        assert p.effective_leverage(15) == 10

    def test_effective_leverage_with_aggression(self):
        p = get_preset("swing")
        p.aggression_multiplier = 1.5
        assert p.effective_leverage(6) == 9  # 6 * 1.5 = 9

    def test_should_trade_signal_too_weak(self):
        p = get_preset("swing")  # min_signal_strength = 0.5
        assert p.should_trade(0.3, "long") is False
        assert p.should_trade(0.6, "long") is True

    def test_should_trade_direction_constraint(self):
        p = get_preset("swing")
        p.only_direction = "long"
        assert p.should_trade(0.7, "long") is True
        assert p.should_trade(0.7, "short") is False

    def test_stop_loss_calculation(self):
        p = get_preset("swing")  # SL: 1%-3%
        sl_strong = p.get_stop_loss_pct(0.9)
        sl_weak = p.get_stop_loss_pct(0.3)
        assert sl_strong < sl_weak  # Stronger = tighter stop

    def test_take_profit_calculation(self):
        p = get_preset("swing")  # TP: 2%-5%
        tp_strong = p.get_take_profit_pct(0.9)
        tp_weak = p.get_take_profit_pct(0.3)
        assert tp_strong > tp_weak  # Stronger = wider target

    def test_apply_aggressive_command(self):
        p = get_preset("swing")
        changes = p.apply_user_command("aggressive mode hôm nay")
        assert p.aggression_multiplier == 1.5
        assert "aggression_multiplier" in changes

    def test_apply_conservative_command(self):
        p = get_preset("swing")
        changes = p.apply_user_command("conservative, giảm size 50%")
        assert p.aggression_multiplier == 0.5
        assert p.position_size_multiplier == 0.5

    def test_apply_direction_constraint(self):
        p = get_preset("swing")
        p.apply_user_command("chỉ long tuần này")
        assert p.only_direction == "long"

    def test_apply_leverage_override(self):
        p = get_preset("swing")
        p.apply_user_command("max leverage 10x")
        assert p.custom_overrides["max_leverage"] == 10
        assert p.effective_leverage(15) == 10

    def test_apply_symbol_filter(self):
        p = get_preset("swing")
        p.apply_user_command("chỉ trade BTC ETH")
        assert p.allowed_symbols == ["BTC/USDT", "ETH/USDT"]

    def test_to_dict(self):
        p = get_preset("swing")
        d = p.to_dict()
        assert d["name"] == "swing"
        assert "leverage_range" in d
        assert "3x-10x" == d["leverage_range"]

    def test_preset_name_enum(self):
        assert PresetName.SCALP == "scalp"
        assert PresetName.SNIPER == "sniper"


# ============================================================
# Sentiment Tests
# ============================================================

class TestSentimentAnalyzer:
    def setup_method(self):
        from trading_engine.social.sentiment_analyzer import SentimentAnalyzer
        self.sa = SentimentAnalyzer()

    def test_bullish_text(self):
        score = self.sa.analyze_text("BTC moon pump breakout ATH bullish rocket")
        assert score > 0.3

    def test_bearish_text(self):
        score = self.sa.analyze_text("crash dump FUD sell bearish rug pull scam")
        assert score < -0.3

    def test_neutral_text(self):
        score = self.sa.analyze_text("Bitcoin traded sideways today with low volume")
        assert -0.3 <= score <= 0.3

    def test_empty_text(self):
        score = self.sa.analyze_text("")
        assert score == 0.0

    def test_analyze_batch(self):
        texts = [
            "BTC bullish breakout incoming",
            "ETH crash imminent dump now",
            "Market is sideways boring",
        ]
        score = self.sa.analyze_batch(texts)
        assert isinstance(score, float)
        assert -1.0 <= score <= 1.0

    def test_classify_news(self):
        result = self.sa.classify_news("Bitcoin Surges Past $100K on ETF Approval")
        assert result["label"] in ("positive", "negative", "neutral")
        assert 0 <= result["confidence"] <= 1


class TestSentimentAggregator:
    def test_weights_sum_to_1(self):
        from trading_engine.social.aggregator import SentimentAggregator
        agg = SentimentAggregator()
        total = sum(agg.weights.values())
        assert abs(total - 1.0) < 0.01


# ============================================================
# BinanceFuturesExchange Tests
# ============================================================

class TestBinanceFuturesExchange:
    def test_import(self):
        from trading_engine.exchanges.binance_futures import BinanceFuturesExchange
        assert BinanceFuturesExchange is not None

    def test_init_testnet(self):
        from trading_engine.exchanges.binance_futures import BinanceFuturesExchange
        from config.settings import ExchangeConfig
        config = ExchangeConfig(
            name="binance", api_key="test", api_secret="test", testnet=True,
        )
        exchange = BinanceFuturesExchange(config=config)
        assert exchange is not None
