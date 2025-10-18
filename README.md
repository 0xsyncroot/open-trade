# OpenSea Quick Trade

A modern, fast NFT trading interface built with Next.js and TailwindCSS that allows you to browse and quick-buy NFTs from OpenSea collections.

## Features

- 🔍 **Collection Search**: Enter OpenSea collection URLs or slugs
- 🔄 **Auto-refresh**: Data automatically refreshes every 2 seconds
- 💳 **Wallet Configuration**: Configure your wallet (private key not stored, lost on refresh)
- ⚡ **Quick Buy**: Fast purchase interface for listed NFTs
- 📊 **Detailed View**: See listing prices, offers, last sales, and rarity rankings
- 🎨 **Modern UI**: Clean, responsive design with TailwindCSS

## Tech Stack

- **Next.js 14** - React framework with App Router
- **TypeScript** - Type safety
- **TailwindCSS** - Styling
- **OpenSea GraphQL API** - Data fetching

## Project Structure

```
src/
├── app/
│   ├── layout.tsx          # Root layout
│   ├── page.tsx            # Main page component
│   └── globals.css         # Global styles
├── components/
│   ├── CollectionInput.tsx # Collection search input
│   ├── NFTCard.tsx         # Individual NFT card
│   ├── NFTGrid.tsx         # Grid layout for NFTs
│   └── WalletConfig.tsx    # Wallet configuration modal
├── hooks/
│   ├── useCollectionItems.ts # Hook for fetching & auto-refresh
│   └── useWallet.ts        # Hook for wallet management
├── services/
│   └── opensea.service.ts  # OpenSea API service
└── types/
    └── opensea.ts          # TypeScript types
```

## Getting Started

### Prerequisites

- Node.js 18+ 
- npm or yarn

### Installation

1. Clone the repository
```bash
cd opensea-trade
```

2. Install dependencies
```bash
npm install
```

3. Run the development server
```bash
npm run dev
```

4. Open [http://localhost:3000](http://localhost:3000) in your browser

## Usage

1. **Search for a collection**: Enter an OpenSea collection URL (e.g., `https://opensea.io/collection/dxterminal`) or just the slug (e.g., `dxterminal`)

2. **Configure wallet** (optional): Click the "Configure Wallet" button in the top-right to enter your private key for quick buying

3. **Browse NFTs**: View listed NFTs sorted by price (ascending)

4. **Quick Buy**: Click the "Quick Buy" button on any NFT card (requires wallet configuration)

## Security Warning

⚠️ **IMPORTANT**: 
- Your private key is NOT stored anywhere (not in localStorage, cookies, or any database)
- The private key only exists in memory and will be lost on page refresh
- Never share your private key with anyone
- This is for educational purposes only

## Current Implementation Status

✅ **Completed:**
- Collection search with URL parsing
- OpenSea API integration
- Auto-refresh every 2 seconds
- NFT grid display with detailed information
- Wallet configuration UI
- **REAL Quick Buy Implementation** with blockchain transactions
- **Bulk Buy Toolbar** - Buy multiple NFTs at once
- Transaction modal with status tracking
- Block explorer integration
- Ethers v6 integration for transaction execution

## API Reference

The app uses OpenSea's GraphQL API:
- **Endpoint**: `https://gql.opensea.io/graphql`
- **Query**: `CollectionItemsListQuery`
- **No API key required** for public data

## License

MIT

## Disclaimer

This project is for educational purposes only. Use at your own risk. Always verify transactions before executing them.

