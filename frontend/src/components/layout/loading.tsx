"use client";

import { cn } from "@/lib/utils";

interface LoadingSpinnerProps {
  size?: "sm" | "md" | "lg";
  className?: string;
}

export function LoadingSpinner({ size = "md", className }: LoadingSpinnerProps) {
  const sizes = { sm: "h-4 w-4", md: "h-6 w-6", lg: "h-10 w-10" };
  return (
    <div
      className={cn(
        "animate-spin rounded-full border-2 border-gray-700 border-t-emerald-400",
        sizes[size],
        className
      )}
    />
  );
}

interface LoadingCardProps {
  message?: string;
}

export function LoadingCard({ message = "Loading..." }: LoadingCardProps) {
  return (
    <div className="flex flex-col items-center justify-center p-8 bg-gray-900 rounded-xl border border-gray-800">
      <LoadingSpinner size="lg" className="mb-3" />
      <p className="text-xs text-gray-500">{message}</p>
    </div>
  );
}

export function LoadingOverlay() {
  return (
    <div className="absolute inset-0 z-10 flex items-center justify-center bg-gray-950/60 rounded-xl">
      <LoadingSpinner size="lg" />
    </div>
  );
}

interface ErrorCardProps {
  message: string;
  onRetry?: () => void;
}

export function ErrorCard({ message, onRetry }: ErrorCardProps) {
  return (
    <div className="flex flex-col items-center justify-center p-8 bg-gray-900 rounded-xl border border-red-900/30">
      <p className="text-sm text-red-400 mb-3">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="px-4 py-2 bg-gray-800 hover:bg-gray-700 text-gray-300 text-sm rounded-lg transition-colors"
        >
          Retry
        </button>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Skeleton components for loading states
// ---------------------------------------------------------------------------

export function SkeletonLine({ className }: { className?: string }) {
  return (
    <div className={cn("h-4 bg-gray-800 rounded animate-pulse", className)} />
  );
}

export function SkeletonCard() {
  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-5 space-y-3">
      <SkeletonLine className="w-1/3 h-3" />
      <SkeletonLine className="w-2/3 h-6" />
      <SkeletonLine className="w-1/2 h-3" />
    </div>
  );
}

export function SkeletonTable({ rows = 5 }: { rows?: number }) {
  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-4 space-y-3">
      <SkeletonLine className="w-1/4 h-4" />
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex gap-4">
          <SkeletonLine className="flex-1" />
          <SkeletonLine className="w-20" />
          <SkeletonLine className="w-16" />
          <SkeletonLine className="w-24" />
        </div>
      ))}
    </div>
  );
}

export function SkeletonChart() {
  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
      <SkeletonLine className="w-1/4 h-4 mb-4" />
      <div className="h-64 bg-gray-800/50 rounded animate-pulse" />
    </div>
  );
}

interface EmptyStateProps {
  message: string;
  action?: { label: string; onClick: () => void };
}

export function EmptyState({ message, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center">
      <p className="text-sm text-gray-500 mb-3">{message}</p>
      {action && (
        <button
          onClick={action.onClick}
          className="px-4 py-2 bg-emerald-500 hover:bg-emerald-600 text-white text-sm font-medium rounded-lg transition-colors"
        >
          {action.label}
        </button>
      )}
    </div>
  );
}
