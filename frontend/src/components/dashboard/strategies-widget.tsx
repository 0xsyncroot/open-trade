"use client";

import { useAppStore } from "@/store/app-store";
import { cn } from "@/lib/utils";
import { Play, Pause, Bot } from "lucide-react";

const statusColors: Record<string, string> = {
  active: "text-emerald-400 bg-emerald-500/10",
  inactive: "text-gray-400 bg-gray-500/10",
  paused: "text-yellow-400 bg-yellow-500/10",
  stopped: "text-gray-400 bg-gray-500/10",
  error: "text-red-400 bg-red-500/10",
};

export function StrategiesWidget() {
  const strategies = useAppStore((s) => s.strategies);
  const toggleStrategy = useAppStore((s) => s.toggleStrategy);

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-medium text-white">Active Strategies</h3>
        <Bot className="h-4 w-4 text-gray-500" />
      </div>
      <div className="space-y-2">
        {strategies.map((strat) => (
          <div
            key={strat.strategyId}
            className="flex items-center justify-between p-3 bg-gray-800/50 rounded-lg"
          >
            <div>
              <div className="text-sm text-white font-medium">{strat.name}</div>
              <div className="text-xs text-gray-500 mt-0.5">
                {strat.symbols.join(", ")}
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span
                className={cn(
                  "px-2 py-0.5 rounded text-xs font-medium",
                  statusColors[strat.status]
                )}
              >
                {strat.status}
              </span>
              <button
                onClick={() => toggleStrategy(strat.strategyId)}
                className="p-1.5 rounded-md bg-gray-700 hover:bg-gray-600 transition-colors"
              >
                {strat.status === "active" ? (
                  <Pause className="h-3.5 w-3.5 text-yellow-400" />
                ) : (
                  <Play className="h-3.5 w-3.5 text-emerald-400" />
                )}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
