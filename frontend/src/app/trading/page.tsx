"use client";

import { AppLayout } from "@/components/layout/app-layout";
import { ErrorBoundary } from "@/components/layout/error-boundary";
import { TickerBar } from "@/components/dashboard/ticker-bar";
import { CandlestickChart } from "@/components/charts/candlestick-chart";
import { OrderBookView } from "@/components/trading/order-book";
import { OrderForm } from "@/components/trading/order-form";
import { OrderHistory } from "@/components/trading/order-history";

export default function TradingPage() {
  return (
    <AppLayout>
      <ErrorBoundary>
        <TickerBar />
      </ErrorBoundary>

      <div className="grid grid-cols-1 xl:grid-cols-4 gap-6">
        <div className="xl:col-span-2">
          <ErrorBoundary>
            <CandlestickChart />
          </ErrorBoundary>
        </div>
        <div>
          <ErrorBoundary>
            <OrderBookView />
          </ErrorBoundary>
        </div>
        <div>
          <ErrorBoundary>
            <OrderForm />
          </ErrorBoundary>
        </div>
      </div>

      <ErrorBoundary>
        <OrderHistory />
      </ErrorBoundary>
    </AppLayout>
  );
}
