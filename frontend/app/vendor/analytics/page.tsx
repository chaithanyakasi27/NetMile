"use client";
import { useEffect, useState } from "react";
import { VendorShell } from "@/components/VendorShell";
import { vendorApi, ApiError } from "@/lib/api";

export default function VendorAnalytics() {
  const [lane, setLane] = useState<any>(null);
  const [spend, setSpend] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([vendorApi.laneAnalytics(), vendorApi.spendAnalytics()])
      .then(([l, s]) => {
        setLane(l);
        setSpend(s);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Couldn't load analytics."));
  }, []);

  return (
    <VendorShell>
      <h1 className="text-2xl font-bold mb-6 font-heading">Lane &amp; Spend Analytics</h1>
      {error && <div className="card border-red-500/30 p-4 mb-4 text-red-400 text-sm">{error}</div>}
      <div className="grid md:grid-cols-2 gap-4">
        <div className="card p-6">
          <h2 className="font-semibold mb-3 font-heading">Lane Analytics</h2>
          <pre className="text-xs text-white/60 whitespace-pre-wrap">{lane ? JSON.stringify(lane, null, 2) : "Loading…"}</pre>
        </div>
        <div className="card p-6">
          <h2 className="font-semibold mb-3 font-heading">Spend Analytics</h2>
          <pre className="text-xs text-white/60 whitespace-pre-wrap">{spend ? JSON.stringify(spend, null, 2) : "Loading…"}</pre>
        </div>
      </div>
    </VendorShell>
  );
}
