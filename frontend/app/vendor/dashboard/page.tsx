"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { VendorShell } from "@/components/VendorShell";
import { vendorApi, ApiError } from "@/lib/api";

export default function VendorDashboard() {
  const [loads, setLoads] = useState<any[]>([]);
  const [requests, setRequests] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<"loads" | "requests">("loads");

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [loadsData, requestsData] = await Promise.all([
        vendorApi.myLoads(),
        vendorApi.loadRequests(),
      ]);
      setLoads(loadsData.loads || []);
      setRequests(requestsData.requests || []);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't load data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  async function approve(loadId: string, carrierId: string) {
    try {
      await vendorApi.approveRequest(loadId, carrierId);
      fetchData();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to approve");
    }
  }

  async function reject(loadId: string, carrierId: string) {
    try {
      await vendorApi.rejectRequest(loadId, carrierId);
      fetchData();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to reject");
    }
  }

  const pendingRequests = requests.filter((r) => r.status === "pending");

  return (
    <VendorShell>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold font-heading">Dashboard</h1>
        <Link href="/vendor/post" className="btn-primary">
          + Post a Load
        </Link>
      </div>

      <div className="flex gap-2 mb-6">
        <button
          onClick={() => setActiveTab("loads")}
          className={`px-4 py-2 rounded-lg text-sm font-medium ${
            activeTab === "loads" ? "bg-amber/10 text-amber" : "text-white/60 hover:text-white"
          }`}
        >
          My Loads
        </button>
        <button
          onClick={() => setActiveTab("requests")}
          className={`px-4 py-2 rounded-lg text-sm font-medium relative ${
            activeTab === "requests" ? "bg-amber/10 text-amber" : "text-white/60 hover:text-white"
          }`}
        >
          Requests
          {pendingRequests.length > 0 && (
            <span className="ml-2 bg-amber text-ink-950 text-xs font-bold px-1.5 py-0.5 rounded-full">
              {pendingRequests.length}
            </span>
          )}
        </button>
      </div>

      {error && <div className="card border-red-500/30 p-4 mb-4 text-red-400 text-sm">{error}</div>}

      {loading && <p className="text-white/40 text-sm">Loading…</p>}

      {activeTab === "loads" && !loading && (
        <>
          {loads.length === 0 && !error && (
            <p className="text-white/40 text-sm py-12 text-center">You haven&apos;t posted any loads yet.</p>
          )}
          <div className="grid gap-3">
            {loads.map((l) => (
              <div key={l._id} className="card p-5 flex items-center justify-between gap-4 flex-wrap">
                <div>
                  <p className="font-semibold">
                    {l.origin} <span className="text-white/40">→</span> {l.dest}
                  </p>
                  <p className="text-sm text-white/50 mt-1">
                    {l.equipment} · {l.miles} mi · status: {l.status}
                  </p>
                </div>
                <p className="text-amber font-bold text-lg">${l.rate?.toLocaleString()}</p>
              </div>
            ))}
          </div>
        </>
      )}

      {activeTab === "requests" && !loading && (
        <>
          {requests.length === 0 && !error && (
            <p className="text-white/40 text-sm py-12 text-center">No requests yet.</p>
          )}
          <div className="grid gap-3">
            {requests.map((r) => (
              <div key={r._id} className="card p-5">
                <div className="flex items-start justify-between gap-4 flex-wrap mb-3">
                  <div>
                    <p className="font-semibold">
                      {r.origin} <span className="text-white/40">→</span> {r.dest}
                    </p>
                    <p className="text-sm text-white/50 mt-1">
                      {r.equipment} · {r.miles} mi · ${r.rate?.toLocaleString()}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-medium">{r.carrierName}</p>
                    <span className={`text-xs font-semibold px-2 py-0.5 rounded ${
                      r.status === "pending" ? "bg-amber-900/40 text-amber-300" :
                      r.status === "approved" ? "bg-emerald-900/40 text-emerald-300" :
                      "bg-red-900/40 text-red-300"
                    }`}>
                      {r.status}
                    </span>
                  </div>
                </div>
                {r.status === "pending" && (
                  <div className="flex gap-2">
                    <button
                      onClick={() => approve(r.loadId, r.carrierId)}
                      className="flex-1 bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-medium py-2 rounded-lg transition-colors"
                    >
                      Approve
                    </button>
                    <button
                      onClick={() => reject(r.loadId, r.carrierId)}
                      className="flex-1 bg-red-600/50 hover:bg-red-500 text-white text-sm font-medium py-2 rounded-lg transition-colors"
                    >
                      Reject
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </>
      )}
    </VendorShell>
  );
}
