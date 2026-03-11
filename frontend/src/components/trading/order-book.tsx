"use client";

import { useAppStore } from "@/store/app-store";
import { formatCurrency, formatNumber } from "@/lib/utils";

export function OrderBookView() {
  const orderBook = useAppStore((s) => s.orderBook);

  const maxQty = Math.max(
    ...orderBook.bids.map((b) => b.quantity),
    ...orderBook.asks.map((a) => a.quantity)
  );

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
      <h3 className="text-sm font-medium text-white mb-3">Order Book</h3>
      <div className="space-y-0.5 text-xs">
        <div className="flex justify-between text-gray-500 pb-1 border-b border-gray-800 mb-1">
          <span>Price</span>
          <span>Qty</span>
        </div>

        {/* Asks (reversed so lowest ask is at bottom) */}
        {[...orderBook.asks].reverse().map((ask, i) => (
          <div key={`ask-${i}`} className="flex justify-between relative py-0.5">
            <div
              className="absolute right-0 top-0 bottom-0 bg-red-500/10"
              style={{ width: `${(ask.quantity / maxQty) * 100}%` }}
            />
            <span className="text-red-400 relative z-10">{formatCurrency(ask.price)}</span>
            <span className="text-gray-400 relative z-10">{formatNumber(ask.quantity, 4)}</span>
          </div>
        ))}

        {/* Spread */}
        <div className="flex justify-center py-1 border-y border-gray-800 my-1">
          <span className="text-gray-500 text-xs">
            Spread: {formatCurrency(orderBook.asks[0].price - orderBook.bids[0].price)}
          </span>
        </div>

        {/* Bids */}
        {orderBook.bids.map((bid, i) => (
          <div key={`bid-${i}`} className="flex justify-between relative py-0.5">
            <div
              className="absolute right-0 top-0 bottom-0 bg-emerald-500/10"
              style={{ width: `${(bid.quantity / maxQty) * 100}%` }}
            />
            <span className="text-emerald-400 relative z-10">{formatCurrency(bid.price)}</span>
            <span className="text-gray-400 relative z-10">{formatNumber(bid.quantity, 4)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
