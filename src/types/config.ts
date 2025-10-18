export interface WalletConfig {
  privateKey: string;
  rpcUrls: Record<string, string>;
}

export interface RPCConfig {
  [chain: string]: string;
}

export const DEFAULT_RPC_URLS: RPCConfig = {
  ethereum: "https://eth.llamarpc.com",
  base: "https://mainnet.base.org",
  polygon: "https://polygon-rpc.com",
  arbitrum: "https://arb1.arbitrum.io/rpc",
  optimism: "https://mainnet.optimism.io",
  sepolia: "https://rpc.sepolia.org",
  goerli: "https://rpc.ankr.com/eth_goerli",
};

export const CHAIN_NAMES: Record<string, string> = {
  ethereum: "Ethereum",
  base: "Base",
  polygon: "Polygon",
  arbitrum: "Arbitrum",
  optimism: "Optimism",
  sepolia: "Sepolia",
  goerli: "Goerli",
};

