export interface ItemQuantityInput {
  item: {
    chain: string;
    contractAddress: string;
    tokenId: string;
  };
  quantity: number;
  orderId?: string;
  pricePerItem?: {
    contractAddress: string;
    unit: string;
  };
}

export interface CheckoutFlowVariables {
  itemQuantities: ItemQuantityInput[];
  address: string;
  substituteItems: boolean;
}

export interface ItemQuote {
  __typename: string;
  item: {
    tokenId: string;
    contractAddress: string;
    chain: {
      identifier: string;
      __typename: string;
    };
    id: string;
    imageUrl: string;
    isFungible: boolean;
    name: string;
    collection: {
      id: string;
      name: string;
      isVerified: boolean;
      __typename: string;
    };
    __typename: string;
  };
  pricePerItem: {
    token: {
      contractAddress: string;
      chain: {
        identifier: string;
        __typename: string;
      };
      unit: number;
      symbol: string;
      address: string;
      __typename: string;
    };
    usd: number;
    __typename: string;
  };
  quantity: number;
  orderId: string;
  marketplace: {
    identifier: string;
    __typename: string;
  };
}

export interface CheckoutFlowResponse {
  data: {
    buyQuote: {
      supportsFiatCheckout: boolean;
      supportsRelayerFulfillment: {
        crossChain: boolean;
        sameChain: boolean;
        __typename: string;
      };
      itemQuotes: ItemQuote[];
      totalPrice: {
        pricePerToken: Array<{
          token: {
            unit: number;
            symbol: string;
            contractAddress: string;
            chain: {
              identifier: string;
              __typename: string;
            };
            __typename: string;
          };
          usd: number;
          __typename: string;
        }>;
        __typename: string;
      };
      feeSummary: {
        marketplaceFeeBasisPoints: number;
        creatorFeeBasisPoints: number;
        __typename: string;
      };
      __typename: string;
    };
  };
}

export interface BuyItemVariables {
  address: string;
  blurAuthToken: string | null;
  itemQuantities: ItemQuantityInput[];
  recipient?: string;
  substituteItems: boolean;
  slippage?: number;
}

export interface TransactionSubmissionData {
  chain: {
    networkId: number;
    identifier: string;
    blockExplorer: {
      name: string;
      transactionUrlTemplate: string;
      __typename: string;
    };
    __typename: string;
  };
  to: string;
  data: string;
  value: string;
  __typename: string;
}

export interface BuyItemResponse {
  data: {
    buyItems: {
      actions: Array<{
        __typename: string;
        transactionSubmissionData?: TransactionSubmissionData;
        relayerFulfillment?: any;
        items?: Array<{
          imageUrl: string;
          id: string;
          __typename: string;
        }>;
      }>;
      errors: any[];
      __typename: string;
    };
  };
}

export interface QuickBuyResult {
  success: boolean;
  txHash?: string;
  error?: string;
  itemsPurchased?: number;
  totalCost?: string;
  blockExplorerUrl?: string;
}

