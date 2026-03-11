"use client";

import { useAppStore } from "@/store/app-store";
import { formatCurrency, formatPercent, formatCompactNumber, cn } from "@/lib/utils";
import { LoadingSpinner } from "@/components/layout/loading";

export function TickerBar() {
  const tickers = useAppStore((s) => s.tickers);
  const selectedSymbol = useAppStore((s) => s.selectedSymbol);
  const setSelectedSymbol = useAppStore((s) => s.setSelectedSymbol);
  const { loading } = useAppStore((s) => s.tickersState);

  if (loading && tickers.length === 0) {
    return (
      <div className="flex items-center justify-center py-4">
        <LoadingSpinner size="sm" />
      </div>
    );
  }

  return (
    <div className="flex gap-3 overflow-x-auto pb-1">
      {tickers.map((ticker) => (
        <button
          key={ticker.symbol}
          onClick={() => setSelectedSymbol(ticker.symbol)}
          className={cn(
            "flex-shrink-0 bg-gray-900 rounded-xl border p-4 min-w-[200px] text-left transition-colors",
            selectedSymbol === ticker.symbol
              ? "border-emerald-500/50 bg-emerald-500/5"
              : "border-gray-800 hover:border-gray-700"
          )}
        >
          <div className="text-xs text-gray-500 mb-1">{ticker.symbol}</div>
          <div className="text-lg font-semibold text-white">
            {formatCurrency(ticker.lastPrice)}
          </div>
          <div className="flex items-center justify-between mt-1">
            <span
              className={cn(
                "text-xs font-medium",
                ticker.priceChangePct >= 0 ? "text-emerald-400" : "text-red-400"
              )}
            >
              {formatPercent(ticker.priceChangePct)}
            </span>
            <span className="text-xs text-gray-500">
              Vol {formatCompactNumber(ticker.quoteVolume24h)}
            </span>
          </div>
        </button>
      ))}
    </div>
  );
}
