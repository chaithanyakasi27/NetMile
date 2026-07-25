"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { VendorShell } from "@/components/VendorShell";
import { vendorApi, ApiError } from "@/lib/api";

export default function VendorDashboard() {
  const [loads, setLoads] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    vendorApi
      .myLoads()
      .then((d) => setLoads(d.loads || []))
      .catch((err) => setError(err instanceof ApiError ? err.message : "Couldn't load your posts."))
      .finally(() => setLoading(false));
  }, []);

  return (
    <VendorShell>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold font-heading">My Posted Loads</h1>
        <Link href="/vendor/post" className="btn-primary">
          + Post a Load
        </Link>
      </div>
      {loading && <p className="text-white/40 text-sm">Loading…</p>}
      {error && <div className="card border-red-500/30 p-4 mb-4 text-red-400 text-sm">{error}</div>}
      {!loading && loads.length === 0 && !error && (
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
    </VendorShell>
  );
}
