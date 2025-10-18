import { useState, useEffect } from "react";
import { PriceService } from "@/services/price.service";

export function useEthPrice(refreshInterval: number = 30000) {
  const [ethPrice, setEthPrice] = useState<number>(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchPrice = async () => {
      try {
        const price = await PriceService.getEthPrice();
        setEthPrice(price);
        setLoading(false);
      } catch (error) {
        console.error("Failed to fetch ETH price:", error);
        setLoading(false);
      }
    };

    fetchPrice();
    const interval = setInterval(fetchPrice, refreshInterval);

    return () => clearInterval(interval);
  }, [refreshInterval]);

  return { ethPrice, loading };
}

