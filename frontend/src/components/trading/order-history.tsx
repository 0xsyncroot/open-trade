"use client";

import { useAppStore } from "@/store/app-store";
import { formatCurrency, formatTimestamp, cn } from "@/lib/utils";
import { LoadingCard, ErrorCard } from "@/components/layout/loading";

export function OrderHistory() {
  const orders = useAppStore((s) => s.orders);
  const { loading, error } = useAppStore((s) => s.ordersState);

  const statusStyles: Record<string, string> = {
    open: "bg-blue-500/10 text-blue-400",
    filled: "bg-emerald-500/10 text-emerald-400",
    cancelled: "bg-gray-500/10 text-gray-400",
    pending: "bg-yellow-500/10 text-yellow-400",
    partially_filled: "bg-indigo-500/10 text-indigo-400",
    rejected: "bg-red-500/10 text-red-400",
  };

  if (loading && orders.length === 0) return <LoadingCard message="Loading orders..." />;
  if (error && orders.length === 0) return <ErrorCard message={error} />;

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
      <h3 className="text-sm font-medium text-white mb-3">Orders</h3>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-xs text-gray-500 border-b border-gray-800">
              <th className="text-left py-2 font-medium">Time</th>
              <th className="text-left py-2 font-medium">Symbol</th>
              <th className="text-left py-2 font-medium">Side</th>
              <th className="text-left py-2 font-medium">Type</th>
              <th className="text-right py-2 font-medium">Price</th>
              <th className="text-right py-2 font-medium">Qty</th>
              <th className="text-right py-2 font-medium">Filled</th>
              <th className="text-left py-2 font-medium">Status</th>
            </tr>
          </thead>
          <tbody>
            {orders.map((order) => (
              <tr key={order.orderId} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                <td className="py-2.5 text-gray-400">{formatTimestamp(order.createdAt)}</td>
                <td className="py-2.5 text-white font-medium">{order.symbol}</td>
                <td className="py-2.5">
                  <span
                    className={cn(
                      "text-xs font-medium",
                      order.side === "buy" ? "text-emerald-400" : "text-red-400"
                    )}
                  >
                    {order.side.toUpperCase()}
                  </span>
                </td>
                <td className="py-2.5 text-gray-400 capitalize">{order.type.replace("_", " ")}</td>
                <td className="py-2.5 text-right text-gray-300">
                  {order.price != null ? formatCurrency(order.price) : "-"}
                </td>
                <td className="py-2.5 text-right text-gray-300">{order.quantity}</td>
                <td className="py-2.5 text-right text-gray-300">{order.filledQuantity}</td>
                <td className="py-2.5">
                  <span
                    className={cn(
                      "px-2 py-0.5 rounded text-xs font-medium",
                      statusStyles[order.status] || statusStyles.pending
                    )}
                  >
                    {order.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
