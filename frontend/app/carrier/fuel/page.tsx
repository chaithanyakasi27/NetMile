"use client";
import { useEffect, useState } from "react";
import { CarrierShell } from "@/components/CarrierShell";
import { liveApi, ApiError } from "@/lib/api";
import { useLiveFeed } from "@/lib/useLiveFeed";

export default function FuelPricesPage() {
  const [national, setNational] = useState<any>(null);
  const [byRegion, setByRegion] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  function load() {
    liveApi
      .fuel()
      .then((d) => {
        setNational(d.national);
        setByRegion(d.byRegion || []);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Couldn't load fuel prices."))
      .finally(() => setLoading(false));
  }

  useEffect(load, []);
  useLiveFeed(["fuel_tick"], () => load());

  return (
    <CarrierShell>
      <h1 className="text-2xl font-bold mb-1 font-heading">Fuel Prices</h1>
      <p className="text-white/50 text-sm mb-6 flex items-center gap-2">
        <span className="live-dot" /> Live diesel prices, updates automatically
      </p>

      {error && <div className="card border-red-500/30 p-4 mb-4 text-red-400 text-sm">{error}</div>}
      {loading && <p className="text-white/40 text-sm">Loading…</p>}

      {national && (
        <div className="card p-6 mb-6">
          <p className="text-xs uppercase tracking-wide text-white/40 mb-2">National Average (Diesel)</p>
          <p className="text-4xl font-bold text-amber">${national.pricePerGallon?.toFixed(3)}/gal</p>
        </div>
      )}

      {byRegion.length > 0 && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {byRegion.map((p) => (
            <div key={p._id} className="card p-4">
              <p className="text-sm text-white/50 mb-1">{p.region}</p>
              <p className="text-xl font-semibold">${p.pricePerGallon?.toFixed(3)}/gal</p>
            </div>
          ))}
        </div>
      )}
    </CarrierShell>
  );
}
