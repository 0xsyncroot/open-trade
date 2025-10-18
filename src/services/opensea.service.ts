import {
  CollectionItemsResponse,
  CollectionItemsVariables,
} from "@/types/opensea";

const OPENSEA_GRAPHQL_URL = "https://gql.opensea.io/graphql";

const COLLECTION_ITEMS_QUERY = `query CollectionItemsListQuery($cursor: String, $sort: CollectionItemsSort!, $filter: CollectionItemsFilter, $collectionSlug: String!, $limit: Int, $address: Address) {
  collectionItems(
    collectionSlug: $collectionSlug
    cursor: $cursor
    sort: $sort
    filter: $filter
    limit: $limit
  ) {
    items {
      id
      ...CollectionItemsCardFragment
      ...CollectionItemsTableRowFragment
      rarity {
        rank
        __typename
      }
      createdAt
      lastSaleAt
      lastTransferAt
      ...ItemOwnedQuantity
      enforcement {
        isDelisted
        isCompromised
        __typename
      }
      bestListing {
        pricePerItem {
          token {
            unit
            __typename
          }
          __typename
        }
        startTime
        marketplace {
          identifier
          __typename
        }
        __typename
      }
      bestOffer {
        pricePerItem {
          usd
          token {
            unit
            __typename
          }
          __typename
        }
        __typename
      }
      lastSale {
        native {
          unit
          __typename
        }
        __typename
      }
      version
      ...collectionItemsPurchaseSelection
      ...collectionItemsSellSelection
      __typename
    }
    nextPageCursor
    __typename
  }
}
fragment CollectionItemsCardFragment on Item {
  id
  chain {
    identifier
    __typename
  }
  contractAddress
  tokenId
  isFungible
  lastSale {
    ...TokenPrice
    __typename
  }
  totalSupply
  bestListing {
    id
    pricePerItem {
      ...TokenPrice
      __typename
    }
    marketplace {
      identifier
      __typename
    }
    quantityRemaining
    maker {
      address
      __typename
    }
    endTime
    ...useCancelOrders
    __typename
  }
  enforcement {
    isDisabled
    isCompromised
    __typename
  }
  ...bestItemOffer
  ...ItemOwnedQuantity
  ...useAcceptOffers
  ...useBuyItems
  ...useListItems
  ...EnforcementBadge
  ...ItemCardMedia
  ...ItemCardNameFragment
  ...QuantityBadge
  ...RarityBadgeFragment
  ...ItemLink
  ...useCancelItemsListings
  ...isItemTradable
  __typename
}
fragment ItemCardMedia on Item {
  id
  tokenId
  ...ItemMedia
  __typename
}
fragment ItemMedia on Item {
  imageUrl
  animationUrl
  backgroundColor
  collection {
    imageUrl
    __typename
  }
  __typename
}
fragment ItemCardNameFragment on Item {
  name
  __typename
}
fragment QuantityBadge on Item {
  bestListing {
    quantityRemaining
    __typename
  }
  totalSupply
  __typename
}
fragment RarityBadgeFragment on Item {
  rarity {
    rank
    category
    __typename
  }
  ...RarityTooltip
  __typename
}
fragment RarityTooltip on Item {
  rarity {
    category
    rank
    totalSupply
    __typename
  }
  __typename
}
fragment ItemLink on BaseItem {
  ...itemUrl
  chain {
    identifier
    __typename
  }
  tokenId
  contractAddress
  imageUrl
  animationUrl
  ...useSetItemQuickView
  __typename
}
fragment itemUrl on ItemIdentifier {
  chain {
    identifier
    arch
    __typename
  }
  tokenId
  contractAddress
  __typename
}
fragment useSetItemQuickView on Item {
  ...itemUrl
  ...ItemViewModal
  __typename
}
fragment ItemViewModal on Item {
  tokenId
  imageUrl
  id
  name
  description
  collection {
    slug
    __typename
  }
  ...itemIdentifier
  ...ItemViewSkeleton
  ...itemUrl
  ...ItemEditProvider
  ...ItemPageMedia
  ...ItemTitle
  ...ItemTitleWithEditButton
  __typename
}
fragment itemIdentifier on ItemIdentifier {
  chain {
    identifier
    __typename
  }
  tokenId
  contractAddress
  __typename
}
fragment ItemViewSkeleton on Item {
  name
  ...ItemPageMedia
  ...ItemAbout
  __typename
}
fragment ItemPageMedia on Item {
  id
  ...ItemMedia
  imageUrl
  __typename
}
fragment ItemAbout on Item {
  id
  name
  tokenId
  tokenUri
  contractAddress
  chain {
    name
    identifier
    arch
    __typename
  }
  standard
  description
  details {
    name
    value
    __typename
  }
  collection {
    ...CollectionOwner
    name
    description
    owner {
      displayName
      ...AccountLockup
      __typename
    }
    __typename
  }
  __typename
}
fragment CollectionOwner on Collection {
  owner {
    displayName
    isVerified
    address
    ...profileUrl
    ...ProfilePreviewTooltip
    __typename
  }
  standard
  __typename
}
fragment profileUrl on ProfileIdentifier {
  displayName
  address
  __typename
}
fragment ProfilePreviewTooltip on ProfileIdentifier {
  address
  ...ProfilePreviewTooltipContent
  __typename
}
fragment ProfilePreviewTooltipContent on ProfileIdentifier {
  address
  __typename
}
fragment AccountLockup on ProfileIdentifier {
  address
  displayName
  imageUrl
  ...profileUrl
  __typename
}
fragment ItemEditProvider on Item {
  id
  tokenId
  name
  description
  imageUrl
  collection {
    slug
    __typename
  }
  attributes {
    traitType
    value
    __typename
  }
  __typename
}
fragment ItemTitle on Item {
  name
  ...EnforcementBadge
  __typename
}
fragment EnforcementBadge on EnforcedEntity {
  __typename
  enforcement {
    isCompromised
    isDisabled
    isOwnershipDisputed
    __typename
  }
}
fragment ItemTitleWithEditButton on Item {
  ...ItemTitle
  __typename
}
fragment TokenPrice on Price {
  usd
  token {
    unit
    symbol
    contractAddress
    chain {
      identifier
      __typename
    }
    __typename
  }
  __typename
}
fragment useBuyItems on Item {
  chain {
    identifier
    arch
    __typename
  }
  contractAddress
  tokenId
  collection {
    slug
    __typename
  }
  bestListing {
    pricePerItem {
      token {
        unit
        address
        symbol
        ...currencyIdentifier
        __typename
      }
      __typename
    }
    maker {
      address
      __typename
    }
    __typename
  }
  ...isItemListed
  ...isItemTradable
  __typename
}
fragment isItemListed on Item {
  bestListing {
    __typename
  }
  __typename
}
fragment isItemTradable on Item {
  collection {
    isTradingDisabled
    __typename
  }
  enforcement {
    isCompromised
    isDisabled
    __typename
  }
  isTransferLocked
  __typename
}
fragment currencyIdentifier on ContractIdentifier {
  contractAddress
  chain {
    identifier
    __typename
  }
  __typename
}
fragment useListItems on Item {
  tokenId
  chain {
    identifier
    arch
    __typename
  }
  contractAddress
  ...ItemOwnedQuantity
  ...isItemTradable
  __typename
}
fragment ItemOwnedQuantity on Item {
  ownership(address: $address) {
    id
    quantity
    __typename
  }
  __typename
}
fragment useAcceptOffers on Item {
  chain {
    identifier
    arch
    __typename
  }
  contractAddress
  tokenId
  bestOffer {
    pricePerItem {
      token {
        unit
        address
        __typename
      }
      __typename
    }
    maker {
      address
      __typename
    }
    __typename
  }
  enforcement {
    isCompromised
    __typename
  }
  ...isItemTradable
  __typename
}
fragment useCancelItemsListings on Item {
  chain {
    arch
    identifier
    __typename
  }
  contractAddress
  tokenId
  lowestListingForOwner(address: $address) {
    __typename
  }
  __typename
}
fragment useCancelOrders on BaseOrder {
  id
  marketplace {
    identifier
    __typename
  }
  maker {
    address
    __typename
  }
  __typename
}
fragment bestItemOffer on Item {
  bestItemOffer {
    pricePerItem {
      native {
        unit
        __typename
      }
      ...TokenPrice
      __typename
    }
    maker {
      address
      __typename
    }
    __typename
  }
  collection {
    id
    topOffer {
      pricePerItem {
        native {
          unit
          __typename
        }
        ...TokenPrice
        __typename
      }
      maker {
        address
        __typename
      }
      __typename
    }
    __typename
  }
  __typename
}
fragment CollectionItemsTableRowFragment on Item {
  id
  name
  totalSupply
  isFungible
  ...ItemAvatar
  owner {
    ...profileUrl
    ...AccountLockup
    ...ProfilePreviewTooltip
    __typename
  }
  bestListing {
    startTime
    pricePerItem {
      ...TokenPrice
      __typename
    }
    __typename
  }
  ...bestItemOffer
  rarity {
    rank
    category
    __typename
  }
  lastSale {
    ...TokenPrice
    __typename
  }
  enforcement {
    isCompromised
    __typename
  }
  ...ItemLink
  ...BuyItemTableButton
  ...EnforcementBadge
  ...RarityTooltip
  ...ItemPreviewTooltip
  ...BulkActionsDisabledTooltip
  ...ItemOwnedQuantity
  __typename
}
fragment BuyItemTableButton on Item {
  bestListing {
    pricePerItem {
      ...TokenPrice
      __typename
    }
    marketplace {
      identifier
      __typename
    }
    maker {
      address
      __typename
    }
    __typename
  }
  ...useBuyItems
  __typename
}
fragment ItemAvatar on Item {
  imageUrl
  tokenId
  backgroundColor
  collection {
    imageUrl
    __typename
  }
  __typename
}
fragment ItemPreviewTooltip on ItemIdentifier {
  ...ItemPreviewTooltipContent
  __typename
}
fragment ItemPreviewTooltipContent on ItemIdentifier {
  ...itemIdentifier
  __typename
}
fragment BulkActionsDisabledTooltip on Item {
  collection {
    slug
    __typename
  }
  __typename
}
fragment collectionItemsPurchaseSelection on Item {
  id
  imageUrl
  bestListing {
    pricePerItem {
      token {
        unit
        symbol
        ...currencyIdentifier
        __typename
      }
      usd
      __typename
    }
    __typename
  }
  collection {
    slug
    __typename
  }
  isFungible
  ...useBuyItems
  ...useMakeOffer
  ...isItemTradable
  ...isOwnItemListing
  __typename
}
fragment useMakeOffer on Item {
  tokenId
  chain {
    identifier
    arch
    __typename
  }
  contractAddress
  ...isItemTradable
  __typename
}
fragment isOwnItemListing on Item {
  owner {
    address
    __typename
  }
  ...isItemListed
  __typename
}
fragment collectionItemsSellSelection on Item {
  id
  imageUrl
  bestOffer {
    pricePerItem {
      token {
        unit
        symbol
        ...currencyIdentifier
        __typename
      }
      __typename
    }
    __typename
  }
  collection {
    slug
    __typename
  }
  ...useAcceptOffers
  ...useListItems
  ...isItemTradable
  __typename
}`;

