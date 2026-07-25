"use client";
import { useEffect, useState } from "react";
import { CarrierShell } from "@/components/CarrierShell";
import { TripPanel } from "@/components/TripPanel";
import { carrierApi, ApiError } from "@/lib/api";

const STATUS_STYLE: Record<string, string> = {
  booked: "bg-blue-100 text-blue-900",
  loading: "bg-amber-100 text-amber-900",
  in_transit: "bg-amber-100 text-amber-900",
  arrived: "bg-amber-100 text-amber-900",
  unloading: "bg-amber-100 text-amber-900",
  delivered: "bg-emerald-100 text-emerald-900",
};
const STATUS_LABEL: Record<string, string> = {
  booked: "Booked",
  loading: "Loading",
  in_transit: "In transit",
  arrived: "Arrived",
  unloading: "Unloading",
  delivered: "Delivered",
};

export default function CarrierBooked() {
  const [loads, setLoads] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tripLoad, setTripLoad] = useState<any>(null);

  function refresh() {
    carrierApi
      .bookedLoads()
      .then((d) => setLoads(d.loads || []))
      .catch((err) => setError(err instanceof ApiError ? err.message : "Couldn't load your trips."))
      .finally(() => setLoading(false));
  }

  useEffect(refresh, []);

  const activeCount = loads.filter((l) => l.status !== "delivered").length;

  return (
    <CarrierShell>
      <h1 className="text-2xl font-bold mb-4">My Loads</h1>

      {!loading && loads.length > 0 && !error && (
        <div className="bg-emerald-100 border border-emerald-300 rounded-xl px-4 py-2.5 mb-5 text-sm text-emerald-900 font-medium">
          {loads.length} load{loads.length !== 1 ? "s" : ""} booked under your account
          {activeCount > 0 && ` · ${activeCount} active`}
        </div>
      )}

      {loading && <p className="text-white/40 text-sm">Loading…</p>}
      {error && <div className="card border-red-500/30 p-4 mb-4 text-red-400 text-sm">{error}</div>}
      {!loading && loads.length === 0 && !error && (
        <p className="text-white/40 text-sm py-12 text-center">No booked loads yet — head to the Load Board.</p>
      )}

      <div className="grid gap-3">
        {loads.map((l) => (
          <div key={l._id} className="card p-4">
            <div className="flex items-center justify-between gap-4 flex-wrap">
              <div>
                <span className={`inline-block text-[11px] font-semibold px-2 py-0.5 rounded-md mb-1.5 ${STATUS_STYLE[l.status] || "bg-ink-800 text-white/60"}`}>
                  {STATUS_LABEL[l.status] || l.status}
                </span>
                <p className="font-semibold">
                  {l.origin} <span className="text-white/40">→</span> {l.dest}
                </p>
                <p className="text-sm text-white/50 mt-1">
                  {l.equipment} · {l.miles} mi · pickup {l.pickupDate}
                </p>
              </div>
              <div className="text-right">
                <p className="text-amber font-bold text-lg">${l.rate?.toLocaleString()}</p>
                {l.netPerMile != null && <p className="text-xs text-white/40">net</p>}
              </div>
            </div>
            <button
              onClick={() => setTripLoad(l)}
              className="text-amber text-sm font-medium hover:underline mt-3"
            >
              View details / {l.status === "booked" ? "start trip" : "manage"} →
            </button>
          </div>
        ))}
      </div>

      {tripLoad && (
        <TripPanel
          load={tripLoad}
          onClose={() => setTripLoad(null)}
          onChanged={refresh}
        />
      )}
    </CarrierShell>
  );
}
