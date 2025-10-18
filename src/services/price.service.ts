/**
 * Service for fetching real-time ETH price from Binance
 */
export class PriceService {
  private static cachedPrice: number | null = null;
  private static lastFetchTime: number = 0;
  private static CACHE_DURATION = 10000; // 10 seconds

  /**
   * Get current ETH/USDT price from Binance
   */
  static async getEthPrice(): Promise<number> {
    // Return cached price if still valid
    const now = Date.now();
    if (
      this.cachedPrice !== null &&
      now - this.lastFetchTime < this.CACHE_DURATION
    ) {
      return this.cachedPrice;
    }

    try {
      const response = await fetch(
        "https://api.binance.com/api/v3/ticker/price?symbol=ETHUSDT"
      );

      if (!response.ok) {
        throw new Error("Failed to fetch ETH price");
      }

      const data = await response.json();
      const price = parseFloat(data.price);

      // Update cache
      this.cachedPrice = price;
      this.lastFetchTime = now;

      return price;
    } catch (error) {
      console.error("Error fetching ETH price:", error);
      // Return last cached price or fallback
      return this.cachedPrice || 3500;
    }
  }

  /**
   * Convert ETH amount to USD using current price
   */
  static async ethToUsd(ethAmount: number): Promise<number> {
    const price = await this.getEthPrice();
    return ethAmount * price;
  }

  /**
   * Format USD value
   */
  static formatUsd(value: number): string {
    return value.toLocaleString("en-US", {
      style: "currency",
      currency: "USD",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }

  /**
   * Format ETH value
   */
  static formatEth(value: number): string {
    return value.toLocaleString("en-US", {
      minimumFractionDigits: 4,
      maximumFractionDigits: 4,
    });
  }
}

