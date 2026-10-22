"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CarrierShell } from "@/components/CarrierShell";
import { CityCombobox } from "@/components/CityCombobox";
import { LoadCard } from "@/components/LoadCard";
import { LoadDetailModal } from "@/components/LoadDetailModal";
import { carrierApi, ApiError } from "@/lib/api";
import { useLiveFeed } from "@/lib/useLiveFeed";
import { findBookingConflict, type BookedLoad } from "@/lib/availability";
import { useToast } from "@/components/ToastProvider";
import { Costs, DEFAULT_COSTS, regionalDefaults } from "@/lib/regionalCosts";

const EQUIPMENT_OPTIONS = ["Any", "Dry Van", "Reefer", "Flatbed", "Step Deck"];
const TRIP_TYPES = ["Any", "One-way", "Round trip"];
const SHOW_OPTIONS = [5, 10, 15, 20, 999] as const;

type Load = {
  _id: string;
  loadRef: string;
  origin: string;
  dest: string;
  equipment: string;
  pickupDate: string;
  deliveryDeadline?: string;
  miles: number;
  rate: number;
  net?: number;
  netPerMile?: number;
  marginPct?: number;
  deadheadMiles?: number;
  deadheadCost?: number;
  loadedCost?: number;
  requirements?: string[];
  market?: { score: number };
  broker: string;
};