export class OpenSeaService {
  static async fetchCollectionItems(
    variables: CollectionItemsVariables
  ): Promise<CollectionItemsResponse> {
    try {
      const response = await fetch(OPENSEA_GRAPHQL_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          operationName: "CollectionItemsListQuery",
          query: COLLECTION_ITEMS_QUERY,
          variables,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        console.error("OpenSea API error response:", errorText);
        throw new Error(`OpenSea API error: ${response.status} ${response.statusText}`);
      }

      const jsonData = await response.json();
      
      // Log response for debugging
      console.log("OpenSea API response:", {
        hasData: !!jsonData?.data,
        hasCollectionItems: !!jsonData?.data?.collectionItems,
        itemsCount: jsonData?.data?.collectionItems?.items?.length || 0,
        cursor: jsonData?.data?.collectionItems?.nextPageCursor,
      });

      // Validate response structure
      if (!jsonData || !jsonData.data) {
        console.error("Invalid response structure:", jsonData);
        throw new Error("Invalid API response: missing data field");
      }

      return jsonData;
    } catch (error) {
      console.error("OpenSea API fetch error:", error);
      throw error;
    }
  }

  static extractCollectionSlug(input: string): string {
    const trimmed = input.trim();

    // Check if it's a full OpenSea URL
    const urlPattern = /https?:\/\/opensea\.io\/collection\/([^\/\s?]+)/;
    const match = trimmed.match(urlPattern);

    if (match) {
      return match[1];
    }

    // Otherwise, assume it's already a collection slug
    return trimmed;
  }
}

