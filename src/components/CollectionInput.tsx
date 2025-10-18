"use client";

import { useState } from "react";
import { OpenSeaService } from "@/services/opensea.service";

interface CollectionInputProps {
  onSubmit: (slug: string) => void;
  loading: boolean;
}

export function CollectionInput({ onSubmit, loading }: CollectionInputProps) {
  const [input, setInput] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;

    const slug = OpenSeaService.extractCollectionSlug(input);
    onSubmit(slug);
  };

  const popularCollections = [
    { slug: "dxterminal", label: "DXTerminal" },
    { slug: "boredapeyachtclub", label: "BAYC" },
    { slug: "azuki", label: "Azuki" },
    { slug: "pudgypenguins", label: "Pudgy" },
    { slug: "milady", label: "Milady" },
  ];

  return (
    <div className="w-full max-w-3xl">
      <form onSubmit={handleSubmit} className="w-full">
        <div className="relative">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Collection slug or URL"
            className="w-full px-4 py-3 pr-28 bg-[var(--bg-secondary)] border border-[var(--border-color)] rounded-lg text-white placeholder-[var(--text-tertiary)] focus:border-[var(--accent-primary)] transition-all text-sm"
            disabled={loading}
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className={`absolute right-2 top-1/2 -translate-y-1/2 px-5 py-2 rounded-lg text-sm font-bold transition-all ${
              loading || !input.trim()
                ? "bg-[var(--bg-tertiary)] text-[var(--text-tertiary)] cursor-not-allowed"
                : "accent-gradient text-white hover:opacity-90"
            }`}
          >
            {loading ? "..." : "Search"}
          </button>
        </div>
      </form>

      {/* Quick Select */}
      <div className="mt-3 flex items-center gap-2 flex-wrap">
        <span className="text-xs text-[var(--text-tertiary)]">Quick:</span>
        {popularCollections.map(({ slug, label }) => (
          <button
            key={slug}
            type="button"
            onClick={() => {
              setInput(slug);
              onSubmit(slug);
            }}
            className="px-2.5 py-1 bg-[var(--bg-tertiary)] hover:bg-[var(--bg-hover)] text-[var(--text-secondary)] hover:text-[var(--accent-primary)] rounded text-xs font-medium transition-all"
          >
            {label}
          </button>
        ))}
      </div>
    </div>
  );
}
