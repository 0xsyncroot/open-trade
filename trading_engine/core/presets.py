"""Trading preset strategies for the autonomous trading agent.

Presets define base parameters for different trading styles.
Users can customize any parameter via Telegram commands.
The agent applies these parameters when calculating leverage,
position sizing, and trade management.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class PresetName(str, Enum):
    """Available trading preset names."""

    SCALP = "scalp"
    SWING = "swing"
    TREND = "trend"
    SNIPER = "sniper"


@dataclass
class TradingPreset:
    """Configuration for a trading preset strategy."""

    name: str
    description: str
    timeframes: list[str]
    leverage_min: int
    leverage_max: int
    hold_duration: str
    stop_loss_pct: tuple[float, float]  # (min%, max%)
    take_profit_pct: tuple[float, float]  # (min%, max%)
    analysis_interval_minutes: int
    min_signal_strength: float
    circuit_breaker_drawdown_pct: float
    allowed_symbols: list[str] | None = None  # None = all default symbols
    only_direction: str | None = None  # "long", "short", or None = both
    aggression_multiplier: float = 1.0  # User can adjust
    position_size_multiplier: float = 1.0  # User can adjust
    custom_overrides: dict[str, Any] = field(default_factory=dict)

    def effective_leverage(self, calculated_leverage: int) -> int:
        """Apply preset constraints to calculated leverage."""
        adjusted = int(calculated_leverage * self.aggression_multiplier)
        # Apply user override if set
        max_lev = self.custom_overrides.get("max_leverage", self.leverage_max)
        return max(self.leverage_min, min(adjusted, max_lev))

    def should_trade(self, signal_strength: float, direction: str) -> bool:
        """Check if a trade should be taken based on preset rules."""
        if signal_strength < self.min_signal_strength:
            return False
        if self.only_direction and direction != self.only_direction:
            return False
        if self.allowed_symbols is not None:
            return True  # Symbol filtering done at caller level
        return True

    def get_stop_loss_pct(self, signal_strength: float) -> float:
        """Calculate stop-loss % based on signal strength.

        Stronger signals get tighter stops (more confident in direction).
        """
        sl_min, sl_max = self.stop_loss_pct
        # Higher signal = tighter stop (closer to sl_min)
        ratio = signal_strength
        return sl_max - (sl_max - sl_min) * ratio

    def get_take_profit_pct(self, signal_strength: float) -> float:
        """Calculate take-profit % based on signal strength.

        Stronger signals get wider targets (expect bigger moves).
        """
        tp_min, tp_max = self.take_profit_pct
        ratio = signal_strength
        return tp_min + (tp_max - tp_min) * ratio

    def apply_user_command(self, command: str) -> dict[str, Any]:
        """Parse and apply a user customization command.

        Returns dict of changes applied.
        """
        changes: dict[str, Any] = {}
        cmd = command.lower().strip()

        # Aggression modifiers
        if any(w in cmd for w in ["aggressive", "tăng", "mạnh"]):
            self.aggression_multiplier = 1.5
            changes["aggression_multiplier"] = 1.5

        if any(w in cmd for w in ["conservative", "giảm", "nhẹ", "thận trọng"]):
            self.aggression_multiplier = 0.5
            self.position_size_multiplier = 0.5
            changes["aggression_multiplier"] = 0.5
            changes["position_size_multiplier"] = 0.5

        # Direction constraints
        if any(w in cmd for w in ["chỉ long", "only long", "no short"]):
            self.only_direction = "long"
            changes["only_direction"] = "long"

        if any(w in cmd for w in ["chỉ short", "only short", "no long"]):
            self.only_direction = "short"
            changes["only_direction"] = "short"

        if any(w in cmd for w in ["both directions", "cả hai", "long short"]):
            self.only_direction = None
            changes["only_direction"] = None

        # Max leverage override
        for word in cmd.split():
            if word.endswith("x") and word[:-1].isdigit():
                max_lev = min(int(word[:-1]), 125)  # Binance max leverage
                self.custom_overrides["max_leverage"] = max_lev
                changes["max_leverage"] = max_lev
                break

        # Symbol filtering
        known_symbols = [
            "BTC", "ETH", "BNB", "SOL", "XRP",
            "ADA", "DOGE", "AVAX", "DOT", "LINK",
        ]
        mentioned = [s for s in known_symbols if s.lower() in cmd.lower()]
        if mentioned and any(w in cmd for w in ["chỉ trade", "only trade", "chỉ", "only"]):
            self.allowed_symbols = [f"{s}/USDT" for s in mentioned]
            changes["allowed_symbols"] = self.allowed_symbols

        # Position size
        if "50%" in cmd or "nửa" in cmd:
            self.position_size_multiplier = 0.5
            changes["position_size_multiplier"] = 0.5

        return changes

    def to_dict(self) -> dict[str, Any]:
        """Serialize preset to dict for JSON output."""
        return {
            "name": self.name,
            "description": self.description,
            "timeframes": self.timeframes,
            "leverage_range": f"{self.leverage_min}x-{self.leverage_max}x",
            "hold_duration": self.hold_duration,
            "stop_loss_pct": f"{self.stop_loss_pct[0]}%-{self.stop_loss_pct[1]}%",
            "take_profit_pct": f"{self.take_profit_pct[0]}%-{self.take_profit_pct[1]}%",
            "analysis_interval_minutes": self.analysis_interval_minutes,
            "min_signal_strength": self.min_signal_strength,
            "circuit_breaker_drawdown_pct": self.circuit_breaker_drawdown_pct,
            "aggression_multiplier": self.aggression_multiplier,
            "position_size_multiplier": self.position_size_multiplier,
            "only_direction": self.only_direction,
            "allowed_symbols": self.allowed_symbols,
            "custom_overrides": self.custom_overrides,
        }


# ============================================================
# Default Preset Definitions
# ============================================================

PRESET_SCALP = TradingPreset(
    name="scalp",
    description="Quick in/out, tight stop-loss, high leverage. Best for BTC/ETH in high-volume sessions.",
    timeframes=["1m", "5m"],
    leverage_min=5,
    leverage_max=20,
    hold_duration="seconds to minutes",
    stop_loss_pct=(0.3, 0.5),
    take_profit_pct=(0.5, 1.0),
    analysis_interval_minutes=1,
    min_signal_strength=0.6,
    circuit_breaker_drawdown_pct=3.0,
    allowed_symbols=["BTC/USDT", "ETH/USDT"],
)

PRESET_SWING = TradingPreset(
    name="swing",
    description="Ride medium-term trends, balanced risk/reward. Default preset for most traders.",
    timeframes=["1h", "4h"],
    leverage_min=3,
    leverage_max=10,
    hold_duration="hours to days",
    stop_loss_pct=(1.0, 3.0),
    take_profit_pct=(2.0, 5.0),
    analysis_interval_minutes=15,
    min_signal_strength=0.5,
    circuit_breaker_drawdown_pct=5.0,
)

PRESET_TREND = TradingPreset(
    name="trend",
    description="Follow major market trends, conservative leverage, wide stops. For patient traders.",
    timeframes=["4h", "1d"],
    leverage_min=2,
    leverage_max=7,
    hold_duration="days to weeks",
    stop_loss_pct=(3.0, 5.0),
    take_profit_pct=(5.0, 15.0),
    analysis_interval_minutes=60,
    min_signal_strength=0.5,
    circuit_breaker_drawdown_pct=8.0,
    allowed_symbols=[
        "BTC/USDT", "ETH/USDT", "BNB/USDT", "SOL/USDT", "XRP/USDT",
    ],
)

PRESET_SNIPER = TradingPreset(
    name="sniper",
    description="Event-driven, high-conviction setups only. Requires strong sentiment + on-chain confirmation.",
    timeframes=["5m", "15m"],
    leverage_min=10,
    leverage_max=25,
    hold_duration="minutes",
    stop_loss_pct=(0.5, 1.0),
    take_profit_pct=(1.0, 3.0),
    analysis_interval_minutes=5,
    min_signal_strength=0.8,
    circuit_breaker_drawdown_pct=3.0,
)

# Registry
PRESETS: dict[str, TradingPreset] = {
    "scalp": PRESET_SCALP,
    "swing": PRESET_SWING,
    "trend": PRESET_TREND,
    "sniper": PRESET_SNIPER,
}


def get_preset(name: str) -> TradingPreset:
    """Get a trading preset by name. Returns a copy to avoid mutation."""
    preset = PRESETS.get(name.lower())
    if preset is None:
        available = ", ".join(PRESETS.keys())
        raise ValueError(f"Unknown preset '{name}'. Available: {available}")
    # Return a copy so user customizations don't affect the default
    import copy
    return copy.deepcopy(preset)


def list_presets() -> list[dict[str, Any]]:
    """List all available presets."""
    return [p.to_dict() for p in PRESETS.values()]
