# ⚡ FlashOrder

**Lightning Fast NFT Trading on OpenSea**

FlashOrder is a modern, high-performance NFT trading interface built with Next.js that allows you to snipe and trade NFTs at lightning speed. Real-time updates, bulk buying, and instant execution.

🌐 **Live at**: [flashorder.fun](https://flashorder.fun)

## ✨ Features

- 🔍 **Collection Search**: Enter OpenSea collection URLs or slugs
- 🔄 **Real-time Updates**: Auto-refresh every 2 seconds for the latest listings
- ⚡ **Lightning Fast Execution**: Quick buy with optimized transaction flow
- 💰 **Bulk Buying**: Purchase multiple NFTs in a single transaction
- 📊 **Live Stats**: Floor price, listing count, and ETH price tracking
- 🎯 **Smart Filtering**: Only show buyable items, sorted by price
- 🔐 **Secure Wallet**: Private keys never stored, RPC URLs persisted
- 📱 **Responsive Design**: Works perfectly on desktop and mobile
- 🎨 **Modern UI**: Clean, fast interface with TailwindCSS

## 🚀 Quick Start

### Prerequisites

- Node.js 18+ 
- npm or yarn

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/flashorder.git
cd flashorder

# Install dependencies
npm install

# Run development server
npm run dev

# Open http://localhost:3000
```

### Build for Production

```bash
npm run build
npm start
```

## 📖 Usage Guide

### 1. Search for Collections
Enter an OpenSea collection URL or slug:
```
https://opensea.io/collection/dxterminal
or
dxterminal
```

### 2. Configure Wallet
Click "Configure Wallet" button:
- Enter your private key
- Configure custom RPC URLs (optional)
- RPCs are saved to localStorage for convenience

### 3. Browse & Buy
- View NFTs sorted by price (lowest first)
- See floor price, listing count, and stats
- Click any NFT to view on OpenSea
- Click "Buy" or hover for "⚡ Quick Buy"

### 4. Bulk Buying
- Select multiple NFTs using the bulk buy toolbar
- Choose quantity (1-50 items)
- Execute all purchases in one transaction
- Track progress in real-time

## 🏗️ Tech Stack

- **Next.js 14** - React framework with App Router
- **TypeScript** - Type safety
- **TailwindCSS** - Modern styling
- **Ethers.js v6** - Blockchain interactions
- **OpenSea GraphQL API** - Real-time NFT data

## 📁 Project Structure

```
src/
├── app/
│   ├── layout.tsx              # Root layout with metadata
│   ├── page.tsx                # Main trading interface
│   └── globals.css             # Global styles & theme
├── components/
│   ├── CollectionInput.tsx     # Collection search
│   ├── NFTCard.tsx             # NFT card with quick buy
│   ├── NFTGrid.tsx             # Grid with infinite scroll
│   ├── WalletConfig.tsx        # Wallet & RPC configuration
│   ├── BulkBuyToolbar.tsx      # Bulk purchase interface
│   └── TransactionModal.tsx    # Transaction status modal
├── hooks/
│   ├── useCollectionItems.ts   # NFT fetching with pagination
│   ├── useWallet.ts            # Wallet & RPC management
│   ├── useEthPrice.ts          # ETH price tracking
│   └── useWalletBalance.ts     # Balance checking
├── services/
│   ├── opensea.service.ts      # OpenSea API integration
│   ├── quickbuy.service.ts     # Transaction execution
│   └── price.service.ts        # Price formatting
└── types/
    ├── opensea.ts              # OpenSea types
    └── config.ts               # Configuration types
```

## 🔐 Security

### Private Keys
- ⚠️ **Never stored** in localStorage, cookies, or any database
- Only exists in memory during your session
- Lost on page refresh (by design)
- Use a dedicated trading wallet with limited funds

### RPC URLs
- ✅ Saved to localStorage with prefix `_flashorder_rpc_urls`
- Persisted across sessions for convenience
- Can be reset to defaults anytime
- No sensitive data

### Best Practices
1. Use a dedicated wallet for trading
2. Keep limited funds in trading wallet
3. Verify all transactions before signing
4. Use trusted RPC endpoints
5. Never share your private key

## 🎯 Features Breakdown

### Real-time Updates
- Auto-refresh every 2 seconds
- Instant price updates
- Live floor price tracking
- ETH price from CoinGecko

### Pagination & Infinite Scroll
- Load 100 items per page
- Automatic load more on scroll
- Cursor-based pagination
- Smooth UX with loading states

### Smart Filtering
- Only show buyable items
- Filter out compromised NFTs
- Filter out disabled trading
- Sort by price (ascending)

### Transaction Handling
- OpenSea GraphQL checkout flow
- Ethers.js transaction execution
- Gas estimation & buffering
- Block explorer integration
- Success/error handling

## 🌐 API Reference

### OpenSea GraphQL API
- **Endpoint**: `https://gql.opensea.io/graphql`
- **Query**: `CollectionItemsListQuery`
- **No API key required** for public data
- Rate limit: ~400 requests per period

### Supported Chains
- Ethereum
- Base
- Polygon
- Arbitrum
- Optimism
- Avalanche
- BSC

## 🛠️ Configuration

### Default RPC URLs
```typescript
{
  ethereum: "https://eth.llamarpc.com",
  base: "https://mainnet.base.org",
  polygon: "https://polygon-rpc.com",
  arbitrum: "https://arb1.arbitrum.io/rpc",
  optimism: "https://mainnet.optimism.io",
  avalanche: "https://api.avax.network/ext/bc/C/rpc",
  bsc: "https://bsc-dataseed.binance.org"
}
```

### Customization
- Change RPC URLs in Wallet Config
- Adjust auto-refresh interval in code
- Modify items per page (currently 100)
- Customize UI colors in globals.css

## 📊 Performance

- **Initial Load**: ~1-2s for 100 items
- **Load More**: ~0.5-1s per page
- **Auto-refresh**: 2s interval
- **Transaction**: ~10-30s depending on network

## 🐛 Troubleshooting

### Common Issues

**Items not loading?**
- Check collection slug is correct
- Verify OpenSea API is accessible
- Check browser console for errors

**Transaction failed?**
- Ensure sufficient balance
- Check gas price settings
- Verify RPC URL is working
- Try different RPC endpoint

**Scroll load not working?**
- Check browser console for logs
- Verify hasMore state is true
- Ensure element is visible

## 📝 License

MIT License - See LICENSE file for details

## ⚠️ Disclaimer

**For educational purposes only.**

- Use at your own risk
- Always verify transactions
- Never invest more than you can afford to lose
- This is not financial advice
- No warranty or guarantee provided

## 🤝 Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## 📧 Contact

- Website: [flashorder.fun](https://flashorder.fun)
- Issues: GitHub Issues

---

**Built with ⚡ by FlashOrder Team**

*Trade faster. Trade smarter. Trade with FlashOrder.*
