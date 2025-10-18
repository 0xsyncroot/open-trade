/**
 * Utility functions for handling OpenSea pagination cursors
 * 
 * Cursor format: base64 encoded JSON array [price, id]
 * Example: "WzAuOTYsImM0ZTJlODVhLTgwNjEtM2UzMS04MTU2LTkzNjM4NzM0Y2RkYyJd"
 * Decodes to: [0.96, "c4e2e85a-8061-3e31-8156-93638734cddc"]
 */

export interface CursorData {
  price: number;
  id: string;
}

/**
 * Decode a base64 cursor string to get price and ID
 */
export function decodeCursor(cursor: string): CursorData | null {
  try {
    const decoded = atob(cursor);
    const [price, id] = JSON.parse(decoded);
    return { price, id };
  } catch (error) {
    console.error("Failed to decode cursor:", error);
    return null;
  }
}

/**
 * Encode price and ID into a base64 cursor string
 */
export function encodeCursor(price: number, id: string): string {
  const data = [price, id];
  const json = JSON.stringify(data);
  return btoa(json);
}

/**
 * Create a cursor from the last item in a list
 * Uses the item's price and ID to generate the next page cursor
 */
export function createCursorFromItem(item: any): string | null {
  try {
    // Get price from bestListing
    const price = item.bestListing?.pricePerItem?.token?.unit;
    const id = item.id;
    
    if (price !== undefined && id) {
      return encodeCursor(price, id);
    }
    
    return null;
  } catch (error) {
    console.error("Failed to create cursor from item:", error);
    return null;
  }
}

