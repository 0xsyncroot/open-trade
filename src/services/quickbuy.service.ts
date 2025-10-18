import { ethers } from "ethers";
import { NFTItem } from "@/types/opensea";
import {
  CheckoutFlowVariables,
  CheckoutFlowResponse,
  BuyItemVariables,
  BuyItemResponse,
  ItemQuantityInput,
  QuickBuyResult,
} from "@/types/quickbuy";

const OPENSEA_GRAPHQL_URL = "https://gql.opensea.io/graphql";

const CHECKOUT_FLOW_QUERY = `query CheckoutFlowQuery($itemQuantities: [ItemQuantityInput!]!, $address: Address, $substituteItems: Boolean) {
  buyQuote(
    itemQuantities: $itemQuantities
    address: $address
    substituteItems: $substituteItems
  ) {
    supportsFiatCheckout
    supportsRelayerFulfillment {
      ...CurrencySelector_relayerFulfillment
      __typename
    }
    itemQuotes {
      ... on ItemQuote {
        pricePerItem {
          token {
            contractAddress
            chain {
              identifier
              __typename
            }
            __typename
          }
          __typename
        }
        __typename
      }
      ...useSetQuoteItems
      ...useSetItemImageMap
      ...useSetTotalUsdPrice
      __typename
    }
    ...IneligibleRewardsWarning
    ...CheckoutReceipt
    ...CheckoutTimeline_quote
    __typename
  }
}
fragment CheckoutReceipt on Quote {
  ...QuoteReceipt
  __typename
}
fragment QuoteReceipt on Quote {
  itemQuotes {
    ... on WithQuoteItem {
      item {
        id
        tokenId
        contractAddress
        __typename
      }
      __typename
    }
    ...QuoteReceiptRow
    ...getItemQuoteResultError
    ... on ItemNotFound {
      item {
        tokenId
        chain {
          identifier
          __typename
        }
        contractAddress
        __typename
      }
      __typename
    }
    __typename
  }
  totalPrice {
    ...QuoteReceiptTotal
    __typename
  }
  ...AcceptOffersSummary
  __typename
}
fragment getItemQuoteResultError on ItemQuoteResult {
  __typename
  ... on WithQuoteItem {
    item {
      chain {
        identifier
        __typename
      }
      tokenId
      contractAddress
      name
      imageUrl
      __typename
    }
    __typename
  }
  ... on ItemNotFound {
    item {
      tokenId
      chain {
        identifier
        __typename
      }
      contractAddress
      __typename
    }
    __typename
  }
}
fragment QuoteReceiptRow on ItemQuoteResult {
  __typename
  ... on WithQuoteItem {
    item {
      id
      contractAddress
      tokenId
      chain {
        identifier
        __typename
      }
      isFungible
      imageUrl
      name
      collection {
        id
        name
        isVerified
        __typename
      }
      __typename
    }
    __typename
  }
  ... on ItemQuote {
    pricePerItem {
      token {
        unit
        symbol
        __typename
      }
      usd
      __typename
    }
    quantity
    marketplace {
      identifier
      __typename
    }
    __typename
  }
  ... on ItemNotFound {
    item {
      tokenId
      chain {
        identifier
        __typename
      }
      contractAddress
      __typename
    }
    __typename
  }
  ...getItemQuoteResultError
}
fragment QuoteReceiptTotal on TotalPrice {
  pricePerToken {
    token {
      unit
      symbol
      __typename
    }
    usd
    __typename
  }
  __typename
}
fragment AcceptOffersSummary on Quote {
  totalPrice {
    pricePerToken {
      token {
        unit
        symbol
        __typename
      }
      usd
      __typename
    }
    __typename
  }
  feeSummary {
    marketplaceFeeBasisPoints
    creatorFeeBasisPoints
    __typename
  }
  itemQuotes {
    ... on ItemQuote {
      quantity
      item {
        collection {
          id
          name
          flags {
            isCreatorFeesEnforced
            __typename
          }
          floorPrice {
            pricePerItem {
              usd
              __typename
            }
            __typename
          }
          fees {
            totalCreatorFee {
              isRequired
              feeBasisPoints
              __typename
            }
            __typename
          }
          __typename
        }
        __typename
      }
      __typename
    }
    __typename
  }
  __typename
}
fragment CheckoutTimeline_quote on Quote {
  supportsRelayerFulfillment {
    crossChain
    __typename
  }
  totalPrice {
    pricePerToken {
      usd
      token {
        contractAddress
        chain {
          identifier
          __typename
        }
        symbol
        __typename
      }
      __typename
    }
    __typename
  }
  ...itemQuantitiesForQuote
  __typename
}
fragment itemQuantitiesForQuote on Quote {
  itemQuotes {
    __typename
    ... on WithQuoteItem {
      item {
        id
        tokenId
        contractAddress
        chain {
          identifier
          __typename
        }
        __typename
      }
      __typename
    }
    ... on ItemQuote {
      pricePerItem {
        token {
          unit
          address
          __typename
        }
        __typename
      }
      quantity
      orderId
      __typename
    }
    ... on ItemNotFound {
      item {
        tokenId
        chain {
          identifier
          __typename
        }
        contractAddress
        __typename
      }
      __typename
    }
  }
  __typename
}
fragment useSetQuoteItems on ItemQuoteResult {
  __typename
  ... on ItemQuote {
    item {
      tokenId
      contractAddress
      chain {
        identifier
        __typename
      }
      __typename
    }
    quantity
    pricePerItem {
      token {
        unit
        contractAddress
        __typename
      }
      __typename
    }
    orderId
    __typename
  }
}
fragment useSetItemImageMap on ItemQuoteResult {
  __typename
  ... on ItemQuote {
    item {
      id
      imageUrl
      __typename
    }
    __typename
  }
}
fragment useSetTotalUsdPrice on ItemQuoteResult {
  __typename
  ... on ItemQuote {
    pricePerItem {
      usd
      __typename
    }
    __typename
  }
}
fragment CurrencySelector_relayerFulfillment on RelayerFulfillment {
  crossChain
  sameChain
  __typename
}
fragment IneligibleRewardsWarning on Quote {
  itemQuotes {
    ... on ItemQuote {
      marketplace {
        identifier
        __typename
      }
      __typename
    }
    __typename
  }
  __typename
}`;

