"use client";

import Image from "next/image";
import { NFTItem } from "@/types/opensea";
import { PriceService } from "@/services/price.service";

interface NFTCardProps {
  item: NFTItem;
  onQuickBuy: (item: NFTItem) => void;
  walletConfigured: boolean;
  ethPrice: number;
}

export function NFTCard({ item, onQuickBuy, walletConfigured, ethPrice }: NFTCardProps) {
  const hasListing = !!item.bestListing;
  const listingPrice = item.bestListing?.pricePerItem;
  const floorPrice = listingPrice?.token.unit;
  const priceUSD = floorPrice ? floorPrice * ethPrice : 0;

  const bestOfferPrice = item.bestOffer?.pricePerItem;
  const offerAmount = bestOfferPrice?.token.unit;
  const offerUSD = offerAmount ? offerAmount * ethPrice : 0;

  const isCompromised = item.enforcement.isCompromised;
  const isTradingDisabled = item.collection.isTradingDisabled;
  const canBuy = hasListing && !isCompromised && !isTradingDisabled;

  // Generate OpenSea URL
  // Format: https://opensea.io/assets/{chain}/{contractAddress}/{tokenId}
  const openSeaUrl = `https://opensea.io/assets/${item.chain.identifier}/${item.contractAddress}/${item.tokenId}`;

  const handleCardClick = () => {
    window.open(openSeaUrl, '_blank', 'noopener,noreferrer');
  };

  return (
    <div 
      onClick={handleCardClick}
      className="blur-card rounded-lg overflow-hidden group cursor-pointer hover:shadow-lg transition-shadow"
    >
      {/* Image Container */}
      <div className="relative aspect-square bg-[#0a0a0a] overflow-hidden">
        {item.imageUrl ? (
          <Image
            src={item.imageUrl}
            alt={item.name}
            fill
            className="object-cover group-hover:scale-105 transition-transform duration-300"
            sizes="(max-width: 768px) 100vw, (max-width: 1200px) 50vw, 25vw"
          />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-[var(--text-tertiary)]">
            No Image
          </div>
        )}

        {/* Rank Badge */}
        {item.rarity?.rank && (
          <div className="absolute top-1.5 left-1.5 px-1.5 py-0.5 glass-effect rounded text-[10px] font-semibold">
            #{item.rarity.rank}
          </div>
        )}

        {/* Compromised Warning */}
        {isCompromised && (
          <div className="absolute top-1.5 right-1.5 px-1.5 py-0.5 bg-[var(--error)] text-white text-[10px] font-semibold rounded">
            ⚠ RISK
          </div>
        )}

        {/* Quick Buy Overlay */}
        {canBuy && walletConfigured && (
          <div className="absolute inset-0 bg-black bg-opacity-0 group-hover:bg-opacity-60 transition-all duration-300 flex items-center justify-center">
            <button
              onClick={(e) => {
                e.stopPropagation();
                onQuickBuy(item);
              }}
              className="opacity-0 group-hover:opacity-100 px-4 py-2 accent-gradient rounded-lg font-bold text-white text-sm transform scale-90 group-hover:scale-100 transition-all duration-300 animate-pulse-glow"
            >
              ⚡ Quick Buy
            </button>
          </div>
        )}
      </div>

      {/* Info Section */}
      <div className="p-2 space-y-1.5">
        {/* Name */}
        <h3 className="font-semibold text-[var(--text-primary)] truncate text-xs">
          {item.name}
        </h3>

        {/* Price */}
        {hasListing && floorPrice ? (
          <div>
            <p className="font-bold text-white text-sm">
              {PriceService.formatEth(floorPrice)} Ξ
            </p>
            <p className="text-[10px] text-[var(--text-tertiary)]">
              {PriceService.formatUsd(priceUSD)}
            </p>
          </div>
        ) : (
          <p className="text-[10px] text-[var(--text-tertiary)]">Not listed</p>
        )}

        {/* Action Button */}
        {canBuy ? (
          <button
            onClick={(e) => {
              e.stopPropagation();
              onQuickBuy(item);
            }}
            disabled={!walletConfigured}
            className={`w-full py-1.5 rounded-lg font-semibold text-xs transition-all ${
              walletConfigured
                ? "accent-gradient text-white hover:opacity-90"
                : "bg-[var(--bg-tertiary)] text-[var(--text-tertiary)] cursor-not-allowed"
            }`}
          >
            {walletConfigured ? "Buy" : "Connect"}
          </button>
        ) : (
          <div className="w-full py-1.5 bg-[var(--bg-tertiary)] text-[var(--text-tertiary)] rounded-lg font-semibold text-[10px] text-center">
            Unavailable
          </div>
        )}
      </div>
    </div>
  );
}
