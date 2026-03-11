"use client";

import { AppLayout } from "@/components/layout/app-layout";
import { ErrorBoundary } from "@/components/layout/error-boundary";
import { PnLChart } from "@/components/charts/pnl-chart";
import { useAppStore } from "@/store/app-store";
import { formatCurrency, formatTimestamp, cn } from "@/lib/utils";
import { LoadingCard } from "@/components/layout/loading";

export default function PnLPage() {
  const trades = useAppStore((s) => s.trades);
  const portfolio = useAppStore((s) => s.portfolio);
  const { loading } = useAppStore((s) => s.tradesState);

  const totalFees = trades.reduce((sum, t) => sum + t.fee, 0);

  return (
    <AppLayout>
      {/* P&L Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
          <div className="text-xs text-gray-500 mb-1">Total P&L</div>
          <div className={cn("text-xl font-semibold", portfolio.totalPnlUsd >= 0 ? "text-emerald-400" : "text-red-400")}>
            {formatCurrency(portfolio.totalPnlUsd)}
          </div>
        </div>
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
          <div className="text-xs text-gray-500 mb-1">P&L %</div>
          <div className={cn("text-xl font-semibold", portfolio.totalPnlPct >= 0 ? "text-emerald-400" : "text-red-400")}>
            {portfolio.totalPnlPct >= 0 ? "+" : ""}{portfolio.totalPnlPct.toFixed(2)}%
          </div>
        </div>
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
          <div className="text-xs text-gray-500 mb-1">Total Fees</div>
          <div className="text-xl font-semibold text-gray-300">
            {formatCurrency(totalFees)}
          </div>
        </div>
      </div>

      <ErrorBoundary>
        <PnLChart />
      </ErrorBoundary>

      {/* Trade History */}
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
        <h3 className="text-sm font-medium text-white mb-3">Trade History</h3>
        {loading && trades.length === 0 ? (
          <LoadingCard message="Loading trades..." />
        ) : trades.length === 0 ? (
          <div className="text-center py-8 text-sm text-gray-500">No trades yet</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-xs text-gray-500 border-b border-gray-800">
                  <th className="text-left py-2 font-medium">Time</th>
                  <th className="text-left py-2 font-medium">Symbol</th>
                  <th className="text-left py-2 font-medium">Side</th>
                  <th className="text-right py-2 font-medium">Price</th>
                  <th className="text-right py-2 font-medium">Qty</th>
                  <th className="text-right py-2 font-medium">Volume</th>
                  <th className="text-right py-2 font-medium">Fee</th>
                </tr>
              </thead>
              <tbody>
                {trades.map((trade) => (
                  <tr key={trade.tradeId} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                    <td className="py-2.5 text-gray-400">{formatTimestamp(trade.executedAt)}</td>
                    <td className="py-2.5 text-white font-medium">{trade.symbol}</td>
                    <td className="py-2.5">
                      <span className={cn("text-xs font-medium", trade.side === "buy" ? "text-emerald-400" : "text-red-400")}>
                        {trade.side.toUpperCase()}
                      </span>
                    </td>
                    <td className="py-2.5 text-right text-gray-300">{formatCurrency(trade.price)}</td>
                    <td className="py-2.5 text-right text-gray-300">{trade.quantity}</td>
                    <td className="py-2.5 text-right text-gray-300">{formatCurrency(trade.quoteVolume)}</td>
                    <td className="py-2.5 text-right text-gray-500">{formatCurrency(trade.fee)} {trade.feeCurrency}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </AppLayout>
  );
}
