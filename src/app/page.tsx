"use client";

import { useState } from "react";
import { CollectionInput } from "@/components/CollectionInput";
import { NFTGrid } from "@/components/NFTGrid";
import { WalletConfig } from "@/components/WalletConfig";
import { BulkBuyToolbar } from "@/components/BulkBuyToolbar";
import { TransactionModal } from "@/components/TransactionModal";
import { useCollectionItems } from "@/hooks/useCollectionItems";
import { useWallet } from "@/hooks/useWallet";
import { useEthPrice } from "@/hooks/useEthPrice";
import { useWalletBalance } from "@/hooks/useWalletBalance";
import { NFTItem } from "@/types/opensea";
import { QuickBuyService } from "@/services/quickbuy.service";

export default function Home() {
  const { items, loading, loadingMore, hasMore, error, fetchItems, loadMore } = useCollectionItems(2000);
  const { privateKey, rpcUrls, isConfigured, setWalletConfig, updateRpcUrl, clearWallet } =
    useWallet();
  const { ethPrice } = useEthPrice(30000); // Update every 30s
  
  // Get chain from first item (or default to base)
  const currentChain = items[0]?.chain?.identifier || "base";
  const currentRpcUrl = rpcUrls[currentChain];
  const { balance, address } = useWalletBalance(privateKey, currentChain, currentRpcUrl);
  
  // Transaction modal state
  const [txModalOpen, setTxModalOpen] = useState(false);
  const [txStatus, setTxStatus] = useState<"pending" | "success" | "error">("pending");
  const [txMessage, setTxMessage] = useState("");
  const [txHash, setTxHash] = useState<string | undefined>();
  const [txBlockExplorerUrl, setTxBlockExplorerUrl] = useState<string | undefined>();
  const [txItemsPurchased, setTxItemsPurchased] = useState<number | undefined>();
  const [txTotalCost, setTxTotalCost] = useState<string | undefined>();
  const [isProcessing, setIsProcessing] = useState(false);

  const handleSubmit = async (slug: string) => {
    await fetchItems(slug);
  };

  const handleQuickBuy = async (item: NFTItem) => {
    if (!privateKey) {
      alert("Please configure wallet first");
      return;
    }

    await handleBulkBuy(1, [item]);
  };

  const handleBulkBuy = async (quantity: number, customItems?: NFTItem[]) => {
    if (!privateKey) {
      alert("Please configure wallet first");
      return;
    }

    if (isProcessing) {
      return;
    }

    setIsProcessing(true);

    // Get items to buy (sorted by price, lowest first)
    const listedItems = customItems || items.filter((item) => item.bestListing);
    const itemsToBuy = listedItems.slice(0, quantity);

    if (itemsToBuy.length === 0) {
      alert("No items available for purchase");
      setIsProcessing(false);
      return;
    }

    // Show processing modal
    setTxStatus("pending");
    setTxMessage(`Preparing to buy ${itemsToBuy.length} NFT${itemsToBuy.length > 1 ? "s" : ""}...`);
    setTxModalOpen(true);

    try {
      // Execute quick buy
      console.log("Starting quick buy for items:", itemsToBuy);
      console.log("Using RPC URLs:", rpcUrls);
      const result = await QuickBuyService.quickBuy(itemsToBuy, privateKey, rpcUrls);

      if (result.success) {
        // Success
        setTxStatus("success");
        setTxMessage("Transaction confirmed! Your NFTs have been purchased.");
        setTxHash(result.txHash);
        setTxBlockExplorerUrl(result.blockExplorerUrl);
        setTxItemsPurchased(result.itemsPurchased);
        setTxTotalCost(result.totalCost);

        // Refresh items after successful purchase
        setTimeout(() => {
          window.location.reload();
        }, 3000);
      } else {
        // Error
        setTxStatus("error");
        setTxMessage(result.error || "Transaction failed");
      }
    } catch (error) {
      console.error("Bulk buy error:", error);
      setTxStatus("error");
      setTxMessage(
        error instanceof Error ? error.message : "Unknown error occurred"
      );
    } finally {
      setIsProcessing(false);
    }
  };

  const closeTxModal = () => {
    setTxModalOpen(false);
    setTxHash(undefined);
    setTxBlockExplorerUrl(undefined);
    setTxItemsPurchased(undefined);
    setTxTotalCost(undefined);
  };

  return (
    <div className="min-h-screen bg-[var(--bg-primary)] pb-12">
      {/* Header */}
      <header className="glass-effect border-b border-[var(--border-color)] sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-3">
          <div className="flex items-center justify-between">
            <h1 className="text-xl font-bold text-white flex items-center gap-2">
              <span className="text-2xl">⚡</span>
              FlashOrder
              <span className="text-xs font-normal text-[var(--text-tertiary)] ml-2">
                flashorder.fun
              </span>
            </h1>
          </div>
        </div>
      </header>

      {/* Wallet Config Button */}
      <WalletConfig
        isConfigured={isConfigured}
        walletAddress={address}
        rpcUrls={rpcUrls}
        onConfigure={setWalletConfig}
        onUpdateRpcUrl={updateRpcUrl}
        onClear={clearWallet}
      />

      {/* Bulk Buy Toolbar */}
      {items.length > 0 && (
        <BulkBuyToolbar
          items={items}
          walletConfigured={isConfigured}
          walletBalance={balance}
          walletAddress={address}
          ethPrice={ethPrice}
          onBulkBuy={handleBulkBuy}
          disabled={isProcessing}
        />
      )}

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {/* Search Bar */}
        <div className="mb-6 flex justify-center">
          <CollectionInput onSubmit={handleSubmit} loading={loading} />
        </div>

        {/* Error Message */}
        {error && (
          <div className="mb-6 p-4 bg-[var(--error)]/10 border border-[var(--error)]/20 rounded-xl">
            <p className="text-[var(--error)] font-medium">
              <strong>Error:</strong> {error}
            </p>
          </div>
        )}

        {/* NFT Grid */}
        <NFTGrid
          items={items}
          onQuickBuy={handleQuickBuy}
          walletConfigured={isConfigured}
          loading={loading}
          loadingMore={loadingMore}
          hasMore={hasMore}
          onLoadMore={loadMore}
          ethPrice={ethPrice}
        />
      </main>

      {/* Transaction Modal */}
      <TransactionModal
        isOpen={txModalOpen}
        status={txStatus}
        message={txMessage}
        txHash={txHash}
        blockExplorerUrl={txBlockExplorerUrl}
        itemsPurchased={txItemsPurchased}
        totalCost={txTotalCost}
        onClose={closeTxModal}
      />

      {/* Footer */}
      <footer className={`border-t border-[var(--border-color)] ${items.length === 0 ? 'fixed bottom-0 left-0 right-0' : 'mt-8'}`}>
        <div className="max-w-7xl mx-auto px-4 py-3">
          <div className="flex items-center justify-between text-xs text-[var(--text-tertiary)]">
            <p>© 2025 FlashOrder. All rights reserved.</p>
            <p>
              <a 
                href="https://flashorder.fun" 
                target="_blank" 
                rel="noopener noreferrer"
                className="hover:text-[var(--accent-primary)] transition-colors"
              >
                flashorder.fun
              </a>
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
}

