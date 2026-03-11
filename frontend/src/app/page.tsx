"use client";

import { AppLayout } from "@/components/layout/app-layout";
import { ErrorBoundary } from "@/components/layout/error-boundary";
import { TickerBar } from "@/components/dashboard/ticker-bar";
import { PortfolioSummary } from "@/components/portfolio/portfolio-summary";
import { CandlestickChart } from "@/components/charts/candlestick-chart";
import { PnLChart } from "@/components/charts/pnl-chart";
import { PositionsTable } from "@/components/portfolio/positions-table";
import { StrategiesWidget } from "@/components/dashboard/strategies-widget";
import { AlertsPanel } from "@/components/alerts/alerts-panel";
import { TradeHistoryWidget } from "@/components/dashboard/trade-history-widget";

export default function DashboardPage() {
  return (
    <AppLayout>
      <ErrorBoundary>
        <TickerBar />
      </ErrorBoundary>

      <ErrorBoundary>
        <PortfolioSummary />
      </ErrorBoundary>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2">
          <ErrorBoundary>
            <CandlestickChart />
          </ErrorBoundary>
        </div>
        <div>
          <ErrorBoundary>
            <PnLChart />
          </ErrorBoundary>
        </div>
      </div>

      <ErrorBoundary>
        <PositionsTable />
      </ErrorBoundary>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <ErrorBoundary>
          <TradeHistoryWidget />
        </ErrorBoundary>
        <ErrorBoundary>
          <StrategiesWidget />
        </ErrorBoundary>
        <ErrorBoundary>
          <AlertsPanel />
        </ErrorBoundary>
      </div>
    </AppLayout>
  );
}
