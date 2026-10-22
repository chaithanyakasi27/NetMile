"use client";
import { useState, useEffect, useCallback } from "react";
import { CarrierShell } from "@/components/CarrierShell";
import { CityCombobox } from "@/components/CityCombobox";
import { LegCard } from "@/components/LegCard";
import { LoadDetailModal } from "@/components/LoadDetailModal";
import { carrierApi, ApiError } from "@/lib/api";
import { planTrip, tripTotals, calcLoadTiming, type TripLeg } from "@/lib/tripPlanner";
import { findBookingConflict, type BookedLoad } from "@/lib/availability";
import { regionalDefaults } from "@/lib/regionalCosts";

const EQUIPMENT_OPTIONS = ["Any", "Dry Van", "Reefer", "Flatbed", "Step Deck"];
const TRIP_TYPES = ["Any", "One-way", "Round trip"] as const;

export default function TripPlannerPage() {
  const [origin, setOrigin] = useState("Fort Worth, TX");
  const [destination, setDestination] = useState("");
  const [equipment, setEquipment] = useState("Any");
  const [startDate, setStartDate] = useState("");
  const [returnDate, setReturnDate] = useState("");
  const [tripType, setTripType] = useState<(typeof TRIP_TYPES)[number]>("Any");

  const [legs, setLegs] = useState<TripLeg[]>([]);
  const [note, setNote] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [detailLoad, setDetailLoad] = useState<any>(null);
  const [detailChainTiming, setDetailChainTiming] = useState<{ pickup: Date; delivery: Date } | null>(null);

  const [availableLoads, setAvailableLoads] = useState<any[]>([]);
  const [draggedLoad, setDraggedLoad] = useState<any>(null);
  const [acceptedLoadIds, setAcceptedLoadIds] = useState<Set<string>>(new Set());
  const [activeBookings, setActiveBookings] = useState<BookedLoad[]>([]);

  // bookedLoads() is the single source of truth for active bookings — no
  // localStorage involved.
  const refreshActiveBookings = useCallback(async () => {
    try {
      const { loads: booked } = await carrierApi.bookedLoads();
      setActiveBookings(booked);
    } catch {
      setActiveBookings([]);
    }
  }, []);

  useEffect(() => {
    refreshActiveBookings();
  }, [refreshActiveBookings]);

  // Matches the "MMM d" display-date format that findBookingConflict's
  // day-level parsing expects (same format as load.pickupDate).
  function toDisplayDate(d: Date): string {
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  }

  function withinDateRange(pickupDate: string): boolean {
    if (!startDate && !returnDate) return true;
    const year = new Date().getFullYear();
    const parsed = new Date(`${pickupDate} ${year}`);
    if (isNaN(parsed.getTime())) return true; // don't drop unparsable dates
    if (startDate && parsed < new Date(startDate)) return false;
    if (returnDate && parsed > new Date(returnDate)) return false;
    return true;
  }

  async function handlePlan() {
    if (!destination.trim()) {
      setError("Enter a target destination first.");
      return;
    }
    setLoading(true);
    setError(null);
    setLegs([]);
    setNote(null);
    try {
      const result = await planTrip({
        origin,
        destination,
        equipment,
        tripType: tripType === "Any" ? "One-way" : tripType,
        startDate: startDate || undefined,
      });
      setLegs(result.legs);
      setNote(result.note);

      // Pull real "next leg" candidates from every stop the chain
      // currently touches — the origin AND each leg's destination —
      // not just the origin, so drag-and-drop reflects loads actually
      // reachable from wherever the route currently ends.
      const stops = Array.from(new Set([origin, ...result.legs.map((l) => l.load.dest)]));
      const boards = await Promise.all(stops.map((city) => carrierApi.searchLoads(city, equipment, regionalDefaults(city), 15)));
      const bookedIds = new Set(result.legs.map((l) => l.load._id));
      const seen = new Set<string>();
      const combined = boards
        .flatMap((b) => b.loads || [])
        .filter((l: any) => {
          if (bookedIds.has(l._id) || seen.has(l._id) || !withinDateRange(l.pickupDate)) return false;
          seen.add(l._id);
          return true;
        });
      setAvailableLoads(combined);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't plan a trip right now.");
    } finally {
      setLoading(false);
    }
  }

  function addLeg(load: any) {
    setLegs((prev) => {
      const startFrom = prev.length ? prev[prev.length - 1].timing.free : new Date();
      const timing = calcLoadTiming(load, startFrom);
      return [...prev, { load, isFinalLeg: false, hos: timing.hos, timing }];
    });
    setAvailableLoads((prev) => prev.filter((l) => l._id !== load._id));
  }

  function removeLeg(index: number) {
    const removed = legs[index];
    setLegs((prev) => prev.filter((_, i) => i !== index));
    setAvailableLoads((prev) => [removed.load, ...prev]);
  }

  const { profit, util, spanDays } = tripTotals(legs);
  const lastLeg = legs[legs.length - 1];
  const thinMarket = lastLeg?.load?.market?.score != null && lastLeg.load.market.score < 40;

  return (
    <CarrierShell>
      <h1 className="text-2xl font-bold mb-1">AI Trip Planner</h1>
      <p className="text-white/50 text-sm mb-6">
        See the market strength and likely reload loads waiting at your destination before you commit to a lane.
      </p>

      <div className="card p-5 mb-6">
        <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-5">
          <Field label="Your Location">
            <CityCombobox value={origin} onChange={setOrigin} placeholder="e.g. Fort Worth, TX" />
          </Field>
          <Field label="Target Destination">
            <CityCombobox value={destination} onChange={setDestination} placeholder="e.g. Kansas City, MO" />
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
            <select className="input-field" value={tripType} onChange={(e) => setTripType(e.target.value as any)}>
              {TRIP_TYPES.map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
          </Field>
        </div>
        <button onClick={handlePlan} disabled={loading} className="btn-primary w-full mt-4">
          {loading ? "Planning…" : destination ? `Plan trip to ${destination} →` : "Plan my trip →"}
        </button>
      </div>

      {error && <div className="card border-red-500/30 p-4 mb-4 text-red-400 text-sm">{error}</div>}

      {legs.length > 0 && (
        <>
          <div className="flex items-center justify-between mb-3 flex-wrap gap-2">
            <div>
              <p className="font-semibold">
                {origin} base {destination && <>→ {destination}</>}
              </p>
              <p className="text-xs text-white/40 mt-0.5">
                {legs.length} load{legs.length !== 1 ? "s" : ""} · spans {spanDays} day{spanDays !== 1 ? "s" : ""} · 8h max
                drive/day, 10h rest between driving days
              </p>
            </div>
            <div className="flex gap-6 text-right">
              <div>
                <p className="text-[10px] uppercase text-white/40">Profit</p>
                <p className="text-emerald-400 font-bold">${profit.toLocaleString()}</p>
              </div>
              <div>
                <p className="text-[10px] uppercase text-white/40">Util</p>
                <p className="font-bold">{util}%</p>
              </div>
            </div>
          </div>

          {(note || thinMarket) && (
            <div className="banner-amber rounded-xl px-4 py-2.5 mb-4 text-sm flex items-start gap-2">
              <span className="w-5 h-5 rounded-full bg-amber text-ink-950 text-[10px] font-bold flex items-center justify-center shrink-0 mt-0.5">
                N
              </span>
              <span className="banner-title">
                {note ||
                  `${lastLeg.load.dest.split(",")[0]}'s load lands in a thin reload market (${Math.round(
                    lastLeg.load.market.score
                  )}/100) — worth budgeting extra dwell time or swapping it out.`}
              </span>
            </div>
          )}

          <div
            className="flex gap-3 overflow-x-auto pb-2 mb-6"
            onDragOver={(e) => e.preventDefault()}
            onDrop={() => draggedLoad && addLeg(draggedLoad)}
          >
            {legs.map((leg, i) => {
              // Use the leg's actual chained schedule (leg.timing), not the
              // load's stale board-listing pickupDate/deliveryDeadline —
              // those drift once earlier legs push the real pickup later.
              const blockedBy = findBookingConflict(
                toDisplayDate(leg.timing.pickup),
                toDisplayDate(leg.timing.delivery),
                activeBookings
              );
              return (
                <LegCard
                  key={leg.load._id + i}
                  load={leg.load}
                  label={`Leg ${i + 1}`}
                  isBest={leg.isFinalLeg}
                  booked={acceptedLoadIds.has(leg.load._id)}
                  blockedByRoute={blockedBy?.route}
                  hosTiming={leg.timing ? { ...leg.timing, hos: leg.hos } : undefined}
                  onRemove={() => removeLeg(i)}
                  onViewAndAccept={() => {
                    setDetailLoad(leg.load);
                    setDetailChainTiming(leg.timing);
                  }}
                />
              );
            })}
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={() => draggedLoad && addLeg(draggedLoad)}
              className="min-w-[220px] border-2 border-dashed border-ink-700 rounded-2xl flex items-center justify-center text-center text-white/30 text-xs p-4"
            >
              Drag a load here to add the next leg
            </div>
          </div>
        </>
      )}

      {availableLoads.length > 0 && (
        <div>
          <p className="text-xs uppercase tracking-wide text-white/40 font-semibold mb-2">
            Available loads — drag to add as the next leg
          </p>
          <div className="flex gap-3 overflow-x-auto pb-2">
            {availableLoads.map((l) => {
              const blockedBy = findBookingConflict(l.pickupDate, l.deliveryDeadline, activeBookings);
              return (
                <LegCard
                  key={l._id}
                  load={l}
                  draggable
                  booked={acceptedLoadIds.has(l._id)}
                  blockedByRoute={blockedBy?.route}
                  onDragStart={() => setDraggedLoad(l)}
                  onViewAndAccept={() => {
                    setDetailLoad(l);
                    setDetailChainTiming(null);
                  }}
                />
              );
            })}
          </div>
        </div>
      )}

      {detailLoad && (
        <LoadDetailModal
          key={detailLoad._id}
          loadId={detailLoad._id}
          origin={detailLoad.origin}
          dest={detailLoad.dest}
          chainTiming={detailChainTiming ?? undefined}
          onClose={() => {
            setDetailLoad(null);
            setDetailChainTiming(null);
          }}
          onAccepted={() => {
            setAcceptedLoadIds((prev) => new Set(prev).add(detailLoad._id));
            refreshActiveBookings();
            setDetailLoad(null);
            setDetailChainTiming(null);
          }}
        />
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