export default function CarrierDashboard() {
  const toast = useToast();
  const [origin, setOrigin] = useState("Dallas, TX");
  const [destination, setDestination] = useState("");
  const [startDate, setStartDate] = useState("");
  const [returnDate, setReturnDate] = useState("");
  const [equipment, setEquipment] = useState("Any");
  const [tripType, setTripType] = useState("Any");
  const [costs, setCosts] = useState<Costs>(() => regionalDefaults("Dallas, TX"));
  const [costsAutoApplied, setCostsAutoApplied] = useState(true);
  const [showCosts, setShowCosts] = useState(false);
  const [showCount, setShowCount] = useState<number>(10);

  const [loads, setLoads] = useState<Load[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [selectedLoadId, setSelectedLoadId] = useState<string | null>(null);
  const [detailLoad, setDetailLoad] = useState<Load | null>(null);
  const [activeBookings, setActiveBookings] = useState<BookedLoad[]>([]);
  const [showManage, setShowManage] = useState(false);
  const searchedOnce = useRef(false);

  useEffect(() => {
    refreshActiveBookings();
  }, []);

  // bookedLoads() is the single source of truth for active bookings — no
  // localStorage cache to merge in. Every refresh replaces state with
  // whatever the API currently reports.
  const refreshActiveBookings = useCallback(async () => {
    try {
      const { loads: booked } = await carrierApi.bookedLoads();
      setActiveBookings(booked);
    } catch {
      // API unreachable — leave existing state as-is rather than
      // wiping out known conflicts.
    }
  }, []);

  const costPerMile = useMemo(
    () => Object.values(costs).reduce((sum, v) => sum + (Number(v) || 0), 0),
    [costs]
  );

  const runSearch = useCallback(
    async (silently = false) => {
      if (!silently) setLoading(true);
      setError(null);
      try {
        const data = await carrierApi.searchLoads(origin, equipment, costs, showCount);
        setLoads(data.loads || []);
        setLastUpdated(new Date());
        if (!silently) {
          toast(`Found ${data.loads?.length ?? 0} loads from ${origin}${destination ? ` to ${destination}` : ""}.`);
        }
        // Refresh active bookings every time loads update so conflict badges
        // are always in sync — covers page load, manual search, and the
        // auto-refresh live tick.
        refreshActiveBookings();
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Couldn't load the board.");
      } finally {
        setLoading(false);
      }
    },
    [origin, equipment, costs, showCount, refreshActiveBookings]
  );

  useEffect(() => {
    if (!searchedOnce.current) {
      searchedOnce.current = true;
      runSearch();
    }
  }, [runSearch]);

  useLiveFeed(
    ["loads_tick"],
    useCallback(() => {
      if (autoRefresh) runSearch(true);
    }, [autoRefresh, runSearch])
  );

  // Client-side filters the backend doesn't support natively: destination
  // text match and a loose pickup-date range check against "MMM d" strings.
  const filteredLoads = useMemo(() => {
    let result = loads;
    if (destination.trim()) {
      const q = destination.trim().toLowerCase();
      result = result.filter((l) => l.dest.toLowerCase().includes(q));
    }
    if (startDate || returnDate) {
      const year = new Date().getFullYear();
      const start = startDate ? new Date(startDate) : null;
      const end = returnDate ? new Date(returnDate) : null;
      result = result.filter((l) => {
        const parsed = new Date(`${l.pickupDate} ${year}`);
        if (isNaN(parsed.getTime())) return true; // don't drop unparsable dates
        if (start && parsed < start) return false;
        if (end && parsed > end) return false;
        return true;
      });
    }
    return result;
  }, [loads, destination, startDate, returnDate]);

  const loadsWithBlockInfo = useMemo(
    () =>
      filteredLoads.map((l) => ({
        load: l,
        blockedBy: findBookingConflict(l.pickupDate, l.deliveryDeadline, activeBookings),
      })),
    [filteredLoads, activeBookings]
  );
  const blockedLoadCount = loadsWithBlockInfo.filter((x) => x.blockedBy).length;
  // Same single best non-conflicting load is suggested on every blocked
  // card, matching the reference design — ranked by approximate net profit.
  const approxNet = (l: Load) => (l.marginPct != null ? Math.round((l.rate * l.marginPct) / 100) : l.rate);
  const bestAlternative = loadsWithBlockInfo
    .filter((x) => !x.blockedBy)
    .map((x) => x.load)
    .sort((a, b) => approxNet(b) - approxNet(a))[0];

  async function book(loadId: string) {
    try {
      await carrierApi.bookLoad(loadId, costs);
      const bookedLoad = loads.find((l) => l._id === loadId);
      setLoads((prev) => prev.filter((l) => l._id !== loadId));
      // Append the newly booked load to active bookings immediately so
      // remaining load cards update their conflict badges right away,
      // without waiting for a full API round-trip.
      if (bookedLoad) {
        setActiveBookings((prev) => [
          ...prev.filter((b) => b.loadRef !== bookedLoad.loadRef),
          { ...(bookedLoad as any), status: "booked" },
        ]);
      }
      refreshActiveBookings();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't book that load.");
    }
  }

  function updateCost(k: keyof Costs, v: string) {
    setCosts((c) => ({ ...c, [k]: Number(v) || 0 }));
    setCostsAutoApplied(false);
  }

  function handleOriginChange(v: string) {
    setOrigin(v);
    if (costsAutoApplied) setCosts(regionalDefaults(v));
  }

  function resetToRegionalDefaults() {
    setCosts(regionalDefaults(origin));
    setCostsAutoApplied(true);
  }

  return (
    <CarrierShell>
      <div className="flex items-center justify-between mb-6 flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-bold font-heading">Live Load Board</h1>
          <p className="text-white/50 text-sm mt-1 flex items-center gap-2">
            <span className={`live-dot ${autoRefresh ? "" : "opacity-30"}`} />
            {autoRefresh ? "Auto-refreshing" : "Auto-refresh paused"}
            {lastUpdated && ` · updated ${lastUpdated.toLocaleTimeString()}`}
          </p>
        </div>
        <label className="flex items-center gap-2 text-sm text-white/60 cursor-pointer">
          <input type="checkbox" checked={autoRefresh} onChange={(e) => setAutoRefresh(e.target.checked)} className="accent-amber" />
          Auto-refresh
        </label>
      </div>

      {activeBookings.length > 0 && (
        <div className="banner-amber rounded-xl px-4 py-2.5 mb-4 flex items-center justify-between flex-wrap gap-2 text-sm">
          <span className="flex items-center gap-2">
            <span className="live-dot" />
            <b className="banner-title">
              {activeBookings.length} active booking{activeBookings.length > 1 ? "s" : ""}
            </b>
            <span className="banner-sub">· {blockedLoadCount} loads unavailable</span>
          </span>
          <button onClick={() => setShowManage(true)} className="banner-title hover:underline font-medium">
            Manage →
          </button>
        </div>
      )}

      {/* ── Filter panel ─────────────────────────────────────────── */}
      <div className="card p-5 mb-6">
        <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-5">
          <Field label="Your Location">
            <CityCombobox value={origin} onChange={handleOriginChange} placeholder="e.g. Dallas, TX" />
          </Field>
          <Field label="Target Destination">
            <CityCombobox value={destination} onChange={setDestination} placeholder="e.g. Houston, TX (optional)" />
          </Field>
          <Field label="Start Date">
            <input type="date" className="input-field" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </Field>
          <Field label="Return Date">
            <input type="date" className="input-field" value={returnDate} onChange={(e) => setReturnDate(e.target.value)} />
          </Field>
          <Field label="Equipment">
            <select className="input-field" value={equipment} onChange={(e) => setEquipment(e.target.value)}>
              {EQUIPMENT_OPTIONS.map((eq) => (
                <option key={eq}>{eq}</option>
              ))}
            </select>
          </Field>
          <Field label="Trip Type">
            <select className="input-field" value={tripType} onChange={(e) => setTripType(e.target.value)}>
              {TRIP_TYPES.map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
          </Field>
          <Field label="Show">
            <select className="input-field" value={showCount} onChange={(e) => setShowCount(Number(e.target.value))}>
              {SHOW_OPTIONS.map((n) => (
                <option key={n} value={n}>
                  {n === 999 ? "All loads" : `${n} loads`}
                </option>
              ))}
            </select>
          </Field>
        </div>

        <div className="flex items-center gap-3 mt-4">
          <button onClick={() => runSearch()} disabled={loading} className="btn-primary flex-1 md:flex-none md:px-10">
            {loading ? "Searching…" : "Find My Best Loads →"}
          </button>
          <button onClick={() => setShowCosts((s) => !s)} className="btn-secondary whitespace-nowrap">
            ⚙ ${costPerMile.toFixed(2)}/mi {showCosts ? "▲" : "▼"}
          </button>
        </div>

        {showCosts && (
          <div className="grid sm:grid-cols-2 gap-4 mt-4 pt-4 border-t border-ink-700">
            <CostField label="Fuel" value={costs.fuel} onChange={(v) => updateCost("fuel", v)} />
            <CostField label="Driver Pay" value={costs.driverPay} onChange={(v) => updateCost("driverPay", v)} />
            <CostField label="Insurance" value={costs.insurance} onChange={(v) => updateCost("insurance", v)} />
            <CostField label="Maintenance" value={costs.maintenance} onChange={(v) => updateCost("maintenance", v)} />
            <CostField label="Tolls" value={costs.tolls} onChange={(v) => updateCost("tolls", v)} />
            <div className="flex items-end justify-between font-semibold text-amber">
              <span>= ${costPerMile.toFixed(2)}/mi total</span>
              {!costsAutoApplied && (
                <button
                  onClick={resetToRegionalDefaults}
                  className="text-xs font-semibold text-amber/80 hover:text-amber underline underline-offset-2"
                >
                  Reset to regional defaults
                </button>
              )}
            </div>
          </div>
        )}
      </div>

      {error && <div className="card border-red-500/30 p-4 mb-4 text-red-400 text-sm">{error}</div>}

      {filteredLoads.length > 0 && (
        <div className="banner-blue rounded-xl px-4 py-2.5 mb-4 text-sm">
          <p className="banner-title">
            {filteredLoads.length} loads · Ranked by true net profit — not offered $/mile
          </p>
          {blockedLoadCount > 0 && (
            <p className="stat-danger mt-1">🚫 {blockedLoadCount} loads blocked by your schedule — Accept disabled</p>
          )}
        </div>
      )}

      <div className="grid gap-3">
        {filteredLoads.length === 0 && !loading && (
          <p className="text-white/40 text-sm py-12 text-center">No loads match your filters yet.</p>
        )}
        {loadsWithBlockInfo.map(({ load: l, blockedBy }, idx) => (
          <LoadCard
            key={l._id}
            load={l}
            rank={idx + 1}
            selected={selectedLoadId === l._id}
            blockedByRoute={blockedBy?.route}
            blockedUntil={blockedBy?.end}
            suggestion={
              blockedBy && bestAlternative && bestAlternative._id !== l._id
                ? {
                    origin: bestAlternative.origin,
                    dest: bestAlternative.dest,
                    pickupDate: bestAlternative.pickupDate,
                    net: approxNet(bestAlternative),
                    onView: () => {
                      setSelectedLoadId(bestAlternative._id);
                      setDetailLoad(bestAlternative);
                    },
                  }
                : undefined
            }
            onSelect={() => setSelectedLoadId((prev) => (prev === l._id ? null : l._id))}
            onViewAndAccept={() => {
              setSelectedLoadId(l._id);
              setDetailLoad(l);
            }}
          />
        ))}
      </div>

      {detailLoad && (
        <LoadDetailModal
          key={detailLoad._id}
          loadId={detailLoad._id}
          origin={detailLoad.origin}
          dest={detailLoad.dest}
          costs={costs}
          onClose={() => setDetailLoad(null)}
          onAccepted={(acceptedLoad?: any) => {
            setLoads((prev) => prev.filter((l) => l._id !== detailLoad._id));
            setDetailLoad(null);
            setSelectedLoadId(null);
            if (acceptedLoad) {
              setActiveBookings((prev) => [
                ...prev.filter((b) => b.loadRef !== acceptedLoad.loadRef),
                { ...acceptedLoad, status: "booked" },
              ]);
            }
            refreshActiveBookings();
          }}
        />
      )}

      {showManage && (
        <div
          onClick={() => setShowManage(false)}
          className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="bg-ink-900 border border-ink-700 rounded-2xl w-full max-w-md max-h-[80vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between px-5 py-4 border-b border-ink-700">
              <h2 className="font-semibold font-heading">Active bookings</h2>
              <button onClick={() => setShowManage(false)} className="text-white/50 hover:text-white text-xl leading-none">
                ×
              </button>
            </div>
            <div className="p-5 space-y-3">
              {activeBookings.length === 0 && <p className="text-white/40 text-sm">No active bookings.</p>}
              {activeBookings.map((b) => (
                <div key={b.loadRef} className="card p-3 flex items-center justify-between gap-3">
                  <div>
                    <p className="text-sm font-medium">
                      {b.origin} → {b.dest}
                    </p>
                    <p className="text-xs text-white/50 mt-0.5">
                      {b.pickupDate} → {b.deliveryDeadline || b.pickupDate} · {b.loadRef}
                    </p>
                  </div>
                  <button
                    onClick={async () => {
                      if (!b._id) return;
                      try {
                        await carrierApi.cancelLoad(b._id);
                        refreshActiveBookings();
                      } catch (err) {
                        setError(err instanceof ApiError ? err.message : "Couldn't cancel that booking.");
                      }
                    }}
                    className="btn-secondary text-xs px-3 py-1.5"
                  >
                    Cancel booking
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </CarrierShell>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="block text-xs font-semibold tracking-wide text-white/40 uppercase mb-1.5">{label}</label>
      {children}
    </div>
  );
}

function CostField({ label, value, onChange }: { label: string; value: number; onChange: (v: string) => void }) {
  return (
    <div>
      <label className="block text-xs text-white/50 mb-1">{label}</label>
      <input
        type="number"
        step="0.01"
        min="0"
        className="input-field"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}
