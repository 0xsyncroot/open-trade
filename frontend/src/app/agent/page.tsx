"use client";

import { useEffect, useState, useCallback } from "react";
import { AppLayout } from "@/components/layout/app-layout";
import { ErrorBoundary } from "@/components/layout/error-boundary";
import { AgentStatusCard } from "@/components/agent/agent-status-card";
import { AgentActivityFeed } from "@/components/agent/agent-activity-feed";
import { AgentTradeLogTable } from "@/components/agent/agent-trade-log";
import { AgentPerformanceCard } from "@/components/agent/agent-performance";
import { apiClient } from "@/lib/api-client";
import type { AgentState, AgentAction, AgentTradeLog, AgentPerformance } from "@/types";

export default function AgentPage() {
  const [agentState, setAgentState] = useState<AgentState | null>(null);
  const [actions, setActions] = useState<AgentAction[]>([]);
  const [trades, setTrades] = useState<AgentTradeLog[]>([]);
  const [performance, setPerformance] = useState<AgentPerformance | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchData = useCallback(async () => {
    try {
      const [statusRes, actionsRes, tradesRes, perfRes] = await Promise.allSettled([
        apiClient.getAgentStatus(),
        apiClient.getAgentActions({ limit: 50 }),
        apiClient.getAgentTrades({ limit: 50 }),
        apiClient.getAgentPerformance(),
      ]);

      if (statusRes.status === "fulfilled") setAgentState(statusRes.value);
      if (actionsRes.status === "fulfilled") setActions(actionsRes.value.items);
      if (tradesRes.status === "fulfilled") setTrades(tradesRes.value.items);
      if (perfRes.status === "fulfilled") setPerformance(perfRes.value);
    } catch {
      // Silently handle - data will show empty states
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 15000); // Refresh every 15s
    return () => clearInterval(interval);
  }, [fetchData]);

  const handleCommand = async (action: string) => {
    try {
      await apiClient.sendAgentCommand({ action });
      // Refresh status after command
      const status = await apiClient.getAgentStatus();
      setAgentState(status);
    } catch {
      // TODO: Show error toast
    }
  };

  return (
    <AppLayout>
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-white">Agent Dashboard</h2>
        <p className="text-sm text-gray-400 mt-1">
          Monitor and control ZeroClaw autonomous trading agent
        </p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Left column: Status + Performance */}
        <div className="space-y-6">
          <ErrorBoundary>
            <AgentStatusCard
              agentState={agentState}
              onCommand={handleCommand}
            />
          </ErrorBoundary>
          <ErrorBoundary>
            <AgentPerformanceCard performance={performance} />
          </ErrorBoundary>
        </div>

        {/* Right column: Activity + Trades */}
        <div className="xl:col-span-2 space-y-6">
          <ErrorBoundary>
            <AgentActivityFeed actions={actions} />
          </ErrorBoundary>
          <ErrorBoundary>
            <AgentTradeLogTable trades={trades} />
          </ErrorBoundary>
        </div>
      </div>

      {loading && (
        <div className="fixed inset-0 bg-gray-950/50 flex items-center justify-center z-50 pointer-events-none">
          <div className="text-gray-400 text-sm">Loading agent data...</div>
        </div>
      )}
    </AppLayout>
  );
}
