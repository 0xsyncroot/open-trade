"use client";

import { useAppStore } from "@/store/app-store";
import { formatCurrency, formatPercent, cn } from "@/lib/utils";

export function PositionsTable() {
  const assets = useAppStore((s) => s.portfolio.assets);

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
      <h3 className="text-sm font-medium text-white mb-3">Portfolio Assets</h3>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-xs text-gray-500 border-b border-gray-800">
              <th className="text-left py-2 font-medium">Asset</th>
              <th className="text-right py-2 font-medium">Balance</th>
              <th className="text-right py-2 font-medium">Value</th>
              <th className="text-right py-2 font-medium">Entry</th>
              <th className="text-right py-2 font-medium">Current</th>
              <th className="text-right py-2 font-medium">P&L</th>
              <th className="text-right py-2 font-medium">Allocation</th>
            </tr>
          </thead>
          <tbody>
            {assets.map((asset) => (
              <tr key={asset.asset} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                <td className="py-3 text-white font-medium">{asset.asset}</td>
                <td className="py-3 text-right text-gray-300">{asset.balance}</td>
                <td className="py-3 text-right text-gray-300">{formatCurrency(asset.valueUsd)}</td>
                <td className="py-3 text-right text-gray-300">
                  {asset.avgEntryPrice != null ? formatCurrency(asset.avgEntryPrice) : "-"}
                </td>
                <td className="py-3 text-right text-gray-300">
                  {asset.currentPrice != null ? formatCurrency(asset.currentPrice) : "-"}
                </td>
                <td
                  className={cn(
                    "py-3 text-right font-medium",
                    asset.pnlUsd != null && asset.pnlUsd >= 0 ? "text-emerald-400" : "text-red-400"
                  )}
                >
                  {asset.pnlUsd != null ? (
                    <>
                      {formatCurrency(asset.pnlUsd)}{" "}
                      <span className="text-xs">({formatPercent(asset.pnlPct ?? 0)})</span>
                    </>
                  ) : (
                    "-"
                  )}
                </td>
                <td className="py-3 text-right text-gray-400">{asset.allocation.toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
