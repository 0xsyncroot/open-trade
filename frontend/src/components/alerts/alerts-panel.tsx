"use client";

import { useAppStore } from "@/store/app-store";
import { cn, formatCurrency } from "@/lib/utils";
import { Bell, X, TrendingUp, TrendingDown, BarChart3, DollarSign } from "lucide-react";
const conditionIcons: Record<string, typeof TrendingUp> = {
  price_above: TrendingUp,
  price_below: TrendingDown,
  pnl_above: DollarSign,
  pnl_below: DollarSign,
  volume_spike: BarChart3,
};

const conditionLabels: Record<string, string> = {
  price_above: "Price Above",
  price_below: "Price Below",
  pnl_above: "P&L Above",
  pnl_below: "P&L Below",
  volume_spike: "Volume Spike",
};

export function AlertsPanel() {
  const alerts = useAppStore((s) => s.alerts);
  const removeAlert = useAppStore((s) => s.removeAlert);

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-medium text-white">Alerts</h3>
        <Bell className="h-4 w-4 text-gray-500" />
      </div>
      <div className="space-y-2">
        {alerts.map((alert) => {
          const Icon = conditionIcons[alert.condition];
          return (
            <div
              key={alert.id}
              className="flex items-center justify-between p-3 bg-gray-800/50 rounded-lg"
            >
              <div className="flex items-center gap-3">
                <div className="p-1.5 rounded-md bg-gray-700">
                  <Icon className="h-3.5 w-3.5 text-gray-400" />
                </div>
                <div>
                  <div className="text-sm text-white">{alert.name}</div>
                  <div className="text-xs text-gray-500 mt-0.5">
                    {alert.symbol} &middot; {conditionLabels[alert.condition]}{" "}
                    {formatCurrency(alert.value)}
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span
                  className={cn(
                    "px-2 py-0.5 rounded text-xs font-medium",
                    alert.status === "active"
                      ? "bg-emerald-500/10 text-emerald-400"
                      : alert.status === "triggered"
                      ? "bg-yellow-500/10 text-yellow-400"
                      : "bg-gray-500/10 text-gray-400"
                  )}
                >
                  {alert.status}
                </span>
                <button
                  onClick={() => removeAlert(alert.id)}
                  className="p-1 rounded hover:bg-gray-700 transition-colors"
                >
                  <X className="h-3.5 w-3.5 text-gray-500 hover:text-red-400" />
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
