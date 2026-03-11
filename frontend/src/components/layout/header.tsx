"use client";

import { useAppStore } from "@/store/app-store";
import { useMarketData } from "@/hooks/use-market-data";
import { cn } from "@/lib/utils";
import { Wifi, WifiOff, RefreshCw } from "lucide-react";

const statusColors: Record<string, string> = {
  connected: "text-emerald-400",
  connecting: "text-yellow-400",
  disconnected: "text-gray-500",
  error: "text-red-400",
};

export function Header() {
  const wsStatus = useAppStore((s) => s.wsStatus);
  const { connect, disconnect } = useMarketData();

  return (
    <header className="h-14 bg-gray-950 border-b border-gray-800 flex items-center justify-between px-6">
      <div className="flex items-center gap-4">
        <h2 className="text-sm font-medium text-gray-300">Dashboard</h2>
      </div>

      <div className="flex items-center gap-4">
        <button
          onClick={wsStatus === "connected" ? disconnect : connect}
          className={cn(
            "flex items-center gap-2 px-3 py-1.5 rounded-md text-xs font-medium border transition-colors",
            wsStatus === "connected"
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20"
              : "border-gray-700 bg-gray-800 text-gray-400 hover:bg-gray-700"
          )}
        >
          {wsStatus === "connecting" ? (
            <RefreshCw className="h-3.5 w-3.5 animate-spin" />
          ) : wsStatus === "connected" ? (
            <Wifi className="h-3.5 w-3.5" />
          ) : (
            <WifiOff className="h-3.5 w-3.5" />
          )}
          <span className={statusColors[wsStatus]}>
            {wsStatus.charAt(0).toUpperCase() + wsStatus.slice(1)}
          </span>
        </button>
      </div>
    </header>
  );
}
