"use client";

import { Activity, TrendingUp, Shield, Bell, BarChart3 } from "lucide-react";
import type { AgentAction } from "@/types";

interface AgentActivityFeedProps {
  actions: AgentAction[];
}

const typeIcons: Record<string, typeof Activity> = {
  trade: TrendingUp,
  signal: BarChart3,
  risk_check: Shield,
  alert: Bell,
  analysis: BarChart3,
  sentiment: Activity,
  order: TrendingUp,
};

const typeColors: Record<string, string> = {
  trade: "text-emerald-400",
  signal: "text-blue-400",
  risk_check: "text-yellow-400",
  alert: "text-red-400",
  analysis: "text-purple-400",
  sentiment: "text-cyan-400",
  order: "text-emerald-400",
};

export function AgentActivityFeed({ actions }: AgentActivityFeedProps) {
  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
      <div className="flex items-center gap-3 mb-4">
        <Activity className="h-5 w-5 text-blue-400" />
        <h3 className="text-lg font-semibold text-white">Activity Feed</h3>
        <span className="text-xs text-gray-500 bg-gray-800 px-2 py-0.5 rounded-full">
          {actions.length} actions
        </span>
      </div>

      {actions.length === 0 ? (
        <div className="text-center py-8">
          <Activity className="h-8 w-8 text-gray-700 mx-auto mb-2" />
          <p className="text-sm text-gray-500">No agent activity yet</p>
          <p className="text-xs text-gray-600 mt-1">
            Activity will appear here when ZeroClaw starts trading
          </p>
        </div>
      ) : (
        <div className="space-y-3 max-h-96 overflow-y-auto">
          {actions.map((action) => {
            const Icon = typeIcons[action.type] ?? Activity;
            const color = typeColors[action.type] ?? "text-gray-400";

            return (
              <div
                key={action.actionId}
                className="flex items-start gap-3 p-3 bg-gray-800/50 rounded-lg"
              >
                <Icon className={`h-4 w-4 mt-0.5 ${color}`} />
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-white truncate">{action.summary}</p>
                  {action.symbol && (
                    <span className="text-xs text-gray-400">{action.symbol}</span>
                  )}
                </div>
                <div className="text-right flex-shrink-0">
                  <span className={`text-xs ${
                    action.result === "success" ? "text-emerald-400" :
                    action.result === "error" ? "text-red-400" :
                    "text-gray-500"
                  }`}>
                    {action.result ?? ""}
                  </span>
                  <p className="text-xs text-gray-600 mt-0.5">
                    {new Date(action.timestamp).toLocaleTimeString()}
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
