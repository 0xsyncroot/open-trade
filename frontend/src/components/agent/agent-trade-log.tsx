"use client";

import { ArrowUpRight, ArrowDownRight } from "lucide-react";
import type { AgentTradeLog } from "@/types";

interface AgentTradeLogTableProps {
  trades: AgentTradeLog[];
}

export function AgentTradeLogTable({ trades }: AgentTradeLogTableProps) {
  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
      <h3 className="text-lg font-semibold text-white mb-4">Agent Trades</h3>

      {trades.length === 0 ? (
        <div className="text-center py-8">
          <p className="text-sm text-gray-500">No agent trades yet</p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-xs text-gray-500 border-b border-gray-800">
                <th className="text-left py-2 pr-4">Time</th>
                <th className="text-left py-2 pr-4">Symbol</th>
                <th className="text-left py-2 pr-4">Direction</th>
                <th className="text-right py-2 pr-4">Leverage</th>
                <th className="text-right py-2 pr-4">Signal</th>
                <th className="text-right py-2 pr-4">Entry</th>
                <th className="text-right py-2 pr-4">P&L</th>
                <th className="text-left py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {trades.map((trade) => (
                <tr key={trade.tradeId} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                  <td className="py-2.5 pr-4 text-gray-400">
                    {new Date(trade.timestamp).toLocaleString(undefined, {
                      month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
                    })}
                  </td>
                  <td className="py-2.5 pr-4 text-white font-medium">{trade.symbol}</td>
                  <td className="py-2.5 pr-4">
                    <span className={`flex items-center gap-1 ${
                      trade.direction === "LONG" ? "text-emerald-400" : "text-red-400"
                    }`}>
                      {trade.direction === "LONG"
                        ? <ArrowUpRight className="h-3.5 w-3.5" />
                        : <ArrowDownRight className="h-3.5 w-3.5" />
                      }
                      {trade.direction}
                    </span>
                  </td>
                  <td className="py-2.5 pr-4 text-right text-gray-300">{trade.leverage}x</td>
                  <td className="py-2.5 pr-4 text-right">
                    <span className={`${
                      trade.signalStrength >= 0.7 ? "text-emerald-400" :
                      trade.signalStrength >= 0.5 ? "text-yellow-400" :
                      "text-gray-400"
                    }`}>
                      {(trade.signalStrength * 100).toFixed(0)}%
                    </span>
                  </td>
                  <td className="py-2.5 pr-4 text-right text-gray-300">
                    ${trade.entryPrice.toLocaleString()}
                  </td>
                  <td className="py-2.5 pr-4 text-right">
                    {trade.pnl !== undefined ? (
                      <span className={trade.pnl >= 0 ? "text-emerald-400" : "text-red-400"}>
                        {trade.pnl >= 0 ? "+" : ""}${trade.pnl.toFixed(2)}
                      </span>
                    ) : (
                      <span className="text-gray-500">-</span>
                    )}
                  </td>
                  <td className="py-2.5">
                    <span className={`text-xs px-2 py-0.5 rounded-full ${
                      trade.status === "open" ? "bg-blue-500/10 text-blue-400" :
                      trade.status === "closed" ? "bg-gray-700 text-gray-400" :
                      "bg-red-500/10 text-red-400"
                    }`}>
                      {trade.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
