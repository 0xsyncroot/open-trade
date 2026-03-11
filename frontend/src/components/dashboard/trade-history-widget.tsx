"use client";

import { useAppStore } from "@/store/app-store";
import { formatCurrency, formatTimestamp, cn } from "@/lib/utils";

export function TradeHistoryWidget() {
  const trades = useAppStore((s) => s.trades);

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
      <h3 className="text-sm font-medium text-white mb-3">Recent Trades</h3>
      <div className="space-y-2">
        {trades.slice(0, 5).map((trade) => (
          <div
            key={trade.tradeId}
            className="flex items-center justify-between p-2 rounded-lg hover:bg-gray-800/50"
          >
            <div className="flex items-center gap-3">
              <span
                className={cn(
                  "w-10 text-center px-1.5 py-0.5 rounded text-xs font-medium",
                  trade.side === "buy"
                    ? "bg-emerald-500/10 text-emerald-400"
                    : "bg-red-500/10 text-red-400"
                )}
              >
                {trade.side.toUpperCase()}
              </span>
              <div>
                <div className="text-sm text-white">{trade.symbol}</div>
                <div className="text-xs text-gray-500">
                  {formatTimestamp(trade.executedAt)}
                </div>
              </div>
            </div>
            <div className="text-right">
              <div className="text-sm text-gray-300">
                {trade.quantity} @ {formatCurrency(trade.price)}
              </div>
              <div className="text-xs text-gray-500">
                Fee: {formatCurrency(trade.fee)} {trade.feeCurrency}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
