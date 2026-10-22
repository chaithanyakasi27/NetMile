"use client";
import { useEffect, useState } from "react";
import { VendorShell } from "@/components/VendorShell";
import { vendorApi, ApiError } from "@/lib/api";

export default function CarriersPage() {
  const [carriers, setCarriers] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    vendorApi.carriers()
      .then((d) => setCarriers(d.carriers || []))
      .catch((e) => setError(e instanceof ApiError ? e.message : "Failed to load carriers"))
      .finally(() => setLoading(false));
  }, []);

  const filtered = carriers.filter((c) =>
    c.name?.toLowerCase().includes(search.toLowerCase())
  );

  async function invite(carrierId: string, name: string) {
    try {
      await vendorApi.inviteCarrier(carrierId);
      setMessage(`Invite sent to ${name}`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to send invite");
    }
  }

  return (
    <VendorShell>
      <h1 className="text-2xl font-bold mb-6 font-heading">Carrier Marketplace</h1>
      <p className="text-white/60 mb-6">
        Browse available carriers, invite them to your network, or tender loads directly.
      </p>

      <input
        type="text"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Search carriers..."
        className="w-full max-w-md rounded-lg bg-ink-800 border border-ink-700 px-3 py-2 text-sm text-white mb-6"
      />

      {message && (
        <div className="mb-4 p-3 rounded-lg bg-emerald-900/30 border border-emerald-700 text-emerald-300 text-sm">
          {message}
        </div>
      )}

      {error && (
        <div className="mb-4 p-3 rounded-lg bg-red-900/30 border border-red-700 text-red-300 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-white/50">Loading carriers...</p>
      ) : filtered.length === 0 ? (
        <p className="text-white/50">No carriers found.</p>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filtered.map((c) => (
            <div key={c._id} className="card p-5">
              <div className="flex items-start justify-between mb-3">
                <div>
                  <h3 className="font-semibold text-lg">{c.name}</h3>
                  <p className="text-xs text-white/50">{c.trucks} trucks</p>
                </div>
                <span className={`text-xs font-semibold px-2 py-1 rounded ${
                  c.grade === "A" || c.grade === "A+" ? "bg-emerald-900/40 text-emerald-300" :
                  c.grade === "B" ? "bg-amber-900/40 text-amber-300" :
                  "bg-red-900/40 text-red-300"
                }`}>
                  Grade {c.grade}
                </span>
              </div>
              <div className="grid grid-cols-3 gap-3 text-center mb-4">
                <div>
                  <div className="text-sm font-semibold text-amber">{c.onTimePct}%</div>
                  <div className="text-xs text-white/50">On-Time</div>
                </div>
                <div>
                  <div className="text-sm font-semibold text-amber">{c.acceptRatePct}%</div>
                  <div className="text-xs text-white/50">Acceptance</div>
                </div>
                <div>
                  <div className="text-sm font-semibold text-amber">{c.safetyScore}</div>
                  <div className="text-xs text-white/50">Safety</div>
                </div>
              </div>
              <div className="flex items-center justify-between text-xs text-white/50 mb-4">
                <span>${c.avgRatePerMile}/mi avg rate</span>
                <span>{c.tenderAcceptProbability}% tender prob.</span>
              </div>
              <button
                onClick={() => invite(c._id, c.name)}
                className="btn-primary w-full text-sm"
              >
                Invite to Network
              </button>
            </div>
          ))}
        </div>
      )}
    </VendorShell>
  );
}
