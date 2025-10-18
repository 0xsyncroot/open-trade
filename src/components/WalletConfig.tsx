"use client";

import { useState, useEffect } from "react";
import { WalletConfig as WalletConfigType } from "@/types/config";
import { DEFAULT_RPC_URLS, CHAIN_NAMES } from "@/types/config";

interface WalletConfigProps {
  isConfigured: boolean;
  walletAddress?: string;
  rpcUrls: Record<string, string>;
  onConfigure: (config: WalletConfigType) => void;
  onUpdateRpcUrl: (chain: string, url: string) => void;
  onClear: () => void;
}

export function WalletConfig({
  isConfigured,
  walletAddress,
  rpcUrls,
  onConfigure,
  onUpdateRpcUrl,
  onClear,
}: WalletConfigProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [privateKey, setPrivateKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [customRpcUrls, setCustomRpcUrls] = useState<Record<string, string>>(rpcUrls);
  const [showRpcConfig, setShowRpcConfig] = useState(false);

  // Sync customRpcUrls with rpcUrls prop (loaded from localStorage)
  useEffect(() => {
    setCustomRpcUrls(rpcUrls);
  }, [rpcUrls]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!privateKey.trim()) return;

    onConfigure({
      privateKey: privateKey.trim(),
      rpcUrls: customRpcUrls,
    });
    setPrivateKey("");
    setIsOpen(false);
    setShowRpcConfig(false);
  };

  const handleClear = () => {
    onClear();
    setPrivateKey("");
    setCustomRpcUrls(DEFAULT_RPC_URLS);
    setShowRpcConfig(false);
    setIsOpen(false);
  };

  const handleRpcChange = (chain: string, url: string) => {
    setCustomRpcUrls(prev => ({
      ...prev,
      [chain]: url,
    }));
    // Save to localStorage immediately when user changes RPC
    onUpdateRpcUrl(chain, url);
  };

  const resetRpcToDefault = () => {
    setCustomRpcUrls(DEFAULT_RPC_URLS);
    // Update all chains to default RPCs in localStorage
    Object.entries(DEFAULT_RPC_URLS).forEach(([chain, url]) => {
      onUpdateRpcUrl(chain, url);
    });
  };

  if (!isOpen) {
    return (
      <div className="fixed top-4 right-4 z-50">
        <button
          onClick={() => setIsOpen(true)}
          className={`px-4 py-2 rounded-lg text-sm font-semibold transition-all ${
            isConfigured
              ? "bg-[var(--success)] text-white hover:opacity-90"
              : "accent-gradient text-white hover:opacity-90"
          }`}
        >
          {isConfigured ? (
            walletAddress
              ? `${walletAddress.slice(0, 6)}...${walletAddress.slice(-4)}`
              : "Connected"
          ) : (
            "Connect"
          )}
        </button>
      </div>
    );
  }

  return (
    <div className="fixed inset-0 bg-black bg-opacity-80 backdrop-blur-sm flex items-center justify-center z-50 p-4 overflow-y-auto">
      <div className="bg-[var(--bg-secondary)] border border-[var(--border-color)] rounded-2xl max-w-2xl w-full p-6 shadow-2xl animate-fade-in my-8">
        {/* Header */}
        <div className="flex justify-between items-center mb-4">
          <h2 className="text-xl font-bold text-white">Configuration</h2>
          <button
            onClick={() => setIsOpen(false)}
            className="w-7 h-7 flex items-center justify-center hover:bg-[var(--bg-hover)] rounded transition-all"
          >
            <span className="text-lg text-[var(--text-secondary)]">×</span>
          </button>
        </div>

        {/* Warning */}
        <div className="mb-4 p-3 bg-[var(--warning)]/10 border border-[var(--warning)]/20 rounded-lg">
          <p className="text-xs text-[var(--text-secondary)]">
            ⚠️ Config not stored. Lost on refresh.
          </p>
        </div>

        {isConfigured ? (
          /* Connected State */
          <div className="space-y-3">
            <div className="p-3 bg-[var(--success)]/10 border border-[var(--success)]/20 rounded-lg">
              <div className="flex items-center gap-2">
                <div className="w-2 h-2 bg-[var(--success)] rounded-full"></div>
                <p className="text-sm font-semibold text-[var(--success)]">Connected</p>
              </div>
              {walletAddress && (
                <p className="text-xs font-mono text-[var(--text-secondary)] mt-1">
                  {walletAddress}
                </p>
              )}
            </div>

            {/* RPC URLs Display */}
            <div className="p-3 bg-[var(--bg-tertiary)] rounded-lg">
              <p className="text-xs font-semibold text-[var(--text-secondary)] mb-2">Active RPCs</p>
              <div className="space-y-1 max-h-40 overflow-y-auto">
                {Object.entries(rpcUrls).map(([chain, url]) => (
                  <div key={chain} className="flex items-center gap-2">
                    <span className="text-xs text-[var(--text-tertiary)] w-16">{CHAIN_NAMES[chain] || chain}:</span>
                    <span className="text-xs font-mono text-[var(--text-secondary)] truncate flex-1">
                      {url || <span className="text-[var(--error)]">Not set</span>}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <button
              onClick={handleClear}
              className="w-full px-4 py-2.5 bg-[var(--error)] text-white rounded-lg text-sm font-semibold hover:opacity-90 transition-all"
            >
              Disconnect
            </button>
          </div>
        ) : (
          /* Connect State */
          <form onSubmit={handleSubmit} className="space-y-3">
            {/* Private Key */}
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5">
                Private Key *
              </label>
              <div className="relative">
                <input
                  type={showKey ? "text" : "password"}
                  value={privateKey}
                  onChange={(e) => setPrivateKey(e.target.value)}
                  placeholder="0x..."
                  className="w-full px-3 py-2.5 pr-10 bg-[var(--bg-tertiary)] border border-[var(--border-color)] rounded-lg text-white placeholder-[var(--text-tertiary)] focus:border-[var(--accent-primary)] transition-all font-mono text-sm"
                />
                <button
                  type="button"
                  onClick={() => setShowKey(!showKey)}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[var(--text-secondary)] hover:text-white transition-colors text-sm"
                >
                  {showKey ? "👁️" : "👁️‍🗨️"}
                </button>
              </div>
            </div>

            {/* RPC Configuration Toggle */}
            <button
              type="button"
              onClick={() => setShowRpcConfig(!showRpcConfig)}
              className="w-full px-3 py-2 bg-[var(--bg-tertiary)] hover:bg-[var(--bg-hover)] rounded-lg text-xs font-medium text-[var(--text-secondary)] transition-all text-left flex items-center justify-between"
            >
              <span>⚙️ RPC Configuration (Optional)</span>
              <span>{showRpcConfig ? "▼" : "▶"}</span>
            </button>

            {/* RPC URLs */}
            {showRpcConfig && (
              <div className="space-y-2 p-3 bg-[var(--bg-tertiary)] rounded-lg max-h-80 overflow-y-auto">
                <div className="flex justify-between items-center mb-2">
                  <p className="text-xs font-semibold text-[var(--text-secondary)]">Custom RPC URLs</p>
                  <button
                    type="button"
                    onClick={resetRpcToDefault}
                    className="text-xs text-[var(--accent-primary)] hover:opacity-80"
                  >
                    Reset to Default
                  </button>
                </div>
                
                {Object.entries(customRpcUrls).map(([chain, url]) => (
                  <div key={chain}>
                    <label className="block text-xs text-[var(--text-tertiary)] mb-1">
                      {CHAIN_NAMES[chain] || chain}
                    </label>
                    <input
                      type="text"
                      value={url}
                      onChange={(e) => handleRpcChange(chain, e.target.value)}
                      placeholder={`https://...`}
                      className="w-full px-2.5 py-1.5 bg-[var(--bg-secondary)] border border-[var(--border-color)] rounded text-white placeholder-[var(--text-tertiary)] focus:border-[var(--accent-primary)] transition-all font-mono text-xs"
                    />
                  </div>
                ))}
                
                <p className="text-xs text-[var(--text-tertiary)] mt-2">
                  💡 Leave empty to use default. Balance will query from configured RPC.
                </p>
              </div>
            )}

            <button
              type="submit"
              disabled={!privateKey.trim()}
              className={`w-full px-4 py-2.5 rounded-lg text-sm font-bold transition-all ${
                privateKey.trim()
                  ? "accent-gradient text-white hover:opacity-90"
                  : "bg-[var(--bg-tertiary)] text-[var(--text-tertiary)] cursor-not-allowed"
              }`}
            >
              Connect
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
