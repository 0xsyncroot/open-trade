import { useState, useEffect, useCallback, useRef } from "react";
import { NFTItem } from "@/types/opensea";
import { OpenSeaService } from "@/services/opensea.service";

interface UseCollectionItemsResult {
  items: NFTItem[];
  loading: boolean;
  loadingMore: boolean;
  error: string | null;
  hasMore: boolean;
  fetchItems: (slug: string) => Promise<void>;
  loadMore: () => Promise<void>;
}

export function useCollectionItems(
  autoRefreshInterval: number = 2000
): UseCollectionItemsResult {
  const [items, setItems] = useState<NFTItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentSlug, setCurrentSlug] = useState<string | null>(null);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(true);
  const abortControllerRef = useRef<AbortController | null>(null);

  const fetchItems = useCallback(async (slug: string) => {
    if (!slug) {
      setError("Collection slug is required");
      return;
    }

    // Cancel previous request
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }

    // Create new abort controller
    abortControllerRef.current = new AbortController();

    setLoading(true);
    setError(null);
    setCurrentSlug(slug);
    setNextCursor(null);
    setHasMore(true);

    try {
      const response = await OpenSeaService.fetchCollectionItems({
        collectionSlug: slug,
        limit: 100,
        sort: {
          by: "PRICE",
          direction: "ASC",
        },
      });

      // Validate response structure
      if (!response?.data?.collectionItems) {
        throw new Error("Invalid API response: missing collectionItems data");
      }

      const newItems = response.data.collectionItems.items || [];
      const cursor = response.data.collectionItems.nextPageCursor;
      
      setItems(newItems);
      setNextCursor(cursor);
      setHasMore(!!cursor && newItems.length === 100);
    } catch (err) {
      // Ignore abort errors
      if (err instanceof Error && err.name === 'AbortError') {
        return;
      }
      console.error("Fetch items error:", err);
      setError(err instanceof Error ? err.message : "An error occurred");
      setItems([]);
      setHasMore(false);
    } finally {
      setLoading(false);
    }
  }, []);

  const loadMore = useCallback(async () => {
    if (!currentSlug || !nextCursor || loadingMore || !hasMore) {
      return;
    }

    setLoadingMore(true);
    setError(null);

    try {
      const response = await OpenSeaService.fetchCollectionItems({
        collectionSlug: currentSlug,
        limit: 100,
        cursor: nextCursor,
        sort: {
          by: "PRICE",
          direction: "ASC",
        },
      });

      // Validate response structure
      if (!response?.data?.collectionItems) {
        throw new Error("Invalid API response: missing collectionItems data");
      }

      const newItems = response.data.collectionItems.items || [];
      const cursor = response.data.collectionItems.nextPageCursor;
      
      setItems(prev => [...prev, ...newItems]);
      setNextCursor(cursor);
      setHasMore(!!cursor && newItems.length === 100);
    } catch (err) {
      console.error("Load more error:", err);
      setError(err instanceof Error ? err.message : "Failed to load more items");
      setHasMore(false);
    } finally {
      setLoadingMore(false);
    }
  }, [currentSlug, nextCursor, loadingMore, hasMore]);

  // Auto-refresh effect
  useEffect(() => {
    if (!currentSlug) return;

    const interval = setInterval(() => {
      fetchItems(currentSlug);
    }, autoRefreshInterval);

    return () => {
      clearInterval(interval);
      // Cancel any pending request on unmount
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
    };
  }, [currentSlug, autoRefreshInterval, fetchItems]);

  return {
    items,
    loading,
    loadingMore,
    error,
    hasMore,
    fetchItems,
    loadMore,
  };
}

