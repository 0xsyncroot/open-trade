import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FlashOrder - Lightning Fast NFT Trading",
  description: "FlashOrder: The fastest way to snipe and trade NFTs on OpenSea. Real-time updates, bulk buying, and instant execution.",
  keywords: ["NFT", "OpenSea", "Trading", "FlashOrder", "NFT Sniper", "Bulk Buy"],
  authors: [{ name: "FlashOrder" }],
  openGraph: {
    title: "FlashOrder - Lightning Fast NFT Trading",
    description: "The fastest way to snipe and trade NFTs on OpenSea",
    url: "https://flashorder.fun",
    siteName: "FlashOrder",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

