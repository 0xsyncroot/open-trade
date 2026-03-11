/**
 * WebSocket hook for subscribing to real-time market data channels.
 *
 * Aligned with /root/develop/open-trade/docs/api-spec.md section 10.
 * Connection: ws://localhost:8080/ws?token=<access_token>
 * Channels: ticker:BTCUSDT, kline:BTCUSDT:1m, orderbook:BTCUSDT, trades:BTCUSDT
 */

"use client";

import { useEffect, useRef, useCallback } from "react";
import { useAppStore } from "@/store/app-store";
import { apiClient } from "@/lib/api-client";
import type {
  WSMessage,
  WSTickerData,
  WSKlineData,
  WSOrderBookData,
  WSOrderUpdateData,
  WSPortfolioUpdateData,
  WSAlertData,
} from "@/types";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8080/ws";
const RECONNECT_DELAY_MS = 3000;
const MAX_RECONNECT_ATTEMPTS = 10;
const PING_INTERVAL_MS = 20_000;

/** Convert display symbol "BTC/USDT" to stream symbol "BTCUSDT" */
function toStreamSymbol(symbol: string): string {
  return symbol.replace("/", "");
}

export function useMarketData() {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const pingTimer = useRef<ReturnType<typeof setInterval>>(undefined);
  const reconnectAttempts = useRef(0);
  const subscribedChannels = useRef<Set<string>>(new Set());

  const setWsStatus = useAppStore((s) => s.setWsStatus);
  const updateTicker = useAppStore((s) => s.updateTicker);
  const updateCandle = useAppStore((s) => s.updateCandle);
  const updateOrderBook = useAppStore((s) => s.updateOrderBook);
  const updateOrder = useAppStore((s) => s.updateOrder);
  const updatePortfolioFromWS = useAppStore((s) => s.updatePortfolioFromWS);
  const addWSAlert = useAppStore((s) => s.addWSAlert);

  // ----- Message handler -----
  const handleMessage = useCallback(
    (event: MessageEvent) => {
      let msg: WSMessage;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return;
      }

      switch (msg.type) {
        case "ticker": {
          const d = msg.data as WSTickerData;
          updateTicker(d.symbol, d);
          break;
        }
        case "kline": {
          const d = msg.data as WSKlineData;
          updateCandle(d);
          break;
        }
        case "orderbook": {
          const d = msg.data as WSOrderBookData;
          updateOrderBook(d);
          break;
        }
        case "order_update": {
          const d = msg.data as WSOrderUpdateData;
          updateOrder(d);
          break;
        }
        case "portfolio_update": {
          const d = msg.data as WSPortfolioUpdateData;
          updatePortfolioFromWS(d);
          break;
        }
        case "alert": {
          const d = msg.data as WSAlertData;
          addWSAlert(d);
          break;
        }
        case "pong":
          // heartbeat acknowledged
          break;
        default:
          break;
      }
    },
    [updateTicker, updateCandle, updateOrderBook, updateOrder, updatePortfolioFromWS, addWSAlert]
  );

  // ----- Send helper -----
  const send = useCallback((payload: Record<string, unknown>) => {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(payload));
    }
  }, []);

  // ----- Connect -----
  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    setWsStatus("connecting");

    const token = apiClient.getAccessToken();
    const url = token ? `${WS_URL}?token=${token}` : WS_URL;

    try {
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        setWsStatus("connected");
        reconnectAttempts.current = 0;

        // Re-subscribe to previously subscribed channels
        if (subscribedChannels.current.size > 0) {
          ws.send(
            JSON.stringify({
              type: "subscribe",
              channels: Array.from(subscribedChannels.current),
            })
          );
        }

        // Start ping heartbeat
        clearInterval(pingTimer.current);
        pingTimer.current = setInterval(() => {
          send({ type: "ping" });
        }, PING_INTERVAL_MS);
      };

      ws.onmessage = handleMessage;

      ws.onclose = (event) => {
        setWsStatus("disconnected");
        clearInterval(pingTimer.current);
        wsRef.current = null;

        // 4001 = auth rejected — don't auto-reconnect
        if (event.code === 4001) return;

        if (reconnectAttempts.current < MAX_RECONNECT_ATTEMPTS) {
          const delay = RECONNECT_DELAY_MS * Math.min(reconnectAttempts.current + 1, 5);
          reconnectAttempts.current += 1;
          reconnectTimer.current = setTimeout(connect, delay);
        } else {
          setWsStatus("error");
        }
      };

      ws.onerror = () => {
        setWsStatus("error");
        ws.close();
      };
    } catch {
      setWsStatus("error");
      if (reconnectAttempts.current < MAX_RECONNECT_ATTEMPTS) {
        reconnectAttempts.current += 1;
        reconnectTimer.current = setTimeout(connect, RECONNECT_DELAY_MS);
      }
    }
  }, [setWsStatus, handleMessage, send]);

  // ----- Disconnect -----
  const disconnect = useCallback(() => {
    clearTimeout(reconnectTimer.current);
    clearInterval(pingTimer.current);
    reconnectAttempts.current = MAX_RECONNECT_ATTEMPTS; // prevent auto-reconnect
    wsRef.current?.close();
    wsRef.current = null;
    setWsStatus("disconnected");
  }, [setWsStatus]);

  // ----- Subscribe -----
  const subscribe = useCallback(
    (channels: string[]) => {
      channels.forEach((c) => subscribedChannels.current.add(c));
      send({ type: "subscribe", channels });
    },
    [send]
  );

  // ----- Unsubscribe -----
  const unsubscribe = useCallback(
    (channels: string[]) => {
      channels.forEach((c) => subscribedChannels.current.delete(c));
      send({ type: "unsubscribe", channels });
    },
    [send]
  );

  // ----- Convenience: subscribe to a symbol's market data -----
  const subscribeSymbol = useCallback(
    (symbol: string, interval: string = "1m") => {
      const s = toStreamSymbol(symbol);
      subscribe([
        `ticker:${s}`,
        `kline:${s}:${interval}`,
        `orderbook:${s}`,
        `trades:${s}`,
      ]);
    },
    [subscribe]
  );

  const unsubscribeSymbol = useCallback(
    (symbol: string, interval: string = "1m") => {
      const s = toStreamSymbol(symbol);
      unsubscribe([
        `ticker:${s}`,
        `kline:${s}:${interval}`,
        `orderbook:${s}`,
        `trades:${s}`,
      ]);
    },
    [unsubscribe]
  );

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      clearTimeout(reconnectTimer.current);
      clearInterval(pingTimer.current);
      wsRef.current?.close();
    };
  }, []);

  return {
    connect,
    disconnect,
    subscribe,
    unsubscribe,
    subscribeSymbol,
    unsubscribeSymbol,
  };
}
