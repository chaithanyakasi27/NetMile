"use client";
import { useState } from "react";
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

  function update(k: string, v: string) {
    setForm((f) => ({ ...f, [k]: v }));
  }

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
        {error && <p className="text-red-400 text-sm">{error}</p>}
        {success && <p className="text-amber text-sm">Load posted! Redirecting…</p>}
        <button type="submit" disabled={loading} className="btn-primary w-full">
          {loading ? "Posting…" : "Post Load"}
        </button>
      </form>
    </VendorShell>
  );
}
