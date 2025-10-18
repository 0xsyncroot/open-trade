import { useState, useCallback, useEffect } from "react";
import { WalletConfig, DEFAULT_RPC_URLS } from "@/types/config";

interface UseWalletResult {
  privateKey: string | null;
  rpcUrls: Record<string, string>;
  isConfigured: boolean;
  setWalletConfig: (config: WalletConfig) => void;
  updateRpcUrl: (chain: string, url: string) => void;
  clearWallet: () => void;
}

const RPC_STORAGE_KEY = "_open_trade_rpc_urls";

// Load RPC URLs from localStorage
function loadRpcUrls(): Record<string, string> {
  if (typeof window === "undefined") return DEFAULT_RPC_URLS;
  
  try {
    const stored = localStorage.getItem(RPC_STORAGE_KEY);
    if (stored) {
      const parsed = JSON.parse(stored);
      // Merge with defaults to ensure all chains are present
      return { ...DEFAULT_RPC_URLS, ...parsed };
    }
  } catch (error) {
    console.error("Failed to load RPC URLs from localStorage:", error);
  }
  
  return DEFAULT_RPC_URLS;
}

// Save RPC URLs to localStorage
function saveRpcUrls(rpcUrls: Record<string, string>) {
  if (typeof window === "undefined") return;
  
  try {
    localStorage.setItem(RPC_STORAGE_KEY, JSON.stringify(rpcUrls));
  } catch (error) {
    console.error("Failed to save RPC URLs to localStorage:", error);
  }
}

export function useWallet(): UseWalletResult {
  const [privateKey, setPrivateKeyState] = useState<string | null>(null);
  const [rpcUrls, setRpcUrls] = useState<Record<string, string>>(loadRpcUrls);

  // Save RPC URLs to localStorage whenever they change
  useEffect(() => {
    saveRpcUrls(rpcUrls);
  }, [rpcUrls]);

  const setWalletConfig = useCallback((config: WalletConfig) => {
    setPrivateKeyState(config.privateKey);
    setRpcUrls({ ...DEFAULT_RPC_URLS, ...config.rpcUrls });
  }, []);

  const updateRpcUrl = useCallback((chain: string, url: string) => {
    setRpcUrls((prev) => ({
      ...prev,
      [chain]: url,
    }));
  }, []);

  const clearWallet = useCallback(() => {
    setPrivateKeyState(null);
    setRpcUrls(DEFAULT_RPC_URLS);
  }, []);

  return {
    privateKey,
    rpcUrls,
    isConfigured: !!privateKey,
    setWalletConfig,
    updateRpcUrl,
    clearWallet,
  };
}

