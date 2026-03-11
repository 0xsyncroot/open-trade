"use client";

import { AppLayout } from "@/components/layout/app-layout";
import { AlertsPanel } from "@/components/alerts/alerts-panel";

export default function AlertsPage() {
  return (
    <AppLayout>
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-white">Alert Management</h2>
        <button className="px-4 py-2 bg-emerald-500 hover:bg-emerald-600 text-white text-sm font-medium rounded-lg transition-colors">
          + New Alert
        </button>
      </div>
      <AlertsPanel />
    </AppLayout>
  );
}
