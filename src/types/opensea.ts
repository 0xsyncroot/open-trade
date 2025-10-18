export interface TokenPrice {
  unit: number;
  symbol: string;
  contractAddress: string;
  address?: string;
  chain: {
    identifier: string;
    __typename: string;
  };
  __typename: string;
}

export interface Price {
  usd: number;
  token: TokenPrice;
  __typename: string;
  native?: {
    unit: number;
    __typename: string;
  };
}

export interface OrderProfile {
  address: string;
  __typename: string;
}

export interface BestOrder {
  id?: string;
  pricePerItem: Price;
  marketplace?: {
    identifier: string;
    __typename: string;
  };
  quantityRemaining?: string;
  maker: OrderProfile;
  endTime?: string;
  startTime?: string;
  __typename: string;
}

export interface Enforcement {
  isDisabled: boolean;
  isCompromised: boolean;
  isOwnershipDisputed?: boolean;
  isDelisted?: boolean;
  __typename: string;
}

export interface Chain {
  identifier: string;
  name?: string;
  arch?: string;
  __typename: string;
}

export interface Profile {
  displayName: string;
  address: string;
  isVerified?: boolean;
  imageUrl?: string;
  __typename: string;
}

export interface Collection {
  id: string;
  slug: string;
  name: string;
  description?: string;
  imageUrl: string;
  isTradingDisabled: boolean;
  owner?: Profile;
  standard?: string;
  topOffer?: BestOrder;
  __typename: string;
}

export interface ItemAttribute {
  traitType: string;
  value: string;
  __typename: string;
}

export interface ItemRarity {
  rank: number;
  category: string;
  totalSupply?: number;
  __typename: string;
}

export interface NFTItem {
  id: string;
  chain: Chain;
  contractAddress: string;
  tokenId: string;
  name: string;
  description?: string;
  imageUrl: string;
  animationUrl: string | null;
  backgroundColor: string | null;
  isFungible: boolean;
  totalSupply: number;
  standard?: string;
  tokenUri?: string;
  bestListing: BestOrder | null;
  bestOffer: BestOrder | null;
  bestItemOffer?: BestOrder | null;
  lastSale: Price | null;
  enforcement: Enforcement;
  collection: Collection;
  owner?: Profile;
  ownership: any;
  rarity?: ItemRarity;
  attributes?: ItemAttribute[];
  details?: any[];
  isTransferLocked?: boolean;
  createdAt?: string;
  lastSaleAt?: string;
  lastTransferAt?: string | null;
  version?: number;
  lowestListingForOwner?: any;
  __typename: string;
}

export interface CollectionItemsResponse {
  data: {
    collectionItems: {
      items: NFTItem[];
      nextPageCursor: string;
      __typename: string;
    };
  };
  extensions?: {
    debugInfo?: {
      additionalInformation?: Record<string, any>;
    };
  };
}

export interface CollectionItemsVariables {
  collectionSlug: string;
  limit: number;
  sort: {
    by: string;
    direction: string;
  };
  cursor?: string;
}

