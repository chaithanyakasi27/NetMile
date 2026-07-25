"use client";
import { useEffect, useRef, useState } from "react";
import { carrierApi, ApiError } from "@/lib/api";
import { useToast } from "@/components/ToastProvider";
import { TruckIcon } from "@/components/TruckIcon";

const STATUS_LABEL: Record<string, string> = {
  booked: "Booked — not started",
  loading: "Loading at pickup",
  in_transit: "In transit",
  arrived: "Arrived at destination",
  unloading: "Unloading",
  delivered: "Delivered",
};
const STATUS_STYLE: Record<string, string> = {
  booked: "bg-blue-100 text-blue-900",
  loading: "bg-amber-100 text-amber-900",
  in_transit: "bg-amber-100 text-amber-900",
  arrived: "bg-amber-100 text-amber-900",
  unloading: "bg-amber-100 text-amber-900",
  delivered: "bg-emerald-100 text-emerald-900",
};
const STEP_ORDER = ["booked", "loading", "in_transit", "arrived", "unloading", "delivered"];

function googleMapsUrl(origin: string, dest: string) {
  const params = new URLSearchParams({
    api: "1",
    origin,
    destination: dest,
    travelmode: "driving",
  });
  return `https://www.google.com/maps/dir/?${params.toString()}`;
}