const BUY_ITEM_QUERY = `query BuyItemQuery($address: Address!, $blurAuthToken: String, $itemQuantities: [ItemQuantityInput!]!, $recipient: Address, $substituteItems: Boolean, $slippage: Float) {
  buyItems(
    address: $address
    blurAuthToken: $blurAuthToken
    itemQuantities: $itemQuantities
    recipient: $recipient
    substituteItems: $substituteItems
    slippage: $slippage
  ) {
    actions {
      ...ActionTimeline
      __typename
    }
    errors {
      ...useSetBlockchainActionErrors
      __typename
    }
    __typename
  }
}
fragment ActionTimeline on BlockchainAction {
  __typename
  ...useScheduler_action
  ...ActionTimelineItem
}
fragment useScheduler_action on BlockchainAction {
  __typename
  ... on BlurAuthAction {
    chain {
      identifier
      __typename
    }
    expiresOn
    hmac
    signatureRequest {
      message
      ...useScheduler_signatureRequest
      __typename
    }
    __typename
  }
  ... on RefreshAction {
    message
    __typename
  }
  ... on SignatureRequestAction {
    signatureRequest {
      ...useScheduler_signatureRequest
      __typename
    }
    __typename
  }
  ... on TransactionAction {
    transactionSubmissionData {
      chain {
        networkId
        identifier
        blockExplorer {
          name
          transactionUrlTemplate
          __typename
        }
        __typename
      }
      ...useScheduler_transactionSubmissionData
      __typename
    }
    __typename
  }
  ... on SvmTransactionAction {
    svmTransactionSubmissionData {
      ...useScheduler_svmTransactionSubmissionData
      __typename
    }
    __typename
  }
  ... on GaslessCancelOrdersAction {
    signatureRequest {
      ...useScheduler_signatureRequest
      __typename
    }
    __typename
  }
  ... on Permit2SignatureAction {
    __typename
    domain {
      name
      chainId
      verifyingContract
      __typename
    }
    types {
      permitSingle {
        name
        type
        __typename
      }
      permitDetails {
        name
        type
        __typename
      }
      __typename
    }
    transactionBuilder {
      commands
      deadline
      encodedInputs {
        permitInputTypes
        permitMessageForSigning {
          details {
            token
            amount
            expiration
            nonce
            __typename
          }
          spender
          sigDeadline
          __typename
        }
        payPortionInput
        swapInputs
        __typename
      }
      __typename
    }
    primaryType
    trxSignatureSuffix
  }
  ... on RelayerFulfillableAction {
    relayerFulfillment {
      sameChain
      crossChain
      __typename
    }
    __typename
  }
  ...useScheduler_readShouldBufferGas
}
fragment useScheduler_signatureRequest on SignatureRequest {
  __typename
  message
  ... on SignTypedDataRequest {
    chain {
      networkId
      __typename
    }
    __typename
  }
}
fragment useScheduler_transactionSubmissionData on TransactionSubmissionData {
  to
  data
  value
  chain {
    networkId
    __typename
  }
  __typename
}
fragment useScheduler_svmTransactionSubmissionData on SvmTransactionSubmissionData {
  instructions {
    programId
    data
    keys {
      pubkey
      isSigner
      isWritable
      __typename
    }
    __typename
  }
  addressLookupTableAddresses
  __typename
}
fragment useScheduler_readShouldBufferGas on BlockchainAction {
  __typename
  ... on TransactionAction {
    transactionSubmissionData {
      chain {
        identifier
        __typename
      }
      __typename
    }
    __typename
  }
  ... on RelayerFulfillableAction {
    relayerFulfillment {
      sameChain
      __typename
    }
    __typename
  }
}
fragment ActionTimelineItem on BlockchainAction {
  ... on BuyItemAction {
    __typename
    items {
      imageUrl
      id
      __typename
    }
  }
  ... on AcceptOfferAction {
    __typename
    items {
      id
      __typename
    }
  }
  ... on ItemApprovalAction {
    __typename
    item {
      collection {
        name
        imageUrl
        __typename
      }
      __typename
    }
  }
  ... on PaymentApprovalAction {
    __typename
    currency {
      id
      symbol
      __typename
    }
  }
  ... on CreateListingsAction {
    items {
      id
      __typename
    }
    __typename
  }
  ... on CreateOffersAction {
    items {
      imageUrl
      id
      __typename
    }
    __typename
  }
  ... on UnwrapAction {
    __typename
    transactionSubmissionData {
      to
      chain {
        identifier
        nativeCurrency {
          symbol
          __typename
        }
        wrappedNativeCurrency {
          symbol
          __typename
        }
        __typename
      }
      __typename
    }
  }
  ... on WrapAction {
    __typename
    transactionSubmissionData {
      to
      chain {
        identifier
        nativeCurrency {
          symbol
          __typename
        }
        wrappedNativeCurrency {
          symbol
          __typename
        }
        __typename
      }
      __typename
    }
  }
  ... on MintAction {
    __typename
    collection {
      imageUrl
      __typename
    }
  }
  ... on DropPublishAction {
    __typename
  }
  ... on SvmBuyItemsAction {
    __typename
    items {
      imageUrl
      id
      __typename
    }
  }
  ... on ClaimTokenRewardAction {
    __typename
  }
  __typename
}
fragment useSetBlockchainActionErrors on TransactionError {
  __typename
  ... on OrderNotFound {
    item {
      id
      chain {
        identifier
        __typename
      }
      __typename
    }
    __typename
  }
}`;

