"use client";

import { useAppStore } from "@/store/app-store";
import { formatCurrency, formatPercent, cn } from "@/lib/utils";
import { TrendingUp, TrendingDown, Wallet, PieChart } from "lucide-react";
import { LoadingCard, ErrorCard } from "@/components/layout/loading";

export function PortfolioSummary() {
  const portfolio = useAppStore((s) => s.portfolio);
  const { loading, error } = useAppStore((s) => s.portfolioState);

  if (loading) return <LoadingCard message="Loading portfolio..." />;
  if (error) return <ErrorCard message={error} />;

  const stats = [
    {
      label: "Total Value",
      value: formatCurrency(portfolio.totalValueUsd),
      icon: Wallet,
      color: "text-blue-400",
    },
    {
      label: "Total P&L",
      value: formatCurrency(portfolio.totalPnlUsd),
      sub: formatPercent(portfolio.totalPnlPct),
      icon: portfolio.totalPnlUsd >= 0 ? TrendingUp : TrendingDown,
      color: portfolio.totalPnlUsd >= 0 ? "text-emerald-400" : "text-red-400",
    },
    {
      label: "Assets",
      value: `${portfolio.assets.length} assets`,
      icon: PieChart,
      color: "text-purple-400",
    },
    {
      label: "Last Updated",
      value: new Date(portfolio.lastUpdated).toLocaleTimeString(),
      icon: Wallet,
      color: "text-yellow-400",
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
      {stats.map((stat) => (
        <div
          key={stat.label}
          className="bg-gray-900 rounded-xl border border-gray-800 p-4"
        >
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs text-gray-500">{stat.label}</span>
            <stat.icon className={cn("h-4 w-4", stat.color)} />
          </div>
          <div className="text-lg font-semibold text-white">{stat.value}</div>
          {stat.sub && (
            <div className={cn("text-xs font-medium mt-1", stat.color)}>
              {stat.sub}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
