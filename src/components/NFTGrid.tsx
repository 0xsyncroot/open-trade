"use client";

import { useEffect, useRef, useCallback } from "react";
import { NFTItem } from "@/types/opensea";
import { NFTCard } from "./NFTCard";
import { PriceService } from "@/services/price.service";

interface NFTGridProps {
  items: NFTItem[];
  onQuickBuy: (item: NFTItem) => void;
  walletConfigured: boolean;
  loading: boolean;
  loadingMore: boolean;
  hasMore: boolean;
  onLoadMore: () => void;
  ethPrice: number;
}

export function NFTGrid({
  items,
  onQuickBuy,
  walletConfigured,
  loading,
  loadingMore,
  hasMore,
  onLoadMore,
  ethPrice,
}: NFTGridProps) {
  const observerRef = useRef<IntersectionObserver | null>(null);
  const loadMoreRef = useRef<HTMLDivElement | null>(null);

  // Setup Intersection Observer
  useEffect(() => {
    const element = loadMoreRef.current;
    
    // Only setup observer if we have items and more to load
    if (!element || !hasMore || items.length === 0) {
      return;
    }

    // Cleanup previous observer
    if (observerRef.current) {
      observerRef.current.disconnect();
    }

    // Create new observer
    observerRef.current = new IntersectionObserver(
      (entries) => {
        const target = entries[0];
        
        // Debug logging
        console.log("Intersection Observer:", {
          isIntersecting: target.isIntersecting,
          hasMore,
          loadingMore,
          itemsCount: items.length,
        });

        // Trigger load more when element is visible
        if (target.isIntersecting && hasMore && !loadingMore) {
          console.log("🔄 Triggering load more...");
          onLoadMore();
        }
      },
      {
        root: null, // viewport
        rootMargin: "200px", // Trigger 200px before reaching the element
        threshold: 0, // Trigger as soon as any part is visible
      }
    );

    observerRef.current.observe(element);

    return () => {
      if (observerRef.current) {
        observerRef.current.disconnect();
      }
    };
  }, [items.length, hasMore, loadingMore, onLoadMore]); // Re-run when these change
  if (loading && items.length === 0) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="text-center">
          <div className="w-16 h-16 border-4 border-[var(--accent-primary)] border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
          <p className="text-[var(--text-secondary)] font-medium">Loading collection...</p>
        </div>
      </div>
    );
  }

  if (items.length === 0) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="text-center max-w-md">
          <div className="w-20 h-20 bg-[var(--bg-tertiary)] rounded-full flex items-center justify-center mx-auto mb-4">
            <span className="text-4xl">🔍</span>
          </div>
          <h3 className="text-xl font-bold text-[var(--text-primary)] mb-2">
            No items found
          </h3>
          <p className="text-[var(--text-secondary)]">
            Enter a collection slug above to start browsing NFTs
          </p>
        </div>
      </div>
    );
  }

  const listedItems = items.filter((item) => item.bestListing);
  const floorPrice = listedItems[0]?.bestListing?.pricePerItem?.token.unit || 0;
  const floorPriceUSD = floorPrice * ethPrice;

  return (
    <div className="w-full animate-fade-in">
      {/* Stats Bar */}
      <div className="mb-4 grid grid-cols-4 gap-3">
        <div className="blur-card rounded-lg p-3">
          <p className="text-xs text-[var(--text-secondary)] mb-0.5">Items</p>
          <p className="text-xl font-bold text-white">{items.length}</p>
        </div>

        <div className="blur-card rounded-lg p-3">
          <p className="text-xs text-[var(--text-secondary)] mb-0.5">Listed</p>
          <p className="text-xl font-bold text-[var(--accent-primary)]">
            {listedItems.length}
          </p>
        </div>

        <div className="blur-card rounded-lg p-3">
          <p className="text-xs text-[var(--text-secondary)] mb-0.5">Floor</p>
          <p className="text-lg font-bold text-white">
            {floorPrice > 0 ? `${PriceService.formatEth(floorPrice)} Ξ` : "—"}
          </p>
        </div>

        <div className="blur-card rounded-lg p-3">
          <p className="text-xs text-[var(--text-secondary)] mb-0.5">ETH</p>
          <p className="text-lg font-bold text-[var(--success)]">
            {PriceService.formatUsd(ethPrice)}
          </p>
        </div>
      </div>

      {/* Grid */}
      <div className="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-5 lg:grid-cols-6 xl:grid-cols-7 2xl:grid-cols-8 gap-2">
        {items.map((item) => (
          <NFTCard
            key={item.id}
            item={item}
            onQuickBuy={onQuickBuy}
            walletConfigured={walletConfigured}
            ethPrice={ethPrice}
          />
        ))}
      </div>

      {/* Load More Trigger - Always visible when hasMore to trigger observer */}
      {hasMore && (
        <div 
          ref={loadMoreRef} 
          className="flex items-center justify-center py-8 min-h-[100px]"
        >
          {loadingMore ? (
            <div className="text-center">
              <div className="w-12 h-12 border-4 border-[var(--accent-primary)] border-t-transparent rounded-full animate-spin mx-auto mb-2"></div>
              <p className="text-[var(--text-secondary)] text-sm">Loading more...</p>
            </div>
          ) : (
            <div className="text-center">
              <p className="text-[var(--text-tertiary)] text-xs">
                Scroll to load more...
              </p>
            </div>
          )}
        </div>
      )}

      {/* End of Results */}
      {!hasMore && items.length > 0 && (
        <div className="text-center py-8">
          <p className="text-[var(--text-tertiary)] text-sm">
            🎉 You&apos;ve reached the end of the collection
          </p>
        </div>
      )}
    </div>
  );
}
