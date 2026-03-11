"use client";

import { AppLayout } from "@/components/layout/app-layout";

export default function SettingsPage() {
  return (
    <AppLayout>
      <h2 className="text-lg font-semibold text-white">Settings</h2>

      <div className="space-y-4 max-w-2xl">
        {/* API Configuration */}
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
          <h3 className="text-sm font-medium text-white mb-4">API Configuration</h3>
          <div className="space-y-3">
            <div>
              <label className="text-xs text-gray-500 mb-1 block">API Base URL</label>
              <input
                type="text"
                defaultValue="http://localhost:8080"
                className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
              />
            </div>
            <div>
              <label className="text-xs text-gray-500 mb-1 block">WebSocket URL</label>
              <input
                type="text"
                defaultValue="ws://localhost:8080/ws"
                className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
              />
            </div>
          </div>
        </div>

        {/* Trading Preferences */}
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
          <h3 className="text-sm font-medium text-white mb-4">Trading Preferences</h3>
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-sm text-gray-300">Order Confirmation</span>
              <button className="relative w-11 h-6 bg-emerald-500 rounded-full transition-colors">
                <span className="absolute right-1 top-1 w-4 h-4 bg-white rounded-full transition-transform" />
              </button>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-gray-300">Sound Alerts</span>
              <button className="relative w-11 h-6 bg-gray-700 rounded-full transition-colors">
                <span className="absolute left-1 top-1 w-4 h-4 bg-gray-400 rounded-full transition-transform" />
              </button>
            </div>
            <div>
              <label className="text-xs text-gray-500 mb-1 block">Default Order Size (%)</label>
              <input
                type="number"
                defaultValue="10"
                className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
              />
            </div>
          </div>
        </div>

        <button className="px-6 py-2.5 bg-emerald-500 hover:bg-emerald-600 text-white text-sm font-medium rounded-lg transition-colors">
          Save Settings
        </button>
      </div>
    </AppLayout>
  );
}