export function TripPanel({
  load,
  onClose,
  onChanged,
}: {
  load: any;
  onClose: () => void;
  onChanged: () => void; // parent refetches the booked list after any status change
}) {
  const toast = useToast();
  const [status, setStatus] = useState<string>(load.status);
  const [trip, setTrip] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showReasonPicker, setShowReasonPicker] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  function loadTrip() {
    carrierApi
      .tripStatus(load._id)
      .then((t) => {
        setTrip(t);
        setStatus((prev) => {
          const prevIdx = STEP_ORDER.indexOf(prev);
          const fetchedIdx = STEP_ORDER.indexOf(t.status);
          // A backend re-sync (e.g. the demo dataset job) can report a
          // stale/earlier status than what we already progressed to in
          // this session — never let that silently roll the UI back,
          // or the same button re-appears and can be clicked forever.
          return fetchedIdx >= prevIdx ? t.status : prev;
        });
      })
      .catch(() => {
        /* trip status is best-effort; ignore poll failures */
      });
  }

  useEffect(() => {
    loadTrip();
    pollRef.current = setInterval(loadTrip, 15000);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [load._id]);

  async function run(action: () => Promise<any>, nextStatus: string, successMsg: string) {
    setBusy(true);
    setError(null);
    try {
      await action();
      setStatus(nextStatus);
      loadTrip();
      onChanged();
      toast(successMsg);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "That action didn't go through.");
    } finally {
      setBusy(false);
    }
  }

  async function cancel() {
    if (!confirm("Cancel this booking? The load will go back on the open board.")) return;
    setBusy(true);
    setError(null);
    try {
      await carrierApi.cancelLoad(load._id);
      onChanged();
      toast("Booking cancelled — load is back on the open board.");
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't cancel this booking.");
    } finally {
      setBusy(false);
    }
  }

  async function startBreak(reason: string) {
    setShowReasonPicker(false);
    setBusy(true);
    setError(null);
    try {
      await carrierApi.startBreak(load._id, reason);
      loadTrip();
      toast(`Vendor notified: driver started a break (${reason}).`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't start the break.");
    } finally {
      setBusy(false);
    }
  }

  async function endBreak() {
    setBusy(true);
    setError(null);
    try {
      await carrierApi.endBreak(load._id);
      loadTrip();
      toast("Vendor notified: trip resumed.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't resume the trip.");
    } finally {
      setBusy(false);
    }
  }

  const stepIdx = STEP_ORDER.indexOf(status);

  return (
    <div onClick={onClose} className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
      <div
        onClick={(e) => e.stopPropagation()}
        className="bg-ink-900 border border-ink-700 rounded-2xl max-w-md w-full max-h-[85vh] overflow-y-auto"
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-ink-700 sticky top-0 bg-ink-900">
          <span className={`text-[11px] font-semibold px-2.5 py-1 rounded-md flex items-center gap-1.5 ${STATUS_STYLE[status] || "bg-ink-800 text-white/60"}`}>
            {status === "in_transit" && <TruckIcon size={14} />}
            {status === "in_transit" ? "In transit" : STATUS_LABEL[status] || status}
          </span>
          <button onClick={onClose} className="text-white/50 hover:text-white text-xl leading-none">
            ×
          </button>
        </div>

        <div className="px-5 pt-4">
          <h2 className="font-semibold text-[17px]">
            {load.origin} <span className="text-white/40">→</span> {load.dest}
          </h2>
        </div>

        <div className="p-5 space-y-5">
          {/* Progress stepper */}
          <div className="flex items-center gap-1">
            {["Booked", "Loading", "Transit", "Arrived", "Unloading", "Delivered"].map((label, i) => (
              <div key={label} className="flex items-center flex-1 last:flex-none">
                {i <= stepIdx ? (
                  <TruckIcon size={14} />
                ) : (
                  <div className="w-2.5 h-2.5 rounded-full shrink-0 bg-ink-700" />
                )}
                {i < 5 && <div className={`flex-1 h-0.5 mx-0.5 ${i < stepIdx ? "bg-amber" : "bg-ink-700"}`} />}
              </div>
            ))}
          </div>

          <div>
            <p className="text-xs uppercase tracking-wide text-white/40 font-semibold mb-2">Load info</p>
            <DetailRow label="Load ref" value={load.loadRef} />
            <DetailRow label="Equipment" value={load.equipment} />
            <DetailRow label="Pickup" value={load.pickupDate} />
            <DetailRow label="Distance" value={`${load.miles} mi`} />
          </div>

          {(status === "in_transit" || status === "arrived" || status === "unloading") && (
            <div className="flex gap-2">
              <a
                href={googleMapsUrl(load.origin, load.dest)}
                target="_blank"
                rel="noopener noreferrer"
                className="flex-1 bg-ink-800 text-white rounded-xl px-3 py-3 text-sm font-medium flex items-center justify-center gap-1.5 hover:bg-ink-700 transition-colors"
              >
                📍 Get directions
              </a>
              {status === "in_transit" && (
                <button
                  onClick={() => (trip?.onBreak ? endBreak() : setShowReasonPicker((s) => !s))}
                  disabled={busy}
                  className={`flex-1 rounded-xl px-3 py-3 text-sm font-medium flex items-center justify-center gap-1.5 transition-colors ${
                    trip?.onBreak ? "bg-amber text-ink-950" : "bg-ink-800 text-white hover:bg-ink-700"
                  }`}
                >
                  {trip?.onBreak ? "▶ Resume trip" : "☕ Take a break"}
                </button>
              )}
            </div>
          )}

          {showReasonPicker && !trip?.onBreak && (
            <div className="bg-ink-800 rounded-xl p-3 grid grid-cols-2 gap-2">
              {["Fuel stop", "Rest break", "Meal break", "Other"].map((reason) => (
                <button
                  key={reason}
                  onClick={() => startBreak(reason)}
                  disabled={busy}
                  className="bg-ink-700 hover:bg-ink-600 rounded-lg px-3 py-2 text-xs font-medium transition-colors"
                >
                  {reason}
                </button>
              ))}
            </div>
          )}

          {trip?.onBreak && (
            <div className="banner-amber rounded-xl px-3 py-2.5 text-sm flex items-center gap-2">
              <TruckIcon size={18} />
              <span className="banner-title font-medium">
                On break ({trip.breakReason})
                {trip.breakStartedAt &&
                  ` since ${new Date(trip.breakStartedAt).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}`}
              </span>
            </div>
          )}

          {trip && status === "in_transit" && (
            <div className="bg-ink-800 rounded-xl p-3.5 text-sm space-y-1.5">
              {trip.pctComplete != null && (
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-white/50">Trip progress</span>
                    <span className="text-amber font-medium">{trip.pctComplete}%</span>
                  </div>
                  <div className="bg-ink-700 h-1.5 rounded-full overflow-hidden">
                    <div className="bg-amber h-1.5 rounded-full" style={{ width: `${trip.pctComplete}%` }} />
                  </div>
                </div>
              )}
              {trip.milesRemaining != null && (
                <p className="text-white/60 text-xs">
                  {trip.milesRemaining} mi remaining
                  {trip.estimatedArrival && ` · ETA ${new Date(trip.estimatedArrival).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}`}
                </p>
              )}
            </div>
          )}

          {load.net != null && (
            <div>
              <p className="text-xs uppercase tracking-wide text-white/40 font-semibold mb-2">Net profit</p>
              <div className="flex items-center justify-between">
                <span className="font-medium text-sm">Net</span>
                <span className="text-emerald-500 font-bold text-xl">${load.net.toLocaleString()}</span>
              </div>
            </div>
          )}

          {trip?.activityLog?.length > 0 && (
            <div>
              <p className="text-xs uppercase tracking-wide text-white/40 font-semibold mb-2">Activity timeline</p>
              <div className="space-y-1.5">
                {trip.activityLog.map((e: any, i: number) => (
                  <div key={i} className="flex items-start gap-2">
                    <div className="w-1.5 h-1.5 rounded-full bg-amber mt-1.5" />
                    <div>
                      <p className="text-sm text-white/80">{e.event}</p>
                      <p className="text-xs text-white/40">
                        {new Date(e.at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {error && <p className="text-red-400 text-sm">{error}</p>}

          <div className="space-y-2 pt-1">
            {status === "booked" && (
              <>
                <button
                  onClick={() => run(() => carrierApi.startLoading(load._id), "loading", "Vendor notified: arrived & started loading.")}
                  disabled={busy}
                  className="btn-primary w-full"
                >
                  {busy ? "Updating…" : "📍 Arrived — Start loading"}
                </button>
                <button
                  onClick={cancel}
                  disabled={busy}
                  className="w-full text-center bg-red-100 text-red-700 font-semibold rounded-xl px-5 py-3 text-sm hover:bg-red-200 transition-colors"
                >
                  ✕ Cancel this booking
                </button>
                <p className="text-center text-xs text-white/40">
                  Cancelling releases this load back to the board so other carriers can accept it.
                </p>
              </>
            )}
            {status === "loading" && (
              <button
                onClick={() => run(() => carrierApi.startTrip(load._id), "in_transit", "Vendor notified: shipment is now in transit.")}
                disabled={busy}
                className="btn-primary w-full"
              >
                {busy ? "Updating…" : "✓ Loaded — Start trip →"}
              </button>
            )}
            {status === "in_transit" && (
              <button
                onClick={() => run(() => carrierApi.arrive(load._id), "arrived", "Vendor notified: arrived at destination.")}
                disabled={busy || trip?.onBreak}
                className="btn-primary w-full"
              >
                {trip?.onBreak ? "Resume trip before continuing" : busy ? "Updating…" : "📍 Arrived — Start unloading"}
              </button>
            )}
            {status === "arrived" && (
              <button
                onClick={() => run(() => carrierApi.startUnloading(load._id), "unloading", "Vendor notified: unloading has started.")}
                disabled={busy}
                className="btn-primary w-full"
              >
                {busy ? "Updating…" : "📦 Start unloading"}
              </button>
            )}
            {status === "unloading" && (
              <button
                onClick={() => run(() => carrierApi.markDelivered(load._id), "delivered", "Vendor notified: load delivered.")}
                disabled={busy}
                className="btn-primary w-full bg-emerald-500 hover:bg-emerald-400"
              >
                {busy ? "Updating…" : "✓ Unloaded — Complete delivery"}
              </button>
            )}
            {status === "delivered" && (
              <div className="text-center text-sm text-emerald-400 py-2">✓ This load has been delivered.</div>
            )}
            {status !== "delivered" && status !== "unloading" && (
              <button
                onClick={() => run(() => carrierApi.markDelivered(load._id), "delivered", "Vendor notified: load delivered.")}
                disabled={busy}
                className="w-full text-center text-white/40 text-xs hover:text-white/70 transition-colors pt-1"
              >
                Skip ahead — mark delivered now
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function DetailRow({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="flex justify-between py-2 border-b border-ink-700/60 text-sm">
      <span className="text-white/50">{label}</span>
      <span className="font-medium">{value}</span>
    </div>
  );
}
