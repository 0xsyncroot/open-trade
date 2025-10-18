"use client";

import { useState } from "react";
import { NFTItem } from "@/types/opensea";
import { PriceService } from "@/services/price.service";

interface BulkBuyToolbarProps {
  items: NFTItem[];
  walletConfigured: boolean;
  walletBalance: string;
  walletAddress: string;
  ethPrice: number;
  onBulkBuy: (quantity: number) => void;
  disabled?: boolean;
}

export function BulkBuyToolbar({
  items,
  walletConfigured,
  walletBalance,
  walletAddress,
  ethPrice,
  onBulkBuy,
  disabled = false,
}: BulkBuyToolbarProps) {
  const [quantity, setQuantity] = useState(1);

  const listedItems = items.filter((item) => item.bestListing);
  const maxQuantity = Math.min(listedItems.length, 50);

  const totalCost = listedItems
    .slice(0, quantity)
    .reduce((sum, item) => {
      return sum + (item.bestListing?.pricePerItem?.token.unit || 0);
    }, 0);

  const totalCostUSD = totalCost * ethPrice;
  const balanceNum = parseFloat(walletBalance);
  const hasEnoughBalance = balanceNum >= totalCost;

  if (listedItems.length === 0) {
    return null;
  }

  return (
    <div className="sticky top-0 z-40 glass-effect border-b border-[var(--border-color)] shadow-lg">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-2.5">
        <div className="flex items-center justify-between gap-3">
          {/* Wallet Info */}
          {walletConfigured && (
            <div className="flex items-center gap-2">
              <div className="flex items-center gap-2 px-3 py-1.5 bg-[var(--bg-tertiary)] rounded-lg">
                <div className="w-1.5 h-1.5 bg-[var(--success)] rounded-full"></div>
                <p className="text-xs font-mono text-[var(--text-primary)]">
                  {walletAddress.slice(0, 6)}...{walletAddress.slice(-4)}
                </p>
              </div>

              <div className="px-3 py-1.5 bg-[var(--bg-tertiary)] rounded-lg">
                <p className="text-xs font-bold text-white">
                  {parseFloat(walletBalance).toFixed(4)} Ξ
                </p>
              </div>
            </div>
          )}

          {/* Buy Controls */}
          <div className="flex items-center gap-2">
            {/* Quantity */}
            <div className="flex items-center gap-1.5">
              <button
                onClick={() => setQuantity(Math.max(1, quantity - 1))}
                className="w-7 h-7 bg-[var(--bg-tertiary)] hover:bg-[var(--bg-hover)] rounded text-sm font-bold transition-all"
                disabled={disabled}
              >
                −
              </button>
              <input
                type="number"
                value={quantity}
                onChange={(e) => {
                  const val = parseInt(e.target.value) || 1;
                  setQuantity(Math.max(1, Math.min(maxQuantity, val)));
                }}
                min={1}
                max={maxQuantity}
                className="w-12 h-7 text-center bg-[var(--bg-secondary)] border border-[var(--border-color)] rounded text-sm font-bold text-white"
                disabled={disabled}
              />
              <button
                onClick={() => setQuantity(Math.min(maxQuantity, quantity + 1))}
                className="w-7 h-7 bg-[var(--bg-tertiary)] hover:bg-[var(--bg-hover)] rounded text-sm font-bold transition-all"
                disabled={disabled}
              >
                +
              </button>
            </div>

            {/* Total */}
            <div className="px-3 py-1.5 bg-[var(--bg-tertiary)] rounded-lg">
              <p className="text-xs font-bold text-white">
                {PriceService.formatEth(totalCost)} Ξ
              </p>
            </div>

            {/* Buy Button */}
            <button
              onClick={() => onBulkBuy(quantity)}
              disabled={!walletConfigured || disabled || !hasEnoughBalance}
              className={`px-6 py-2 rounded-lg text-sm font-bold transition-all ${
                !walletConfigured
                  ? "bg-[var(--bg-tertiary)] text-[var(--text-tertiary)] cursor-not-allowed"
                  : !hasEnoughBalance
                  ? "bg-[var(--error)] text-white cursor-not-allowed opacity-50"
                  : disabled
                  ? "bg-[var(--bg-tertiary)] text-[var(--text-tertiary)] cursor-wait"
                  : "accent-gradient text-white hover:opacity-90"
              }`}
            >
              {!walletConfigured ? (
                "Connect"
              ) : disabled ? (
                "Processing..."
              ) : !hasEnoughBalance ? (
                "Insufficient"
              ) : (
                <>Buy {quantity}</>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
