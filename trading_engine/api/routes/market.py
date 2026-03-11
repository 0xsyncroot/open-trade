"""Market data REST endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from trading_engine.api.dependencies import app_state
from trading_engine.api.schemas import TickerResponse

router = APIRouter(prefix="/v1/market", tags=["market"])


def _build_ticker_response(symbol: str, data: dict) -> TickerResponse:
    """Build a TickerResponse from a raw ticker/cache dict."""
    return TickerResponse(
        symbol=symbol,
        lastPrice=data.get("last", 0),
        priceChange=data.get("change", 0),
        priceChangePct=data.get("percentage", 0),
        high24h=data.get("high", 0),
        low24h=data.get("low", 0),
        volume24h=data.get("baseVolume", 0),
        quoteVolume24h=data.get("quoteVolume", 0),
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/ticker/{symbol}", response_model=TickerResponse)
async def get_ticker(symbol: str):
    """Get current ticker for a symbol."""
    # Try Redis cache first
    if app_state.price_cache:
        cached = await app_state.price_cache.get_ticker(symbol)
        if cached:
            return _build_ticker_response(symbol, cached)

    # Fallback to exchange API
    if app_state.engine:
        exchanges = app_state.engine._exchanges
        for exchange in exchanges.values():
            try:
                ticker = await exchange.get_ticker(symbol)
                return _build_ticker_response(symbol, ticker)
            except Exception:
                continue

    raise HTTPException(503, detail="No exchange or cache available")


@router.get("/tickers")
async def get_all_tickers():
    """Get tickers for all tracked symbols. Returns cached data."""
    # TODO: Return all cached tickers from Redis
    return {"tickers": []}


@router.get("/klines/{symbol}")
async def get_klines(
    symbol: str,
    interval: str = "1h",
    limit: int = Query(200, le=1000),
):
    """Get candlestick data for a symbol."""
    if app_state.engine:
        exchanges = app_state.engine._exchanges
        for exchange in exchanges.values():
            try:
                ohlcv = await exchange.get_ohlcv(symbol, interval, limit)
                klines = [
                    {
                        "openTime": datetime.fromtimestamp(k[0] / 1000, tz=timezone.utc).isoformat(),
                        "open": k[1],
                        "high": k[2],
                        "low": k[3],
                        "close": k[4],
                        "volume": k[5],
                    }
                    for k in ohlcv
                ]
                return {"symbol": symbol, "interval": interval, "klines": klines}
            except Exception:
                continue

    return {"symbol": symbol, "interval": interval, "klines": []}


@router.get("/orderbook/{symbol}")
async def get_orderbook(symbol: str, depth: int = Query(20, le=100)):
    """Get order book snapshot."""
    if app_state.engine:
        exchanges = app_state.engine._exchanges
        for exchange in exchanges.values():
            try:
                ob = await exchange.get_orderbook(symbol, depth)
                bids = ob.get("bids", [])[:depth]
                asks = ob.get("asks", [])[:depth]
                spread = (asks[0][0] - bids[0][0]) if bids and asks else 0
                return {
                    "symbol": symbol,
                    "bids": bids,
                    "asks": asks,
                    "spread": round(spread, 2),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            except Exception:
                continue

    return {"symbol": symbol, "bids": [], "asks": [], "spread": 0}
