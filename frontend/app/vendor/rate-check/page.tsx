"use client";
import { useState } from "react";
import { VendorShell } from "@/components/VendorShell";
import { CityCombobox } from "@/components/CityCombobox";
import { aiApi, ApiError } from "@/lib/api";

const EQUIPMENT = ["Dry Van", "Reefer", "Flatbed", "Step Deck"];

export default function RateCheckPage() {
  const [origin, setOrigin] = useState("");
  const [dest, setDest] = useState("");
  const [equipment, setEquipment] = useState("Dry Van");
  const [miles, setMiles] = useState("");
  const [weight, setWeight] = useState("38000");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{ recommendation: string; market: any } | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function checkRate() {
    if (!origin || !dest || !miles) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await aiApi.rateRecommendation({
        origin,
        dest,
        miles: parseFloat(miles),
        equipment,
        weightLbs: parseFloat(weight),
        pickupDate: "TBD",
      });
      setResult(data);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to get rate recommendation");
    } finally {
      setLoading(false);
    }
  }

  return (
    <VendorShell>
      <h1 className="text-2xl font-bold mb-6 font-heading">AI Rate Recommendation</h1>
      <p className="text-white/60 mb-6">
        Get an AI-estimated fair market rate for any lane before posting a load.
      </p>

      <div className="card p-6 max-w-xl">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
          <div>
            <label className="block text-sm text-white/60 mb-1">Origin</label>
            <CityCombobox value={origin} onChange={setOrigin} placeholder="e.g. Dallas, TX" />
          </div>
          <div>
            <label className="block text-sm text-white/60 mb-1">Destination</label>
            <CityCombobox value={dest} onChange={setDest} placeholder="e.g. Nashville, TN" />
          </div>
          <div>
            <label className="block text-sm text-white/60 mb-1">Equipment</label>
            <select
              value={equipment}
              onChange={(e) => setEquipment(e.target.value)}
              className="w-full rounded-lg bg-ink-800 border border-ink-700 px-3 py-2 text-sm text-white"
            >
              {EQUIPMENT.map((eq) => (
                <option key={eq} value={eq}>{eq}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm text-white/60 mb-1">Miles</label>
            <input
              type="number"
              value={miles}
              onChange={(e) => setMiles(e.target.value)}
              placeholder="e.g. 590"
              className="w-full rounded-lg bg-ink-800 border border-ink-700 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-sm text-white/60 mb-1">Weight (lbs)</label>
            <input
              type="number"
              value={weight}
              onChange={(e) => setWeight(e.target.value)}
              className="w-full rounded-lg bg-ink-800 border border-ink-700 px-3 py-2 text-sm text-white"
            />
          </div>
        </div>

        <button
          onClick={checkRate}
          disabled={loading || !origin || !dest || !miles}
          className="btn-primary w-full"
        >
          {loading ? "Checking..." : "Check Rate"}
        </button>
      </div>

      {error && (
        <div className="mt-4 p-4 rounded-lg bg-red-900/30 border border-red-700 text-red-300 text-sm">
          {error}
        </div>
      )}

      {result && (
        <div className="mt-6 space-y-4 max-w-xl">
          <div className="card p-6">
            <h2 className="text-lg font-semibold mb-3">Recommendation</h2>
            <p className="text-white/80 text-sm leading-relaxed whitespace-pre-line">
              {result.recommendation}
            </p>
          </div>
          {result.market && (
            <div className="card p-6">
              <h2 className="text-lg font-semibold mb-3">Destination Market</h2>
              <div className="grid grid-cols-3 gap-4 text-center">
                <div>
                  <div className="text-2xl font-bold text-amber">{result.market.score}</div>
                  <div className="text-xs text-white/50">Market Score</div>
                </div>
                <div>
                  <div className="text-2xl font-bold text-amber">{result.market.loadsPerDay}</div>
                  <div className="text-xs text-white/50">Loads / Day</div>
                </div>
                <div>
                  <div className="text-2xl font-bold text-amber">${result.market.avgRatePerMile}</div>
                  <div className="text-xs text-white/50">Avg Rate / Mi</div>
                </div>
              </div>
              <p className="text-xs text-white/40 mt-3 text-center">{result.market.description}</p>
            </div>
          )}
        </div>
      )}
    </VendorShell>
  );
}