// Will be provided by caller from user config

export class QuickBuyService {
  /**
   * Step 1: Get checkout quote from OpenSea
   */
  static async getCheckoutQuote(
    items: NFTItem[],
    walletAddress: string
  ): Promise<CheckoutFlowResponse> {
    const itemQuantities: ItemQuantityInput[] = items.map((item) => ({
      item: {
        chain: item.chain.identifier,
        contractAddress: item.contractAddress,
        tokenId: item.tokenId,
      },
      quantity: 1,
    }));

    const variables: CheckoutFlowVariables = {
      itemQuantities,
      address: walletAddress,
      substituteItems: false,
    };

    const response = await fetch(OPENSEA_GRAPHQL_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        operationName: "CheckoutFlowQuery",
        query: CHECKOUT_FLOW_QUERY,
        variables,
      }),
    });

    if (!response.ok) {
      throw new Error(`Checkout quote failed: ${response.statusText}`);
    }

    return response.json();
  }

  /**
   * Step 2: Get transaction data from OpenSea
   */
  static async getBuyTransaction(
    checkoutResponse: CheckoutFlowResponse,
    walletAddress: string
  ): Promise<BuyItemResponse> {
    const itemQuotes = checkoutResponse.data.buyQuote.itemQuotes;

    const itemQuantities: ItemQuantityInput[] = itemQuotes.map((quote) => ({
      item: {
        chain: quote.item.chain.identifier,
        contractAddress: quote.item.contractAddress,
        tokenId: quote.item.tokenId,
      },
      orderId: quote.orderId,
      pricePerItem: {
        contractAddress: quote.pricePerItem.token.contractAddress,
        unit: quote.pricePerItem.token.unit.toString(),
      },
      quantity: quote.quantity,
    }));

    const variables: BuyItemVariables = {
      address: walletAddress,
      blurAuthToken: null,
      itemQuantities,
      substituteItems: false,
    };

    const response = await fetch(OPENSEA_GRAPHQL_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        operationName: "BuyItemQuery",
        query: BUY_ITEM_QUERY,
        variables,
      }),
    });

    if (!response.ok) {
      throw new Error(`Buy transaction failed: ${response.statusText}`);
    }

    return response.json();
  }

  /**
   * Step 3: Execute blockchain transaction
   */
  static async executeTransaction(
    privateKey: string,
    buyResponse: BuyItemResponse,
    rpcUrls: Record<string, string>
  ): Promise<QuickBuyResult> {
    try {
      const action = buyResponse.data.buyItems.actions[0];

      if (!action.transactionSubmissionData) {
        throw new Error("No transaction data found");
      }

      const txData = action.transactionSubmissionData;
      const chainId = txData.chain.identifier;

      // Get RPC URL for the chain from user config
      const rpcUrl = rpcUrls[chainId];
      if (!rpcUrl) {
        throw new Error(`No RPC configured for chain: ${chainId}`);
      }

      // Create provider and wallet
      const provider = new ethers.JsonRpcProvider(rpcUrl);
      const wallet = new ethers.Wallet(privateKey, provider);

      // Prepare transaction
      const tx = {
        to: txData.to,
        data: txData.data,
        value: txData.value,
        // Let ethers estimate gas
      };

      console.log("Sending transaction:", tx);

      // Send transaction
      const txResponse = await wallet.sendTransaction(tx);
      console.log("Transaction sent:", txResponse.hash);

      // Wait for confirmation
      const receipt = await txResponse.wait();
      console.log("Transaction confirmed:", receipt);

      // Build block explorer URL
      const blockExplorerUrl = txData.chain.blockExplorer.transactionUrlTemplate.replace(
        ":hash",
        txResponse.hash
      );

      return {
        success: true,
        txHash: txResponse.hash,
        itemsPurchased: action.items?.length || 0,
        totalCost: ethers.formatEther(txData.value),
        blockExplorerUrl,
      };
    } catch (error) {
      console.error("Transaction error:", error);
      return {
        success: false,
        error: error instanceof Error ? error.message : "Unknown error",
      };
    }
  }

  /**
   * Main function: Execute complete quick buy flow
   */
  static async quickBuy(
    items: NFTItem[],
    privateKey: string,
    rpcUrls: Record<string, string>
  ): Promise<QuickBuyResult> {
    try {
      // Validate private key and get wallet address
      let wallet: ethers.Wallet;
      try {
        wallet = new ethers.Wallet(privateKey);
      } catch (error) {
        throw new Error("Invalid private key");
      }

      const walletAddress = wallet.address;
      console.log("Wallet address:", walletAddress);

      // Step 1: Get checkout quote
      console.log("Step 1: Getting checkout quote...");
      const checkoutResponse = await this.getCheckoutQuote(
        items,
        walletAddress
      );

      if (checkoutResponse.data.buyQuote.itemQuotes.length === 0) {
        throw new Error("No items available for purchase");
      }

      console.log(
        "Checkout quote received:",
        checkoutResponse.data.buyQuote.itemQuotes.length,
        "items"
      );

      // Step 2: Get buy transaction
      console.log("Step 2: Getting transaction data...");
      const buyResponse = await this.getBuyTransaction(
        checkoutResponse,
        walletAddress
      );

      if (buyResponse.data.buyItems.errors.length > 0) {
        throw new Error(
          `Buy errors: ${JSON.stringify(buyResponse.data.buyItems.errors)}`
        );
      }

      console.log("Transaction data received");

      // Step 3: Execute transaction
      console.log("Step 3: Executing transaction...");
      const result = await this.executeTransaction(privateKey, buyResponse, rpcUrls);

      return result;
    } catch (error) {
      console.error("Quick buy error:", error);
      return {
        success: false,
        error: error instanceof Error ? error.message : "Unknown error",
      };
    }
  }
}

