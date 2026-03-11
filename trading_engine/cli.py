#!/usr/bin/env python3
"""Open Trade CLI - Bridge between ZeroClaw agent and Trading Engine.

Each command outputs clean JSON to stdout for ZeroClaw's shell tool to capture.
Errors go to stderr with JSON format: {"error": "message", "code": "ERROR_CODE"}
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import sys
from datetime import datetime, timezone
from typing import Any

import click
import numpy as np

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEMO_BASE_PRICES: dict[str, float] = {
    "BTC/USDT": 67500, "ETH/USDT": 3400, "BNB/USDT": 580,
    "SOL/USDT": 145, "XRP/USDT": 0.62, "ADA/USDT": 0.45,
    "DOGE/USDT": 0.12, "AVAX/USDT": 35, "DOT/USDT": 7.2,
    "LINK/USDT": 15.5,
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _normalize_symbol(symbol: str) -> str:
    """Normalize a symbol to uppercase with /USDT suffix if missing."""
    symbol = symbol.upper()
    if "/" not in symbol:
        symbol = f"{symbol}/USDT"
    return symbol


def _fetch_ohlcv_with_fallback(exchange, symbol: str, timeframe: str = "1h", limit: int = 100) -> list:
    """Fetch OHLCV data from exchange, falling back to demo data on failure."""
    if exchange:
        try:
            return exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
        except Exception:
            pass
    return _demo_ohlcv(symbol, timeframe, limit)


def _is_zeroclaw_agent() -> bool:
    """Check if running under ZeroClaw agent."""
    return os.environ.get("ZEROCLAW_AGENT", "").lower() in ("1", "true", "yes")


def _log_agent_action(command: str, data: dict | list) -> None:
    """Log agent action to the trading engine API (fire-and-forget)."""
    if not _is_zeroclaw_agent():
        return
    try:
        import urllib.request
        action = {
            "actionId": f"zc-{int(datetime.now(timezone.utc).timestamp()*1000)}",
            "type": command,
            "summary": f"ZeroClaw executed: {command}",
            "details": data if isinstance(data, dict) else {"items": data},
            "result": "success",
            "timestamp": _now_iso(),
        }
        headers = {"Content-Type": "application/json"}
        service_token = os.environ.get("AGENT_SERVICE_TOKEN", "")
        if service_token:
            headers["X-Service-Token"] = service_token
        api_url = os.environ.get("AGENT_API_URL", "http://localhost:8080")
        req = urllib.request.Request(
            f"{api_url}/v1/agent/actions",
            data=json.dumps(action).encode(),
            headers=headers,
            method="POST",
        )
        urllib.request.urlopen(req, timeout=2)
    except Exception:
        pass  # Fire-and-forget, don't block CLI output


def _out(data: dict | list, command: str = "") -> None:
    """Print JSON to stdout and optionally log agent activity."""
    click.echo(json.dumps(data, indent=2, default=str))
    if command:
        _log_agent_action(command, data)


def _err(message: str, code: str = "ERROR") -> None:
    """Print error JSON to stderr and exit."""
    click.echo(json.dumps({"error": message, "code": code}), err=True)
    sys.exit(1)


def _run(coro):
    """Run an async function."""
    return asyncio.run(coro)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Technical Indicator calculations (standalone, numpy-based)
# ---------------------------------------------------------------------------

def _sma(data: np.ndarray, period: int) -> float | None:
    if len(data) < period:
        return None
    return float(np.mean(data[-period:]))


def _ema(data: np.ndarray, period: int) -> float | None:
    if len(data) < period:
        return None
    alpha = 2 / (period + 1)
    ema_val = data[0]
    for price in data[1:]:
        ema_val = alpha * price + (1 - alpha) * ema_val
    return float(ema_val)


def _ema_series(data: np.ndarray, period: int) -> np.ndarray:
    """Compute full EMA series (needed for MACD signal line)."""
    alpha = 2 / (period + 1)
    result = np.empty_like(data)
    result[0] = data[0]
    for i in range(1, len(data)):
        result[i] = alpha * data[i] + (1 - alpha) * result[i - 1]
    return result


def _rsi(data: np.ndarray, period: int = 14) -> float | None:
    if len(data) < period + 1:
        return None
    deltas = np.diff(data)
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)
    # Wilder's smoothing (exponential moving average)
    avg_gain = float(np.mean(gains[:period]))
    avg_loss = float(np.mean(losses[:period]))
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return float(100 - (100 / (1 + rs)))


def _stochastic_rsi(data: np.ndarray, rsi_period: int = 14, stoch_period: int = 14,
                     k_smooth: int = 3, d_smooth: int = 3) -> dict | None:
    """Stochastic RSI — momentum oscillator of RSI itself."""
    if len(data) < rsi_period + stoch_period + k_smooth:
        return None
    # Compute RSI series
    deltas = np.diff(data)
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)
    rsi_vals = []
    avg_gain = float(np.mean(gains[:rsi_period]))
    avg_loss = float(np.mean(losses[:rsi_period]))
    if avg_loss == 0:
        rsi_vals.append(100.0)
    else:
        rsi_vals.append(100 - (100 / (1 + avg_gain / avg_loss)))
    for i in range(rsi_period, len(gains)):
        avg_gain = (avg_gain * (rsi_period - 1) + gains[i]) / rsi_period
        avg_loss = (avg_loss * (rsi_period - 1) + losses[i]) / rsi_period
        if avg_loss == 0:
            rsi_vals.append(100.0)
        else:
            rsi_vals.append(100 - (100 / (1 + avg_gain / avg_loss)))
    rsi_arr = np.array(rsi_vals)
    if len(rsi_arr) < stoch_period:
        return None
    # Stochastic of RSI
    stoch_k_vals = []
    for i in range(stoch_period - 1, len(rsi_arr)):
        window = rsi_arr[i - stoch_period + 1:i + 1]
        low = np.min(window)
        high = np.max(window)
        if high == low:
            stoch_k_vals.append(50.0)
        else:
            stoch_k_vals.append(float((rsi_arr[i] - low) / (high - low) * 100))
    if len(stoch_k_vals) < k_smooth:
        return None
    k = float(np.mean(stoch_k_vals[-k_smooth:]))
    d = float(np.mean(stoch_k_vals[-d_smooth:])) if len(stoch_k_vals) >= d_smooth else k
    return {"k": round(k, 2), "d": round(d, 2)}


def _macd(data: np.ndarray) -> dict | None:
    """MACD with proper EMA(9) signal line."""
    if len(data) < 35:  # Need enough data for EMA26 + signal EMA9
        return None
    ema12_series = _ema_series(data, 12)
    ema26_series = _ema_series(data, 26)
    macd_line_series = ema12_series - ema26_series
    signal_series = _ema_series(macd_line_series[25:], 9)  # EMA9 of MACD from valid data
    macd_val = float(macd_line_series[-1])
    signal_val = float(signal_series[-1])
    histogram = macd_val - signal_val
    return {"macd": round(macd_val, 4), "signal": round(signal_val, 4),
            "histogram": round(histogram, 4)}


def _bollinger(data: np.ndarray, period: int = 20, std_dev: float = 2.0) -> dict | None:
    if len(data) < period:
        return None
    sma = float(np.mean(data[-period:]))
    std = float(np.std(data[-period:]))
    upper = sma + std_dev * std
    lower = sma - std_dev * std
    # %B: position of price within bands (0 = lower, 1 = upper)
    price = float(data[-1])
    pct_b = (price - lower) / (upper - lower) if upper != lower else 0.5
    return {"upper": round(upper, 2), "middle": round(sma, 2),
            "lower": round(lower, 2),
            "bandwidth": round((std_dev * std * 2) / sma * 100, 4),
            "percent_b": round(pct_b, 4)}


def _atr(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int = 14) -> float | None:
    if len(closes) < period + 1:
        return None
    trs = []
    for i in range(1, len(closes)):
        tr = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
        trs.append(tr)
    if len(trs) < period:
        return None
    return float(np.mean(trs[-period:]))


def _adx(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int = 14) -> dict | None:
    """Average Directional Index — trend strength (0-100)."""
    if len(closes) < period * 2 + 1:
        return None
    plus_dm = []
    minus_dm = []
    tr_list = []
    for i in range(1, len(closes)):
        up = highs[i] - highs[i - 1]
        down = lows[i - 1] - lows[i]
        plus_dm.append(up if up > down and up > 0 else 0)
        minus_dm.append(down if down > up and down > 0 else 0)
        tr_list.append(max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]),
                           abs(lows[i] - closes[i - 1])))
    # Wilder's smoothing
    atr_val = float(np.mean(tr_list[:period]))
    plus_di_smooth = float(np.mean(plus_dm[:period]))
    minus_di_smooth = float(np.mean(minus_dm[:period]))
    dx_list = []
    for i in range(period, len(tr_list)):
        atr_val = (atr_val * (period - 1) + tr_list[i]) / period
        plus_di_smooth = (plus_di_smooth * (period - 1) + plus_dm[i]) / period
        minus_di_smooth = (minus_di_smooth * (period - 1) + minus_dm[i]) / period
        if atr_val == 0:
            continue
        plus_di = (plus_di_smooth / atr_val) * 100
        minus_di = (minus_di_smooth / atr_val) * 100
        di_sum = plus_di + minus_di
        if di_sum == 0:
            dx_list.append(0)
        else:
            dx_list.append(abs(plus_di - minus_di) / di_sum * 100)
    if len(dx_list) < period:
        return None
    adx_val = float(np.mean(dx_list[-period:]))
    plus_di_final = (plus_di_smooth / atr_val * 100) if atr_val else 0
    minus_di_final = (minus_di_smooth / atr_val * 100) if atr_val else 0
    trend = "strong" if adx_val > 25 else "weak"
    direction = "bullish" if plus_di_final > minus_di_final else "bearish"
    return {"adx": round(adx_val, 2), "plus_di": round(plus_di_final, 2),
            "minus_di": round(minus_di_final, 2), "trend": trend, "direction": direction}


def _ichimoku(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray) -> dict | None:
    """Ichimoku Cloud — complete trading system."""
    if len(closes) < 52:
        return None
    # Tenkan-sen (Conversion Line): (9-period high + 9-period low) / 2
    tenkan = (np.max(highs[-9:]) + np.min(lows[-9:])) / 2
    # Kijun-sen (Base Line): (26-period high + 26-period low) / 2
    kijun = (np.max(highs[-26:]) + np.min(lows[-26:])) / 2
    # Senkou Span A (Leading Span A): (Tenkan + Kijun) / 2
    senkou_a = (tenkan + kijun) / 2
    # Senkou Span B (Leading Span B): (52-period high + 52-period low) / 2
    senkou_b = (np.max(highs[-52:]) + np.min(lows[-52:])) / 2
    # Chikou Span (Lagging Span): close shifted 26 periods back
    chikou = float(closes[-1])  # current close, plotted 26 bars back
    price = float(closes[-1])
    cloud_top = max(senkou_a, senkou_b)
    cloud_bottom = min(senkou_a, senkou_b)
    if price > cloud_top:
        position = "above_cloud"
    elif price < cloud_bottom:
        position = "below_cloud"
    else:
        position = "inside_cloud"
    signal = "bullish" if tenkan > kijun and price > cloud_top else \
             "bearish" if tenkan < kijun and price < cloud_bottom else "neutral"
    return {
        "tenkan_sen": round(float(tenkan), 2),
        "kijun_sen": round(float(kijun), 2),
        "senkou_span_a": round(float(senkou_a), 2),
        "senkou_span_b": round(float(senkou_b), 2),
        "chikou_span": round(chikou, 2),
        "cloud_top": round(float(cloud_top), 2),
        "cloud_bottom": round(float(cloud_bottom), 2),
        "price_position": position,
        "signal": signal,
    }


def _fibonacci_levels(highs: np.ndarray, lows: np.ndarray, lookback: int = 50) -> dict | None:
    """Fibonacci retracement levels from recent swing high/low."""
    if len(highs) < lookback:
        return None
    recent_highs = highs[-lookback:]
    recent_lows = lows[-lookback:]
    swing_high = float(np.max(recent_highs))
    swing_low = float(np.min(recent_lows))
    diff = swing_high - swing_low
    if diff == 0:
        return None
    return {
        "swing_high": round(swing_high, 2),
        "swing_low": round(swing_low, 2),
        "level_0": round(swing_high, 2),
        "level_236": round(swing_high - 0.236 * diff, 2),
        "level_382": round(swing_high - 0.382 * diff, 2),
        "level_500": round(swing_high - 0.5 * diff, 2),
        "level_618": round(swing_high - 0.618 * diff, 2),
        "level_786": round(swing_high - 0.786 * diff, 2),
        "level_1000": round(swing_low, 2),
    }


def _mfi(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray,
         volumes: np.ndarray, period: int = 14) -> float | None:
    """Money Flow Index — volume-weighted RSI."""
    if len(closes) < period + 1:
        return None
    typical = (highs + lows + closes) / 3
    raw_mf = typical * volumes
    pos_mf = 0.0
    neg_mf = 0.0
    for i in range(-period, 0):
        if typical[i] > typical[i - 1]:
            pos_mf += raw_mf[i]
        elif typical[i] < typical[i - 1]:
            neg_mf += raw_mf[i]
    if neg_mf == 0:
        return 100.0
    mfr = pos_mf / neg_mf
    return float(100 - (100 / (1 + mfr)))


def _williams_r(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray,
                period: int = 14) -> float | None:
    """Williams %R — overbought/oversold oscillator (-100 to 0)."""
    if len(closes) < period:
        return None
    highest = float(np.max(highs[-period:]))
    lowest = float(np.min(lows[-period:]))
    if highest == lowest:
        return -50.0
    return float((highest - closes[-1]) / (highest - lowest) * -100)


def _supertrend(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray,
                period: int = 10, multiplier: float = 3.0) -> dict | None:
    """Supertrend — trend-following overlay indicator."""
    if len(closes) < period + 1:
        return None
    # ATR
    trs = []
    for i in range(1, len(closes)):
        tr = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
        trs.append(tr)
    if len(trs) < period:
        return None
    atr_val = float(np.mean(trs[-period:]))
    hl2 = (highs[-1] + lows[-1]) / 2
    upper_band = float(hl2 + multiplier * atr_val)
    lower_band = float(hl2 - multiplier * atr_val)
    # Simplified: trend based on close vs bands
    trend = "up" if closes[-1] > upper_band else "down" if closes[-1] < lower_band else "up"
    st_value = lower_band if trend == "up" else upper_band
    return {"value": round(st_value, 2), "trend": trend,
            "upper_band": round(upper_band, 2), "lower_band": round(lower_band, 2)}


def _pivot_points(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray) -> dict | None:
    """Classic pivot points from last completed candle."""
    if len(closes) < 2:
        return None
    h, l, c = float(highs[-2]), float(lows[-2]), float(closes[-2])
    pp = (h + l + c) / 3
    return {
        "pp": round(pp, 2),
        "r1": round(2 * pp - l, 2), "r2": round(pp + (h - l), 2),
        "r3": round(h + 2 * (pp - l), 2),
        "s1": round(2 * pp - h, 2), "s2": round(pp - (h - l), 2),
        "s3": round(l - 2 * (h - pp), 2),
    }


def _obv(closes: np.ndarray, volumes: np.ndarray) -> float | None:
    if len(closes) < 2:
        return None
    obv = 0.0
    for i in range(1, len(closes)):
        if closes[i] > closes[i - 1]:
            obv += volumes[i]
        elif closes[i] < closes[i - 1]:
            obv -= volumes[i]
    return float(obv)


def _vwap(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, volumes: np.ndarray) -> float | None:
    if len(closes) < 1:
        return None
    typical = (highs + lows + closes) / 3
    cum_tp_vol = np.sum(typical * volumes)
    cum_vol = np.sum(volumes)
    if cum_vol == 0:
        return None
    return float(cum_tp_vol / cum_vol)


def _support_resistance(closes: np.ndarray, highs: np.ndarray, lows: np.ndarray,
                         lookback: int = 50) -> dict | None:
    """Detect key support/resistance levels from price action."""
    if len(closes) < lookback:
        return None
    recent_closes = closes[-lookback:]
    recent_highs = highs[-lookback:]
    recent_lows = lows[-lookback:]
    # Find local peaks and troughs
    resistances = []
    supports = []
    for i in range(2, len(recent_closes) - 2):
        if recent_highs[i] > recent_highs[i - 1] and recent_highs[i] > recent_highs[i - 2] \
           and recent_highs[i] > recent_highs[i + 1] and recent_highs[i] > recent_highs[i + 2]:
            resistances.append(float(recent_highs[i]))
        if recent_lows[i] < recent_lows[i - 1] and recent_lows[i] < recent_lows[i - 2] \
           and recent_lows[i] < recent_lows[i + 1] and recent_lows[i] < recent_lows[i + 2]:
            supports.append(float(recent_lows[i]))
    price = float(closes[-1])
    nearest_resistance = min(resistances, key=lambda x: abs(x - price)) if resistances else None
    nearest_support = min(supports, key=lambda x: abs(x - price)) if supports else None
    return {
        "nearest_resistance": round(nearest_resistance, 2) if nearest_resistance else None,
        "nearest_support": round(nearest_support, 2) if nearest_support else None,
        "resistance_levels": sorted([round(r, 2) for r in resistances])[-3:] if resistances else [],
        "support_levels": sorted([round(s, 2) for s in supports])[:3] if supports else [],
    }


def _compute_all_indicators(ohlcv: list[list]) -> dict:
    """Compute comprehensive technical indicators from OHLCV data (20+ indicators)."""
    if not ohlcv or len(ohlcv) < 30:
        return {"error": "Insufficient data", "count": len(ohlcv) if ohlcv else 0}

    arr = np.array(ohlcv, dtype=float)
    highs = arr[:, 2]
    lows = arr[:, 3]
    closes = arr[:, 4]
    volumes = arr[:, 5]

    rsi = _rsi(closes)
    stoch_rsi = _stochastic_rsi(closes)
    macd = _macd(closes)
    bb = _bollinger(closes)
    atr = _atr(highs, lows, closes)
    adx = _adx(highs, lows, closes)
    ichimoku = _ichimoku(highs, lows, closes)
    fib = _fibonacci_levels(highs, lows)
    mfi = _mfi(highs, lows, closes, volumes)
    williams = _williams_r(highs, lows, closes)
    supertrend = _supertrend(highs, lows, closes)
    pivots = _pivot_points(highs, lows, closes)
    sr = _support_resistance(closes, highs, lows)

    indicators: dict[str, Any] = {
        # Moving Averages
        "sma_7": _sma(closes, 7),
        "sma_25": _sma(closes, 25),
        "sma_99": _sma(closes, 99),
        "ema_12": _ema(closes, 12),
        "ema_26": _ema(closes, 26),
        "ema_200": _ema(closes, 200),
        # Momentum
        "rsi_14": rsi,
        "stochastic_rsi": stoch_rsi,
        "williams_r": round(williams, 2) if williams is not None else None,
        "mfi_14": round(mfi, 2) if mfi is not None else None,
        # Trend
        "macd": macd,
        "adx": adx,
        "ichimoku": ichimoku,
        "supertrend": supertrend,
        # Volatility
        "bollinger": bb,
        "atr_14": atr,
        # Volume
        "obv": _obv(closes, volumes),
        "vwap": _vwap(highs, lows, closes, volumes),
        # Levels
        "fibonacci": fib,
        "pivot_points": pivots,
        "support_resistance": sr,
    }

    # Round top-level numeric values
    for k, v in indicators.items():
        if isinstance(v, float):
            indicators[k] = round(v, 4)

    # --- Multi-factor scoring system (8 signals) ---
    bullish_signals = 0
    bearish_signals = 0
    total_signals = 0

    # 1. RSI
    if rsi is not None:
        total_signals += 1
        if rsi < 30:
            bullish_signals += 1
        elif rsi > 70:
            bearish_signals += 1

    # 2. Stochastic RSI
    if stoch_rsi:
        total_signals += 1
        if stoch_rsi["k"] < 20:
            bullish_signals += 1
        elif stoch_rsi["k"] > 80:
            bearish_signals += 1

    # 3. MACD histogram
    if macd:
        total_signals += 1
        if macd["histogram"] > 0:
            bullish_signals += 1
        else:
            bearish_signals += 1

    # 4. EMA cross (12/26)
    ema12 = indicators.get("ema_12")
    ema26 = indicators.get("ema_26")
    if ema12 and ema26:
        total_signals += 1
        if ema12 > ema26:
            bullish_signals += 1
        else:
            bearish_signals += 1

    # 5. Price vs SMA25
    sma25 = indicators.get("sma_25")
    if sma25:
        total_signals += 1
        if closes[-1] > sma25:
            bullish_signals += 1
        else:
            bearish_signals += 1

    # 6. ADX trend
    if adx:
        total_signals += 1
        if adx["trend"] == "strong":
            if adx["direction"] == "bullish":
                bullish_signals += 1
            else:
                bearish_signals += 1

    # 7. Ichimoku cloud
    if ichimoku:
        total_signals += 1
        if ichimoku["signal"] == "bullish":
            bullish_signals += 1
        elif ichimoku["signal"] == "bearish":
            bearish_signals += 1

    # 8. Supertrend
    if supertrend:
        total_signals += 1
        if supertrend["trend"] == "up":
            bullish_signals += 1
        else:
            bearish_signals += 1

    # Assessment with confidence
    if total_signals == 0:
        assessment = "neutral"
    elif bullish_signals > bearish_signals + 1:
        assessment = "bullish"
    elif bearish_signals > bullish_signals + 1:
        assessment = "bearish"
    else:
        assessment = "neutral"

    confidence = abs(bullish_signals - bearish_signals) / max(total_signals, 1)

    indicators["assessment"] = assessment
    indicators["confidence"] = round(confidence, 3)
    indicators["bullish_count"] = bullish_signals
    indicators["bearish_count"] = bearish_signals
    indicators["total_signals"] = total_signals
    indicators["last_close"] = float(closes[-1])
    indicators["data_points"] = len(ohlcv)

    return indicators


# ---------------------------------------------------------------------------
# Exchange helpers
# ---------------------------------------------------------------------------

def _get_exchange():
    """Get exchange instance. Returns ccxt exchange or None."""
    try:
        import ccxt
        name = os.getenv("EXCHANGE_NAME", "binance")
        testnet = os.getenv("EXCHANGE_TESTNET", "true").lower() == "true"
        api_key = os.getenv("EXCHANGE_API_KEY", "")
        api_secret = os.getenv("EXCHANGE_API_SECRET", "")

        if not api_key or not api_secret:
            click.echo("Warning: EXCHANGE_API_KEY or EXCHANGE_API_SECRET not set. Using demo mode.", err=True)
            return None

        exchange_class = getattr(ccxt, f"{name}usdm", None) or getattr(ccxt, name)
        opts: dict[str, Any] = {
            "apiKey": api_key,
            "secret": api_secret,
            "enableRateLimit": True,
            "options": {"defaultType": "future"},
        }
        if testnet:
            opts["options"]["demo"] = True
        return exchange_class(opts)
    except Exception:
        return None


def _demo_ticker(symbol: str) -> dict:
    """Generate demo ticker data."""
    base = DEMO_BASE_PRICES.get(symbol, 100)
    change = random.uniform(-5, 5)
    return {
        "symbol": symbol, "last": round(base * (1 + change/100), 2),
        "bid": round(base * 0.999, 2), "ask": round(base * 1.001, 2),
        "high": round(base * 1.03, 2), "low": round(base * 0.97, 2),
        "volume": round(random.uniform(1e6, 1e8), 0),
        "change24h": round(change, 2), "fundingRate": round(random.uniform(-0.001, 0.001), 6),
        "timestamp": _now_iso(), "demo": True,
    }


def _demo_ohlcv(symbol: str, timeframe: str, limit: int = 100) -> list:
    """Generate demo OHLCV data."""
    base = DEMO_BASE_PRICES.get(symbol, 100)
    now = int(datetime.now(timezone.utc).timestamp() * 1000)
    tf_ms = {"1m": 60000, "5m": 300000, "15m": 900000,
             "1h": 3600000, "4h": 14400000, "1d": 86400000}.get(timeframe, 3600000)
    data = []
    price = base
    for i in range(limit):
        ts = now - (limit - i) * tf_ms
        change = random.gauss(0, 0.005) * price
        o = price
        c = price + change
        h = max(o, c) + abs(random.gauss(0, 0.002) * price)
        l = min(o, c) - abs(random.gauss(0, 0.002) * price)
        v = random.uniform(100, 10000) * base / 100
        data.append([ts, round(o, 2), round(h, 2), round(l, 2), round(c, 2), round(v, 2)])
        price = c
    return data


# ---------------------------------------------------------------------------
# CLI Commands
# ---------------------------------------------------------------------------

@click.group()
def cli():
    """Open Trade CLI - ZeroClaw Trading Skill Interface."""
    pass


@cli.command("market-data")
@click.argument("symbol")
def market_data(symbol: str):
    """Get current market data for a symbol."""
    symbol = _normalize_symbol(symbol)

    exchange = _get_exchange()
    if exchange:
        try:
            ticker = exchange.fetch_ticker(symbol)
            result = {
                "symbol": symbol,
                "last": ticker.get("last"),
                "bid": ticker.get("bid"),
                "ask": ticker.get("ask"),
                "high": ticker.get("high"),
                "low": ticker.get("low"),
                "volume": ticker.get("baseVolume"),
                "change24h": ticker.get("percentage"),
                "timestamp": _now_iso(),
                "demo": False,
            }
            # Try to get funding rate
            try:
                fr = exchange.fetch_funding_rate(symbol)
                result["fundingRate"] = fr.get("fundingRate")
                result["nextFundingTime"] = fr.get("fundingDatetime")
            except Exception:
                result["fundingRate"] = None
            _out(result)
        except Exception as e:
            _out(_demo_ticker(symbol))
    else:
        _out(_demo_ticker(symbol))


@cli.command("analyze")
@click.argument("symbol")
@click.option("--timeframe", "-t", default="1h", help="Candlestick timeframe")
def analyze(symbol: str, timeframe: str):
    """Run technical analysis on a symbol."""
    symbol = _normalize_symbol(symbol)

    exchange = _get_exchange()
    ohlcv = _fetch_ohlcv_with_fallback(exchange, symbol, timeframe)

    indicators = _compute_all_indicators(ohlcv)
    indicators["symbol"] = symbol
    indicators["timeframe"] = timeframe
    indicators["timestamp"] = _now_iso()
    if not exchange:
        indicators["demo"] = True
    _out(indicators)


@cli.command("sentiment")
@click.argument("symbol")
def sentiment(symbol: str):
    """Get social sentiment score for a symbol."""
    symbol = _normalize_symbol(symbol)

    try:
        from trading_engine.social.aggregator import SentimentAggregator
        agg = SentimentAggregator()
        result = _run(agg.aggregate(symbol.split("/")[0]))
        _out(result)
    except Exception as e:
        _out({
            "symbol": symbol, "composite_score": 0.0, "confidence": 0.0,
            "sources": {}, "signals": [], "error": str(e),
            "timestamp": _now_iso(), "demo": True,
        })


@cli.command("signal")
@click.argument("symbol")
@click.option("--timeframe", "-t", default="1h")
@click.option("--preset", "-p", default="swing")
def signal(symbol: str, timeframe: str, preset: str):
    """Get combined trading signal (TA + sentiment)."""
    symbol = _normalize_symbol(symbol)

    # Get technical analysis
    exchange = _get_exchange()
    ohlcv = _fetch_ohlcv_with_fallback(exchange, symbol, timeframe)

    indicators = _compute_all_indicators(ohlcv)

    # TA score
    bull = indicators.get("bullish_count", 0)
    bear = indicators.get("bearish_count", 0)
    total = max(bull + bear, 1)
    ta_score = (bull - bear) / total  # -1 to 1

    # Sentiment score
    try:
        from trading_engine.social.aggregator import SentimentAggregator
        agg = SentimentAggregator()
        sent_result = _run(agg.aggregate(symbol.split("/")[0]))
        sentiment_score = sent_result.get("composite_score", 0.0)
        sentiment_confidence = sent_result.get("confidence", 0.0)
    except Exception:
        sentiment_score = 0.0
        sentiment_confidence = 0.0

    # Combined signal strength
    signal_strength = abs(
        ta_score * 0.50 +
        sentiment_score * 0.30 +
        0.20  # Volume/momentum placeholder
    )
    signal_strength = min(signal_strength, 1.0)

    # Direction
    combined = ta_score * 0.6 + sentiment_score * 0.4
    if combined > 0.15 and signal_strength >= 0.5:
        direction = "LONG"
    elif combined < -0.15 and signal_strength >= 0.5:
        direction = "SHORT"
    else:
        direction = "HOLD"

    # Risk-adaptive leverage
    from trading_engine.core.risk_manager import RiskManager
    rm = RiskManager()
    atr = indicators.get("atr_14", 2.0) or 2.0
    leverage = rm.calculate_leverage(signal_strength, atr, sentiment_confidence, 0.0)

    # Apply preset constraints
    from trading_engine.core.presets import get_preset
    try:
        p = get_preset(preset)
        leverage = p.effective_leverage(leverage)
    except ValueError:
        pass

    # Reasons
    reasons = []
    rsi = indicators.get("rsi_14")
    if rsi:
        if rsi < 30:
            reasons.append(f"RSI oversold ({rsi:.1f})")
        elif rsi > 70:
            reasons.append(f"RSI overbought ({rsi:.1f})")
        else:
            reasons.append(f"RSI neutral ({rsi:.1f})")

    macd_data = indicators.get("macd")
    if macd_data:
        if macd_data["histogram"] > 0:
            reasons.append("MACD bullish")
        else:
            reasons.append("MACD bearish")

    if sentiment_score > 0.2:
        reasons.append(f"Sentiment bullish ({sentiment_score:.2f})")
    elif sentiment_score < -0.2:
        reasons.append(f"Sentiment bearish ({sentiment_score:.2f})")

    _out({
        "symbol": symbol,
        "signal": direction,
        "strength": round(signal_strength, 3),
        "leverage": leverage,
        "preset": preset,
        "reasons": reasons,
        "ta_score": round(ta_score, 3),
        "sentiment_score": round(sentiment_score, 3),
        "sentiment_confidence": round(sentiment_confidence, 3),
        "indicators": {
            "rsi": indicators.get("rsi_14"),
            "macd_histogram": macd_data["histogram"] if macd_data else None,
            "ema_cross": "golden" if (indicators.get("ema_12", 0) or 0) > (indicators.get("ema_26", 0) or 0) else "death",
            "above_sma25": float(indicators.get("last_close", 0)) > float(indicators.get("sma_25", 0) or 0),
            "atr": indicators.get("atr_14"),
            "assessment": indicators.get("assessment"),
        },
        "timestamp": _now_iso(),
        "demo": not bool(exchange),
    }, command="signal")


@cli.command("order")
@click.argument("symbol")
@click.argument("side", type=click.Choice(["long", "short"]))
@click.argument("quantity", type=float)
@click.option("--leverage", "-l", type=int, default=None)
@click.option("--stop-loss", type=float, default=None)
@click.option("--take-profit", type=float, default=None)
def order(symbol: str, side: str, quantity: float, leverage: int | None,
          stop_loss: float | None, take_profit: float | None):
    """Place a futures order."""
    symbol = _normalize_symbol(symbol)

    exchange = _get_exchange()
    if not exchange:
        _out({
            "orderId": f"demo-{int(datetime.now(timezone.utc).timestamp())}",
            "symbol": symbol, "side": side, "quantity": quantity,
            "leverage": leverage or 3, "status": "filled",
            "timestamp": _now_iso(), "demo": True,
        }, command="order")
        return

    try:
        # Set leverage if specified
        if leverage:
            exchange.set_leverage(leverage, symbol)

        # Place order
        ccxt_side = "buy" if side == "long" else "sell"
        result = exchange.create_market_order(symbol, ccxt_side, quantity)

        _out({
            "orderId": result.get("id"),
            "symbol": symbol, "side": side, "quantity": quantity,
            "leverage": leverage, "price": result.get("average") or result.get("price"),
            "status": result.get("status", "unknown"),
            "timestamp": _now_iso(), "demo": False,
        }, command="order")
    except Exception as e:
        _err(str(e), "ORDER_FAILED")


@cli.command("positions")
def positions():
    """List all open futures positions."""
    exchange = _get_exchange()
    if not exchange:
        _out({"positions": [], "total_unrealized_pnl": 0, "demo": True,
              "timestamp": _now_iso()})
        return

    try:
        pos_list = exchange.fetch_positions()
        positions_data = []
        total_pnl = 0.0
        for p in pos_list:
            size = float(p.get("contracts", 0) or 0)
            if size == 0:
                continue
            upnl = float(p.get("unrealizedPnl", 0) or 0)
            total_pnl += upnl
            positions_data.append({
                "symbol": p.get("symbol"),
                "side": p.get("side"),
                "size": size,
                "entryPrice": p.get("entryPrice"),
                "markPrice": p.get("markPrice"),
                "unrealizedPnl": round(upnl, 2),
                "leverage": p.get("leverage"),
                "liquidationPrice": p.get("liquidationPrice"),
                "marginType": p.get("marginMode"),
            })

        _out({"positions": positions_data,
              "total_unrealized_pnl": round(total_pnl, 2),
              "count": len(positions_data),
              "timestamp": _now_iso(), "demo": False})
    except Exception as e:
        _err(str(e), "POSITIONS_FAILED")


@cli.command("close")
@click.argument("symbol")
@click.option("--side", type=click.Choice(["long", "short"]), default=None)
def close(symbol: str, side: str | None):
    """Close a position for a symbol."""
    symbol = _normalize_symbol(symbol)

    exchange = _get_exchange()
    if not exchange:
        _out({"symbol": symbol, "closed": True, "pnl": 0.0,
              "timestamp": _now_iso(), "demo": True})
        return

    try:
        pos_list = exchange.fetch_positions([symbol])
        closed = False
        pnl = 0.0
        for p in pos_list:
            size = float(p.get("contracts", 0) or 0)
            if size == 0:
                continue
            pos_side = p.get("side", "long")
            if side and pos_side != side:
                continue
            close_side = "sell" if pos_side == "long" else "buy"
            exchange.create_market_order(
                symbol, close_side, size, params={"reduceOnly": True},
            )
            pnl = float(p.get("unrealizedPnl", 0) or 0)
            closed = True

        _out({"symbol": symbol, "closed": closed, "pnl": round(pnl, 2),
              "timestamp": _now_iso(), "demo": False})
    except Exception as e:
        _err(str(e), "CLOSE_FAILED")


@cli.command("balance")
def balance():
    """Get account balance."""
    exchange = _get_exchange()
    if not exchange:
        _out({"total": 10000, "available": 8500, "used": 1500,
              "unrealizedPnl": 125.50, "marginRatio": 15.0,
              "timestamp": _now_iso(), "demo": True})
        return

    try:
        bal = exchange.fetch_balance()
        total = float(bal.get("total", {}).get("USDT", 0))
        free = float(bal.get("free", {}).get("USDT", 0))
        used = float(bal.get("used", {}).get("USDT", 0))
        _out({"total": round(total, 2), "available": round(free, 2),
              "used": round(used, 2), "currency": "USDT",
              "timestamp": _now_iso(), "demo": False})
    except Exception as e:
        _err(str(e), "BALANCE_FAILED")


@cli.command("risk-check")
def risk_check():
    """Portfolio risk analysis."""
    from trading_engine.core.risk_manager import RiskManager
    rm = RiskManager()

    exchange = _get_exchange()
    if not exchange:
        _out({
            "status": "healthy", "risk_level": "low",
            "total_exposure": 0, "positions": 0,
            "daily_pnl": 0, "daily_pnl_pct": 0,
            "alerts": [],
            "timestamp": _now_iso(), "demo": True,
        })
        return

    try:
        positions_raw = exchange.fetch_positions()
        bal = exchange.fetch_balance()

        total_equity = float(bal.get("total", {}).get("USDT", 0))
        active_positions = [p for p in positions_raw
                          if float(p.get("contracts", 0) or 0) > 0]

        total_exposure = sum(
            float(p.get("notional", 0) or 0) for p in active_positions
        )
        exposure_pct = (total_exposure / total_equity * 100) if total_equity > 0 else 0

        alerts = []

        # Check exposure
        if exposure_pct > 80:
            alerts.append({"level": "critical", "message": f"High exposure: {exposure_pct:.1f}%"})
        elif exposure_pct > 50:
            alerts.append({"level": "warning", "message": f"Moderate exposure: {exposure_pct:.1f}%"})

        risk_level = "critical" if len(alerts) > 0 and any(
            a["level"] == "critical" for a in alerts
        ) else "moderate" if alerts else "low"

        _out({
            "status": "healthy" if risk_level == "low" else "attention",
            "risk_level": risk_level,
            "total_equity": round(total_equity, 2),
            "total_exposure": round(total_exposure, 2),
            "exposure_pct": round(exposure_pct, 1),
            "positions": len(active_positions),
            "alerts": alerts,
            "timestamp": _now_iso(), "demo": False,
        })
    except Exception as e:
        _err(str(e), "RISK_CHECK_FAILED")


@cli.command("set-leverage")
@click.argument("symbol")
@click.argument("leverage", type=int)
def set_leverage(symbol: str, leverage: int):
    """Set leverage for a trading pair."""
    symbol = _normalize_symbol(symbol)

    exchange = _get_exchange()
    if not exchange:
        _out({"symbol": symbol, "leverage": leverage, "success": True,
              "timestamp": _now_iso(), "demo": True})
        return

    try:
        exchange.set_leverage(leverage, symbol)
        _out({"symbol": symbol, "leverage": leverage, "success": True,
              "timestamp": _now_iso(), "demo": False})
    except Exception as e:
        _err(str(e), "SET_LEVERAGE_FAILED")


@cli.command("funding-rates")
@click.option("--symbols", "-s", default=None, help="Comma-separated symbols")
def funding_rates(symbols: str | None):
    """Get funding rates for symbols."""
    default_symbols = [
        "BTC/USDT", "ETH/USDT", "BNB/USDT", "SOL/USDT", "XRP/USDT",
        "ADA/USDT", "DOGE/USDT", "AVAX/USDT", "DOT/USDT", "LINK/USDT",
    ]
    if symbols:
        sym_list = [s.strip().upper() for s in symbols.split(",")]
        sym_list = [s if "/" in s else f"{s}/USDT" for s in sym_list]
    else:
        sym_list = default_symbols

    exchange = _get_exchange()
    if not exchange:
        rates = [{"symbol": s, "rate": round(random.uniform(-0.001, 0.001), 6),
                  "annualized": round(random.uniform(-10, 10), 2),
                  "demo": True} for s in sym_list]
        _out({"rates": rates, "timestamp": _now_iso(), "demo": True})
        return

    try:
        rates = []
        for sym in sym_list:
            try:
                fr = exchange.fetch_funding_rate(sym)
                rate = fr.get("fundingRate", 0)
                rates.append({
                    "symbol": sym,
                    "rate": rate,
                    "annualized": round((rate or 0) * 3 * 365 * 100, 2),
                    "nextFundingTime": fr.get("fundingDatetime"),
                })
            except Exception:
                rates.append({"symbol": sym, "rate": None, "error": "unavailable"})
        _out({"rates": rates, "timestamp": _now_iso(), "demo": False})
    except Exception as e:
        _err(str(e), "FUNDING_RATES_FAILED")


@cli.command("preset")
@click.argument("name")
@click.option("--customize", "-c", default=None, help="Key=value overrides")
def preset_cmd(name: str, customize: str | None):
    """Show or apply a trading preset."""
    from trading_engine.core.presets import get_preset

    try:
        p = get_preset(name)
        if customize:
            changes = p.apply_user_command(customize)
            _out({"preset": p.to_dict(), "changes": changes, "timestamp": _now_iso()})
        else:
            _out({"preset": p.to_dict(), "timestamp": _now_iso()})
    except ValueError as e:
        _err(str(e), "INVALID_PRESET")


# ---------------------------------------------------------------------------
# ZeroClaw Integration Commands
# ---------------------------------------------------------------------------


@cli.command("ingest-sentiment")
@click.argument("symbol")
@click.option("--data", "-d", required=True, help='JSON: {"source": ["text1", ...]}')
def ingest_sentiment_cmd(symbol: str, data: str):
    """Ingest pre-fetched sentiment data from ZeroClaw tools.

    Accepts text data gathered by ZeroClaw's native tools (web_search, web_fetch,
    http_request) and runs it through the sentiment scoring pipeline.

    Sources: twitter, telegram, reddit, news, onchain
    """
    try:
        source_data = json.loads(data)
    except json.JSONDecodeError as e:
        _err(f"Invalid JSON: {e}", "INVALID_JSON")

    if not isinstance(source_data, dict):
        _err("Data must be a JSON object: {source_name: [texts]}", "INVALID_FORMAT")

    symbol = _normalize_symbol(symbol)

    try:
        from trading_engine.social.aggregator import SentimentAggregator

        aggregator = SentimentAggregator()
        result = _run(aggregator.aggregate_from_data(symbol, source_data))
        _out(result)
    except Exception as e:
        _err(str(e), "INGEST_SENTIMENT_FAILED")


# ---------------------------------------------------------------------------
# Symbol Validation
# ---------------------------------------------------------------------------


@cli.command("validate-symbol")
@click.argument("symbol")
def validate_symbol(symbol: str):
    """Validate and normalize a symbol against Binance Futures markets.

    Returns the canonical symbol if valid, or suggestions for close matches.
    """
    symbol = symbol.upper().strip()

    # Normalize: add /USDT if no separator
    if "/" not in symbol:
        symbol = f"{symbol}/USDT"

    exchange = _get_exchange()

    # Known symbols for demo/fallback
    known_symbols = list(DEMO_BASE_PRICES.keys())

    if exchange:
        try:
            exchange.load_markets()
            all_futures = [
                s for s, m in exchange.markets.items()
                if m.get("swap") or m.get("future")
            ]

            # CCXT perpetual futures use "BTC/USDT:USDT" format, but
            # "BTC/USDT" also works for most API calls. Check both.
            perp_symbol = f"{symbol}:{symbol.split('/')[-1]}" if ":" not in symbol else symbol
            is_valid = symbol in all_futures or perp_symbol in all_futures

            if is_valid:
                _out({
                    "valid": True,
                    "symbol": symbol,
                    "normalized": symbol,
                    "exchange": "binance_futures",
                    "timestamp": _now_iso(),
                    "demo": False,
                })
                return

            # Try close matches
            base = symbol.split("/")[0]
            # Show simplified symbols (without :USDT suffix) for readability
            suggestions_raw = [s for s in all_futures if base in s.split("/")[0]][:5]
            suggestions = [s.split(":")[0] for s in suggestions_raw]

            _out({
                "valid": False,
                "symbol": symbol,
                "suggestions": suggestions,
                "exchange": "binance_futures",
                "timestamp": _now_iso(),
                "demo": False,
            })
            return
        except Exception:
            pass

    # Demo/fallback mode
    if symbol in known_symbols:
        _out({
            "valid": True,
            "symbol": symbol,
            "normalized": symbol,
            "exchange": "binance_futures",
            "timestamp": _now_iso(),
            "demo": True,
        })
    else:
        base = symbol.split("/")[0]
        suggestions = [s for s in known_symbols if base in s]
        _out({
            "valid": False,
            "symbol": symbol,
            "suggestions": suggestions if suggestions else known_symbols,
            "exchange": "binance_futures",
            "timestamp": _now_iso(),
            "demo": True,
        })


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    cli()
