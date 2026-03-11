"use client";

import { AppLayout } from "@/components/layout/app-layout";
import { PortfolioSummary } from "@/components/portfolio/portfolio-summary";
import { PositionsTable } from "@/components/portfolio/positions-table";
import { PnLChart } from "@/components/charts/pnl-chart";
import { TradeHistoryWidget } from "@/components/dashboard/trade-history-widget";

export default function PortfolioPage() {
  return (
    <AppLayout>
      <PortfolioSummary />
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <PnLChart />
        <TradeHistoryWidget />
      </div>
      <PositionsTable />
    </AppLayout>
  );
}
