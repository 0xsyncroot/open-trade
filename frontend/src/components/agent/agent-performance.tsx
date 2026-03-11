"use client";

import { Trophy, TrendingUp, TrendingDown, BarChart3 } from "lucide-react";
import type { AgentPerformance } from "@/types";

interface AgentPerformanceCardProps {
  performance: AgentPerformance | null;
}

export function AgentPerformanceCard({ performance }: AgentPerformanceCardProps) {
  const p = performance ?? {
    totalTrades: 0,
    winRate: 0,
    avgWinLoss: 0,
    totalPnl: 0,
    sharpeRatio: 0,
    maxDrawdown: 0,
    periodDays: 0,
  };

  const metrics = [
    {
      label: "Total Trades",
      value: p.totalTrades.toString(),
      icon: BarChart3,
      color: "text-blue-400",
    },
    {
      label: "Win Rate",
      value: `${p.winRate.toFixed(1)}%`,
      icon: Trophy,
      color: p.winRate >= 50 ? "text-emerald-400" : "text-red-400",
    },
    {
      label: "Total P&L",
      value: `${p.totalPnl >= 0 ? "+" : ""}$${p.totalPnl.toFixed(2)}`,
      icon: p.totalPnl >= 0 ? TrendingUp : TrendingDown,
      color: p.totalPnl >= 0 ? "text-emerald-400" : "text-red-400",
    },
    {
      label: "Avg Win/Loss",
      value: p.avgWinLoss > 0 ? `${p.avgWinLoss.toFixed(2)}x` : "-",
      icon: BarChart3,
      color: p.avgWinLoss >= 1.5 ? "text-emerald-400" : p.avgWinLoss > 0 ? "text-yellow-400" : "text-gray-400",
    },
    {
      label: "Sharpe Ratio",
      value: p.sharpeRatio > 0 ? p.sharpeRatio.toFixed(2) : "-",
      icon: BarChart3,
      color: p.sharpeRatio >= 1 ? "text-emerald-400" : "text-gray-400",
    },
    {
      label: "Max Drawdown",
      value: p.maxDrawdown > 0 ? `${p.maxDrawdown.toFixed(1)}%` : "-",
      icon: TrendingDown,
      color: p.maxDrawdown > 5 ? "text-red-400" : "text-yellow-400",
    },
  ];

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
      <div className="flex items-center gap-3 mb-4">
        <Trophy className="h-5 w-5 text-yellow-400" />
        <h3 className="text-lg font-semibold text-white">Performance</h3>
        {p.periodDays > 0 && (
          <span className="text-xs text-gray-500">Last {p.periodDays} days</span>
        )}
      </div>

      {p.totalTrades === 0 ? (
        <div className="text-center py-6">
          <p className="text-sm text-gray-500">No performance data yet</p>
          <p className="text-xs text-gray-600 mt-1">
            Metrics will appear after the agent completes trades
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
          {metrics.map((m) => (
            <div key={m.label} className="bg-gray-800/50 rounded-lg p-3">
              <div className="flex items-center gap-2 mb-1">
                <m.icon className={`h-3.5 w-3.5 ${m.color}`} />
                <span className="text-xs text-gray-500">{m.label}</span>
              </div>
              <p className={`text-lg font-semibold ${m.color}`}>{m.value}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
