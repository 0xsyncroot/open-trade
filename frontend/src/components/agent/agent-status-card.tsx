"use client";

import { Cpu, Play, Pause, Clock, Target } from "lucide-react";
import type { AgentState } from "@/types";

interface AgentStatusCardProps {
  agentState: AgentState | null;
  onCommand?: (action: string) => void;
}

const statusColors: Record<string, string> = {
  active: "bg-emerald-400",
  idle: "bg-yellow-400",
  paused: "bg-orange-400",
  error: "bg-red-400",
};

export function AgentStatusCard({ agentState, onCommand }: AgentStatusCardProps) {
  const status = agentState?.status ?? "idle";
  const preset = agentState?.activePreset ?? "swing";

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <Cpu className="h-5 w-5 text-emerald-400" />
          <h3 className="text-lg font-semibold text-white">ZeroClaw Agent</h3>
        </div>
        <div className="flex items-center gap-2">
          <div className={`h-2.5 w-2.5 rounded-full ${statusColors[status]} ${status === "active" ? "animate-pulse" : ""}`} />
          <span className="text-sm text-gray-400 capitalize">{status}</span>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 mb-4">
        <div>
          <p className="text-xs text-gray-500 mb-1">Active Preset</p>
          <p className="text-sm font-medium text-white capitalize">{preset}</p>
        </div>
        <div>
          <p className="text-xs text-gray-500 mb-1">Open Positions</p>
          <p className="text-sm font-medium text-white">{agentState?.openPositions ?? 0}</p>
        </div>
        <div>
          <p className="text-xs text-gray-500 mb-1">Daily P&L</p>
          <p className={`text-sm font-medium ${(agentState?.dailyPnl ?? 0) >= 0 ? "text-emerald-400" : "text-red-400"}`}>
            {(agentState?.dailyPnl ?? 0) >= 0 ? "+" : ""}${(agentState?.dailyPnl ?? 0).toFixed(2)}
          </p>
        </div>
        <div>
          <p className="text-xs text-gray-500 mb-1">Tracked Symbols</p>
          <p className="text-sm font-medium text-white">{agentState?.trackedSymbols?.length ?? 10}</p>
        </div>
      </div>

      <div className="flex items-center gap-2 text-xs text-gray-500 mb-4">
        <Clock className="h-3.5 w-3.5" />
        <span>
          Last cycle: {agentState?.lastCycleAt
            ? new Date(agentState.lastCycleAt).toLocaleTimeString()
            : "Never"}
        </span>
      </div>

      {onCommand && (
        <div className="flex gap-2">
          {status === "active" ? (
            <button
              onClick={() => onCommand("pause")}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-orange-500/10 text-orange-400 rounded-lg text-sm hover:bg-orange-500/20 transition-colors"
            >
              <Pause className="h-3.5 w-3.5" />
              Pause
            </button>
          ) : (
            <button
              onClick={() => onCommand("resume")}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-500/10 text-emerald-400 rounded-lg text-sm hover:bg-emerald-500/20 transition-colors"
            >
              <Play className="h-3.5 w-3.5" />
              Resume
            </button>
          )}
          <button
            onClick={() => onCommand("emergency_stop")}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-red-500/10 text-red-400 rounded-lg text-sm hover:bg-red-500/20 transition-colors"
          >
            <Target className="h-3.5 w-3.5" />
            Emergency Stop
          </button>
        </div>
      )}
    </div>
  );
}
