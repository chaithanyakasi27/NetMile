"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { VendorShell } from "@/components/VendorShell";
import { vendorApi, ApiError } from "@/lib/api";

const EQUIPMENT = ["Dry Van", "Reefer", "Flatbed", "Step Deck"];

export default function VendorPostLoad() {
  const router = useRouter();
  const [form, setForm] = useState({
    origin: "",
    dest: "",
    equipment: "Dry Van",
    miles: "",
    rate: "",
    pickupDate: "",
    commodity: "Consumer Goods",
    weightLbs: "38000",
  });
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [loading, setLoading] = useState(false);
  const [coverage, setCoverage] = useState<any>(null);
  const [coverageLoading, setCoverageLoading] = useState(false);

  function update(k: string, v: string) {
    setForm((f) => ({ ...f, [k]: v }));
  }

  useEffect(() => {
    if (!form.dest || !form.miles || !form.rate) {
      setCoverage(null);
      return;
    }
    const timer = setTimeout(async () => {
      setCoverageLoading(true);
      try {
        const data = await vendorApi.coverageProbability(
          form.dest,
          form.equipment,
          Number(form.rate),
          Number(form.miles)
        );
        setCoverage(data);
      } catch {
        setCoverage(null);
      } finally {
        setCoverageLoading(false);
      }
    }, 500);
    return () => clearTimeout(timer);
  }, [form.dest, form.equipment, form.rate, form.miles]);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await vendorApi.postLoad({
        origin: form.origin,
        dest: form.dest,
        equipment: form.equipment,
        miles: Number(form.miles),
        rate: Number(form.rate),
        pickupDate: form.pickupDate || "TBD",
        commodity: form.commodity,
        weightLbs: Number(form.weightLbs) || 38000,
      });
      setSuccess(true);
      setTimeout(() => router.push("/vendor/dashboard"), 1200);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't post that load.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <VendorShell>
      <h1 className="text-2xl font-bold mb-6 font-heading">Post a Load</h1>
      <form onSubmit={onSubmit} className="card p-6 max-w-xl space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <input required placeholder="Origin city, e.g. Dallas, TX" className="input-field" value={form.origin} onChange={(e) => update("origin", e.target.value)} />
          <input required placeholder="Destination city" className="input-field" value={form.dest} onChange={(e) => update("dest", e.target.value)} />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <select className="input-field" value={form.equipment} onChange={(e) => update("equipment", e.target.value)}>
            {EQUIPMENT.map((eq) => (
              <option key={eq}>{eq}</option>
            ))}
          </select>
          <input placeholder="Commodity" className="input-field" value={form.commodity} onChange={(e) => update("commodity", e.target.value)} />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <input required type="number" min={1} placeholder="Miles" className="input-field" value={form.miles} onChange={(e) => update("miles", e.target.value)} />
          <input required type="number" min={1} placeholder="Rate ($)" className="input-field" value={form.rate} onChange={(e) => update("rate", e.target.value)} />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <input placeholder="Pickup date (e.g. Jul 28)" className="input-field" value={form.pickupDate} onChange={(e) => update("pickupDate", e.target.value)} />
          <input type="number" placeholder="Weight (lbs)" className="input-field" value={form.weightLbs} onChange={(e) => update("weightLbs", e.target.value)} />
        </div>

        {coverageLoading && <p className="text-white/40 text-xs">Checking coverage...</p>}
        {coverage && (
          <div className="bg-ink-800 rounded-lg p-4 border border-ink-700">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm text-white/60">Coverage Probability</span>
              <span className={`text-lg font-bold ${
                coverage.overall >= 70 ? "text-emerald-400" :
                coverage.overall >= 50 ? "text-amber-400" : "text-red-400"
              }`}>
                {coverage.overall}%
              </span>
            </div>
            <div className="w-full bg-ink-700 rounded-full h-2 mb-3">
              <div
                className={`h-2 rounded-full transition-all ${
                  coverage.overall >= 70 ? "bg-emerald-400" :
                  coverage.overall >= 50 ? "bg-amber-400" : "bg-red-400"
                }`}
                style={{ width: `${coverage.overall}%` }}
              />
            </div>
            <div className="space-y-1">
              {coverage.factors?.map((f: any, i: number) => (
                <div key={i} className="flex items-center justify-between text-xs">
                  <span className="text-white/50">{f.label}</span>
                  <span className="text-white/70">{f.score}%</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {error && <p className="text-red-400 text-sm">{error}</p>}
        {success && <p className="text-amber text-sm">Load posted! Redirecting…</p>}
        <button type="submit" disabled={loading} className="btn-primary w-full">
          {loading ? "Posting…" : "Post Load"}
        </button>
      </form>
    </VendorShell>
  );
}
