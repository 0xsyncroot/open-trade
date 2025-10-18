"use client";

interface TransactionModalProps {
  isOpen: boolean;
  status: "pending" | "success" | "error";
  message: string;
  txHash?: string;
  blockExplorerUrl?: string;
  itemsPurchased?: number;
  totalCost?: string;
  onClose: () => void;
}

export function TransactionModal({
  isOpen,
  status,
  message,
  txHash,
  blockExplorerUrl,
  itemsPurchased,
  totalCost,
  onClose,
}: TransactionModalProps) {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black bg-opacity-80 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <div className="bg-[var(--bg-secondary)] border border-[var(--border-color)] rounded-2xl max-w-md w-full p-8 shadow-2xl animate-fade-in">
        {/* Status Icon */}
        <div className="text-center mb-6">
          {status === "pending" && (
            <div className="inline-block">
              <div className="w-20 h-20 border-4 border-[var(--accent-primary)] border-t-transparent rounded-full animate-spin"></div>
            </div>
          )}
          {status === "success" && (
            <div className="inline-flex items-center justify-center w-20 h-20 bg-[var(--success)]/20 rounded-full">
              <span className="text-5xl">✓</span>
            </div>
          )}
          {status === "error" && (
            <div className="inline-flex items-center justify-center w-20 h-20 bg-[var(--error)]/20 rounded-full">
              <span className="text-5xl">✕</span>
            </div>
          )}
        </div>

        {/* Title */}
        <h3 className="text-2xl font-bold text-center mb-3 text-white">
          {status === "pending" && "Processing Transaction"}
          {status === "success" && "Purchase Successful!"}
          {status === "error" && "Transaction Failed"}
        </h3>

        {/* Message */}
        <p className="text-[var(--text-secondary)] text-center mb-6">{message}</p>

        {/* Success Details */}
        {status === "success" && itemsPurchased && totalCost && (
          <div className="bg-[var(--success)]/10 border border-[var(--success)]/20 rounded-xl p-4 mb-6 space-y-3">
            <div className="flex justify-between items-center">
              <span className="text-sm text-[var(--text-secondary)]">Items Purchased</span>
              <span className="font-bold text-[var(--success)] text-lg">{itemsPurchased}</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm text-[var(--text-secondary)]">Total Cost</span>
              <span className="font-bold text-[var(--success)] text-lg">{totalCost} ETH</span>
            </div>
          </div>
        )}

        {/* Transaction Hash */}
        {txHash && (
          <div className="mb-4">
            <p className="text-sm text-[var(--text-secondary)] mb-2">Transaction Hash</p>
            <div className="bg-[var(--bg-tertiary)] border border-[var(--border-color)] rounded-lg p-3 break-all text-xs font-mono text-[var(--text-primary)]">
              {txHash}
            </div>
          </div>
        )}

        {/* Block Explorer Link */}
        {blockExplorerUrl && (
          <a
            href={blockExplorerUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="block w-full mb-4 px-4 py-3 accent-gradient text-white text-center rounded-xl font-semibold hover:opacity-90 transition-all"
          >
            View on Block Explorer →
          </a>
        )}

        {/* Error Details */}
        {status === "error" && (
          <div className="bg-[var(--error)]/10 border border-[var(--error)]/20 rounded-xl p-4 mb-6">
            <p className="text-sm text-[var(--error)] break-words">{message}</p>
          </div>
        )}

        {/* Close Button */}
        {status !== "pending" && (
          <button
            onClick={onClose}
            className="w-full px-4 py-3 bg-[var(--bg-tertiary)] hover:bg-[var(--bg-hover)] text-white rounded-xl font-semibold transition-all"
          >
            Close
          </button>
        )}

        {/* Pending Notice */}
        {status === "pending" && (
          <p className="text-sm text-[var(--text-tertiary)] text-center">
            Please wait... Do not close this window.
          </p>
        )}
      </div>
    </div>
  );
}
