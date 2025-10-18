import { ethers } from "ethers";

/**
 * Service for wallet operations including balance queries
 */
export class WalletService {
  /**
   * Get wallet balance for a specific chain with custom RPC
   */
  static async getBalance(
    address: string,
    chain: string = "ethereum",
    customRpcUrl?: string
  ): Promise<string> {
    try {
      if (!customRpcUrl) {
        console.warn(`No RPC URL provided for chain: ${chain}`);
        return "0";
      }

      const provider = new ethers.JsonRpcProvider(customRpcUrl);
      const balance = await provider.getBalance(address);
      return ethers.formatEther(balance);
    } catch (error) {
      console.error(`Error fetching balance for ${chain}:`, error);
      return "0";
    }
  }

  /**
   * Get wallet address from private key
   */
  static getAddressFromPrivateKey(privateKey: string): string {
    try {
      const wallet = new ethers.Wallet(privateKey);
      return wallet.address;
    } catch (error) {
      throw new Error("Invalid private key");
    }
  }

  /**
   * Validate private key format
   */
  static isValidPrivateKey(privateKey: string): boolean {
    try {
      new ethers.Wallet(privateKey);
      return true;
    } catch {
      return false;
    }
  }

  /**
   * Get balances for multiple chains with custom RPCs
   */
  static async getMultiChainBalances(
    address: string,
    rpcUrls: Record<string, string>
  ): Promise<Record<string, string>> {
    const balances: Record<string, string> = {};

    await Promise.all(
      Object.entries(rpcUrls).map(async ([chain, rpcUrl]) => {
        if (rpcUrl) {
          balances[chain] = await this.getBalance(address, chain, rpcUrl);
        } else {
          balances[chain] = "0";
        }
      })
    );

    return balances;
  }
}

