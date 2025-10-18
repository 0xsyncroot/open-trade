import { useState, useEffect } from "react";
import { WalletService } from "@/services/wallet.service";

export function useWalletBalance(
  privateKey: string | null,
  chain: string = "base",
  rpcUrl?: string
) {
  const [balance, setBalance] = useState<string>("0");
  const [address, setAddress] = useState<string>("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const fetchBalance = async () => {
      if (!privateKey) {
        setBalance("0");
        setAddress("");
        return;
      }

      setLoading(true);
      try {
        const walletAddress = WalletService.getAddressFromPrivateKey(privateKey);
        setAddress(walletAddress);

        if (rpcUrl) {
          const bal = await WalletService.getBalance(walletAddress, chain, rpcUrl);
          setBalance(bal);
        } else {
          setBalance("0");
        }
      } catch (error) {
        console.error("Failed to fetch wallet balance:", error);
        setBalance("0");
        setAddress("");
      } finally {
        setLoading(false);
      }
    };

    fetchBalance();
  }, [privateKey, chain, rpcUrl]);

  return { balance, address, loading };
}

