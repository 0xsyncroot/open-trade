"use client";

import { AppLayout } from "@/components/layout/app-layout";
import { ErrorBoundary } from "@/components/layout/error-boundary";
import { useAppStore } from "@/store/app-store";
import { cn } from "@/lib/utils";
import { Play, Pause, Settings, Bot } from "lucide-react";
import { LoadingCard } from "@/components/layout/loading";

const statusColors: Record<string, string> = {
  active: "text-emerald-400 bg-emerald-500/10",
  inactive: "text-gray-400 bg-gray-500/10",
  paused: "text-yellow-400 bg-yellow-500/10",
  stopped: "text-gray-400 bg-gray-500/10",
  error: "text-red-400 bg-red-500/10",
};

export default function StrategiesPage() {
  const strategies = useAppStore((s) => s.strategies);
  const toggleStrategy = useAppStore((s) => s.toggleStrategy);
  const { loading } = useAppStore((s) => s.strategiesState);

  return (
    <AppLayout>
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-white">Strategy Management</h2>
        <button className="px-4 py-2 bg-emerald-500 hover:bg-emerald-600 text-white text-sm font-medium rounded-lg transition-colors">
          + New Strategy
        </button>
      </div>

      {loading && strategies.length === 0 ? (
        <LoadingCard message="Loading strategies..." />
      ) : strategies.length === 0 ? (
        <div className="text-center py-12 text-sm text-gray-500">
          No strategies configured. Create one to get started.
        </div>
      ) : (
        <ErrorBoundary>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {strategies.map((strat) => (
              <div key={strat.strategyId} className="bg-gray-900 rounded-xl border border-gray-800 p-5">
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <Bot className="h-5 w-5 text-gray-500" />
                    <h3 className="text-sm font-medium text-white">{strat.name}</h3>
                  </div>
                  <span className={cn("px-2 py-0.5 rounded text-xs font-medium", statusColors[strat.status])}>
                    {strat.status}
                  </span>
                </div>

                <div className="space-y-2 mb-4">
                  <div className="flex justify-between text-xs">
                    <span className="text-gray-500">Symbols</span>
                    <span className="text-gray-300">{strat.symbols.join(", ")}</span>
                  </div>
                  {Object.entries(strat.parameters).map(([key, value]) => (
                    <div key={key} className="flex justify-between text-xs">
                      <span className="text-gray-500">{key}</span>
                      <span className="text-gray-300">{String(value)}</span>
                    </div>
                  ))}
                </div>

                <div className="flex gap-2">
                  <button
                    onClick={() => toggleStrategy(strat.strategyId)}
                    className={cn(
                      "flex-1 flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-medium transition-colors",
                      strat.status === "active"
                        ? "bg-yellow-500/10 text-yellow-400 hover:bg-yellow-500/20"
                        : "bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20"
                    )}
                  >
                    {strat.status === "active" ? (
                      <><Pause className="h-3.5 w-3.5" /> Pause</>
                    ) : (
                      <><Play className="h-3.5 w-3.5" /> Start</>
                    )}
                  </button>
                  <button className="px-3 py-2 rounded-lg bg-gray-800 text-gray-400 hover:text-white hover:bg-gray-700 transition-colors">
                    <Settings className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </ErrorBoundary>
      )}
    </AppLayout>
  );
}
