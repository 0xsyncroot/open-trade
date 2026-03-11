"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import { useAppStore } from "@/store/app-store";
import { apiClient, ApiRequestError } from "@/lib/api-client";
import type { OrderSide, OrderType } from "@/types";

export function OrderForm() {
  const selectedSymbol = useAppStore((s) => s.selectedSymbol);
  const [side, setSide] = useState<OrderSide>("buy");
  const [orderType, setOrderType] = useState<OrderType>("limit");
  const [price, setPrice] = useState("");
  const [amount, setAmount] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(false);
    setSubmitting(true);

    try {
      await apiClient.createOrder({
        symbol: selectedSymbol,
        side,
        type: orderType,
        quantity: parseFloat(amount),
        ...(orderType !== "market" && price ? { price: parseFloat(price) } : {}),
      });
      setSuccess(true);
      setPrice("");
      setAmount("");
      setTimeout(() => setSuccess(false), 3000);
    } catch (err) {
      if (err instanceof ApiRequestError) {
        setError(err.detail);
      } else {
        setError("Failed to place order");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
      <h3 className="text-sm font-medium text-white mb-3">Place Order</h3>

      {/* Buy/Sell toggle */}
      <div className="flex gap-1 mb-4 bg-gray-800 rounded-lg p-1">
        <button
          onClick={() => setSide("buy")}
          className={cn(
            "flex-1 py-2 rounded-md text-sm font-medium transition-colors",
            side === "buy" ? "bg-emerald-500 text-white" : "text-gray-400 hover:text-white"
          )}
        >
          Buy
        </button>
        <button
          onClick={() => setSide("sell")}
          className={cn(
            "flex-1 py-2 rounded-md text-sm font-medium transition-colors",
            side === "sell" ? "bg-red-500 text-white" : "text-gray-400 hover:text-white"
          )}
        >
          Sell
        </button>
      </div>

      {/* Order type */}
      <div className="flex gap-2 mb-4">
        {(["market", "limit", "stop_limit"] as OrderType[]).map((t) => (
          <button
            key={t}
            onClick={() => setOrderType(t)}
            className={cn(
              "px-3 py-1.5 rounded-md text-xs font-medium transition-colors",
              orderType === t ? "bg-gray-700 text-white" : "text-gray-500 hover:text-gray-300"
            )}
          >
            {t.replace("_", " ").replace(/\b\w/g, (c) => c.toUpperCase())}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="space-y-3">
        {orderType !== "market" && (
          <div>
            <label className="text-xs text-gray-500 mb-1 block">Price (USDT)</label>
            <input
              type="number"
              value={price}
              onChange={(e) => setPrice(e.target.value)}
              placeholder="0.00"
              step="any"
              className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-emerald-500"
            />
          </div>
        )}

        <div>
          <label className="text-xs text-gray-500 mb-1 block">Amount</label>
          <input
            type="number"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="0.00"
            step="any"
            className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-emerald-500"
          />
        </div>

        <div className="flex gap-1">
          {["25%", "50%", "75%", "100%"].map((pct) => (
            <button
              key={pct}
              type="button"
              className="flex-1 py-1 text-xs text-gray-500 bg-gray-800 rounded hover:bg-gray-700 hover:text-gray-300 transition-colors"
            >
              {pct}
            </button>
          ))}
        </div>

        {error && (
          <div className="text-xs text-red-400 bg-red-500/10 px-3 py-2 rounded-lg">{error}</div>
        )}
        {success && (
          <div className="text-xs text-emerald-400 bg-emerald-500/10 px-3 py-2 rounded-lg">Order placed successfully</div>
        )}

        <button
          type="submit"
          disabled={submitting || !amount}
          className={cn(
            "w-full py-2.5 rounded-lg text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed",
            side === "buy"
              ? "bg-emerald-500 hover:bg-emerald-600 text-white"
              : "bg-red-500 hover:bg-red-600 text-white"
          )}
        >
          {submitting ? "Placing..." : `${side === "buy" ? "Buy" : "Sell"} ${selectedSymbol.split("/")[0]}`}
        </button>
      </form>
    </div>
  );
}
