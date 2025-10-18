import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "OpenSea Quick Trade",
  description: "Fast NFT trading interface with auto-refresh",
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

