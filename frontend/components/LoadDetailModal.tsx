"use client";
import { useEffect, useState } from "react";
import { carrierApi, ApiError } from "@/lib/api";
import { RouteMap, ROUTE_COLORS } from "@/components/RouteMap";
import { addBlockedRange } from "@/lib/availability";
import { useToast } from "@/components/ToastProvider";

function estimateTripTimeline(pickupDate: string, driveHours: number) {
  const year = new Date().getFullYear();
  const pickup = new Date(`${pickupDate} ${year} 08:00:00`); // assume 8am pickup, no real ETA data yet
  if (isNaN(pickup.getTime())) return null;
  const delivery = new Date(pickup.getTime() + driveHours * 3600 * 1000);
  const free = new Date(delivery.getTime() + 2 * 3600 * 1000); // 2h buffer to unload
  const fmtDateTime = (d: Date) =>
    d.toLocaleDateString(undefined, { month: "short", day: "numeric" }) +
    " " +
    d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  return {
    pickup: fmtDateTime(pickup),
    delivery: fmtDateTime(delivery),
    free: fmtDateTime(free),
    pickupISO: pickup.toISOString().slice(0, 10),
    freeISO: free.toISOString().slice(0, 10),
  };
}

export function LoadDetailModal({
  loadId,
  origin,
  dest,
  onClose,
  onAccepted,
}: {
  loadId: string;
  origin: string;
  dest: string;
  onClose: () => void;
  onAccepted: () => void;
}) {
  const toast = useToast();
  const [detail, setDetail] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [accepting, setAccepting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [routeIdx, setRouteIdx] = useState(0);
  const [accepted, setAccepted] = useState(false);

  useEffect(() => {
    setLoading(true);
    setError(null);
    setDetail(null);
    setAccepted(false);
    carrierApi
      .loadDetail(loadId)
      .then((d) => {
        setDetail(d);
        setRouteIdx(0);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Couldn't load details."))
      .finally(() => setLoading(false));
  }, [loadId]);

  async function accept() {
    setAccepting(true);
    setError(null);
    try {
      await carrierApi.bookLoad(loadId, {});
      setAccepted(true);
      toast("Load booked successfully. You can view it under 'My Loads'.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't accept that load.");
    } finally {
      setAccepting(false);
    }
  }

  function finishWithBlock(shouldBlock: boolean) {
    if (shouldBlock && load && timeline) {
      addBlockedRange({
        start: timeline.pickupISO,
        end: timeline.freeISO,
        loadRef: load.loadRef,
        route: `${origin} → ${dest}`,
      });
    }
    onAccepted();
  }

  const load = detail?.load;
  const market = detail?.market;
  const routeOptions: any[] | null = detail?.routeOptions ?? null;
  const selectedRoute = routeOptions?.[routeIdx];
  // Cost breakdown reflects the selected route alternative when routes are
  // available (miles differ per route), otherwise the top-level default.
  const cb = selectedRoute?.costBreakdown ?? detail?.costBreakdown;
  const cheapestNet = routeOptions ? Math.max(...routeOptions.map((r) => r.costBreakdown.netProfit)) : null;
  const driveHours = selectedRoute?.durationHours ?? (load ? load.miles / 55 : 0);
  const timeline = load ? estimateTripTimeline(load.pickupDate, driveHours) : null;

  return (
    <div
      className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4"
      onClick={onClose}
    >
      <div
        className="bg-ink-900 border border-ink-700 rounded-2xl w-full max-w-lg max-h-[85vh] overflow-y-auto"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-ink-700 sticky top-0 bg-ink-900">
          <h2 className="font-semibold text-[15px] font-heading">
            {accepted ? (
              <span className="stat-success">✓ Load accepted</span>
            ) : (
              <>
                {origin} <span className="text-white/40">→</span> {dest}
              </>
            )}
          </h2>
          <button onClick={onClose} className="text-white/50 hover:text-white text-xl leading-none">
            ×
          </button>
        </div>

        {accepted ? (
          <div className="p-5 space-y-5">
            <div>
              <p className="font-semibold text-[15px]">
                {origin} <span className="text-white/40">→</span> {dest}
              </p>
              {load && (
                <p className="text-sm text-white/50 mt-1">
                  {load.loadRef} · {load.equipment} · {Math.round(detail?.realMileage?.miles ?? load.miles)} mi
                </p>
              )}
            </div>

            {timeline && (
              <div className="bg-ink-800 rounded-xl p-4">
                <p className="text-xs uppercase tracking-wide text-white/40 mb-3">Trip timeline (est.)</p>
                <TimelineRow color="#639922" label="Pickup" value={timeline.pickup} />
                <TimelineRow color="#378ADD" label="Drive time" value={`${driveHours.toFixed(1)}h driving`} valueTone="blue" />
                <TimelineRow color="#EF9F27" label="Est. delivery" value={timeline.delivery} valueTone="amber" />
                <TimelineRow color="#639922" label="Free again" value={timeline.free} last />
              </div>
            )}

            <div>
              <p className="font-medium text-sm mb-2">Block your schedule?</p>
              <div className="space-y-2">
                <button
                  onClick={() => finishWithBlock(true)}
                  className="banner-green w-full text-left rounded-xl p-3.5 transition-colors"
                >
                  <div className="flex items-center justify-between">
                    <span className="banner-title font-medium text-sm">✓ Auto-block these dates</span>
                    <span className="text-[10px] font-medium bg-emerald-500/20 banner-title px-2 py-0.5 rounded">
                      Recommended
                    </span>
                  </div>
                  <p className="banner-sub text-xs mt-1.5">
                    Block {timeline?.pickup.split(" ").slice(0, 2).join(" ")} → {timeline?.free.split(" ").slice(0, 2).join(" ")}.
                    Conflicting loads will show a disabled Accept button and the AI will suggest alternatives automatically.
                  </p>
                </button>
                <button
                  onClick={() => finishWithBlock(false)}
                  className="w-full text-left rounded-xl border border-ink-700 p-3.5 hover:border-ink-600 transition-colors"
                >
                  <span className="text-white font-medium text-sm">📋 I'll manage my availability manually</span>
                  <p className="text-xs text-white/50 mt-1.5">
                    Accept this load without blocking dates. You'll still see all loads in search results and manage
                    conflicts yourself.
                  </p>
                </button>
              </div>
            </div>
          </div>
        ) : (
          <>
        <div className="p-5 space-y-4">
          {loading && <p className="text-white/40 text-sm">Loading details…</p>}
          {error && (
            <div className="card border-red-500/30 p-3 text-red-400 text-sm">
              <p className="font-medium">This load isn't available anymore.</p>
              <p className="text-red-400/70 text-xs mt-1">
                The board refreshes periodically, and this one was likely replaced. Close this and pick a different
                load, or re-run the search.
              </p>
            </div>
          )}

          {load && (
            <RouteMap
              originLat={load.originLat}
              originLng={load.originLng}
              destLat={load.destLat}
              destLng={load.destLng}
              routes={routeOptions?.map((r) => r.route).filter(Boolean)}
              routeLabels={routeOptions?.map((r) => r.label)}
              routeDurations={routeOptions?.map((r) => r.durationHours)}
              selectedIndex={routeIdx}
              onSelectRoute={routeOptions && routeOptions.length > 1 ? setRouteIdx : undefined}
              originLabel={origin}
              destLabel={dest}
            />
          )}

          {market && (
            <div className="banner-amber rounded-xl p-3 text-sm">
              <span className="banner-title font-medium">
                {dest.split(",")[0]} reload market — {Math.round(market.score)}/100:
              </span>{" "}
              <span className="text-white/70">
                {market.loadsPerDay} loads/day · ${market.avgRatePerMile?.toFixed(2)}/mi avg
              </span>
            </div>
          )}

          {load && (
            <div>
              <p className="text-xs uppercase tracking-wide text-white/40 mb-2">Load info</p>
              <DetailRow label="Load ref" value={load.loadRef} />
              <DetailRow label="Equipment" value={load.equipment} />
              <DetailRow label="Pickup" value={load.pickupDate} />
              <DetailRow label="Broker" value={load.broker} />
              <DetailRow label="Distance" value={`${detail.realMileage?.miles ?? load.miles} mi`} />
              {detail.realMileageNote && (
                <p className="text-[11px] text-white/30 mt-1">
                  {detail.realMileageNote.includes("ORS_API_KEY not configured") ||
                  detail.realMileageNote.includes("no coordinates")
                    ? detail.realMileageNote
                    : "Live routing temporarily unavailable — showing recorded distance."}
                </p>
              )}
            </div>
          )}

          {routeOptions && routeOptions.length > 0 && (
            <div>
              <p className="text-xs uppercase tracking-wide text-white/40 mb-2 flex items-center gap-2">
                Route options — {routeOptions.length} available
                {load.weightLbs && <span className="text-blue-400 normal-case">· weight-restriction aware</span>}
              </p>
              <div className="space-y-2">
                {routeOptions.map((r, i) => {
                  const isSelected = i === routeIdx;
                  const delta = cheapestNet != null ? r.costBreakdown.netProfit - cheapestNet : 0;
                  return (
                    <button
                      key={i}
                      onClick={() => setRouteIdx(i)}
                      className={`w-full text-left rounded-xl p-3 border transition-colors ${
                        isSelected ? "border-amber banner-amber" : "border-ink-700 hover:border-ink-600"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="flex items-center gap-2 text-sm font-medium">
                          <span
                            className="inline-block w-2.5 h-2.5 rounded-full"
                            style={{ background: ROUTE_COLORS[i % ROUTE_COLORS.length] }}
                          />
                          {r.label}
                        </span>
                        <span className="stat-success font-semibold text-sm">
                          ${r.costBreakdown.netProfit.toLocaleString()} net
                        </span>
                      </div>
                      <div className="flex items-center justify-between text-xs text-white/40 mt-1">
                        <span>
                          {r.miles.toFixed(1)} mi · {Math.floor(r.durationHours)}h {Math.round((r.durationHours % 1) * 60)}m travel
                        </span>
                        <span className={delta === 0 ? "text-white/40" : delta < 0 ? "stat-danger" : "stat-success"}>
                          {delta === 0 ? "cheapest" : `${delta > 0 ? "+" : ""}$${Math.round(delta)} vs cheapest`}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {cb && (
            <div>
              <p className="text-xs uppercase tracking-wide text-white/40 mb-2">
                Cost breakdown {selectedRoute ? `— ${selectedRoute.label}` : ""}
              </p>
              <DetailRow label="Offered price" value={`$${cb.grossRate?.toLocaleString()}`} />
              <DetailRow label="Fuel cost" value={`-$${cb.fuelCost}`} tone="danger" />
              <DetailRow label="Driver pay" value={`-$${cb.driverPayCost}`} tone="danger" />
              <DetailRow label="Insurance" value={`-$${cb.insuranceCost}`} tone="danger" />
              <DetailRow label="Maintenance" value={`-$${cb.maintenanceCost}`} tone="danger" />
              <DetailRow label="Tolls" value={`-$${cb.tollsCost}`} tone="danger" />
              <div className="border-t border-ink-700 mt-2 pt-2">
                <DetailRow label="Net profit" value={`$${cb.netProfit} (${cb.marginPct}%)`} tone="success" bold />
                <DetailRow label="Net $/mile" value={`$${cb.netPerMile?.toFixed(2)}`} />
              </div>
            </div>
          )}
        </div>
        </>
        )}

        {!accepted && !error && (
          <div className="p-5 pt-0 sticky bottom-0 bg-ink-900">
            <button onClick={accept} disabled={accepting || loading} className="btn-primary w-full">
              {accepting ? "Accepting…" : "Accept load →"}
            </button>
          </div>
        )}
        {error && (
          <div className="p-5 pt-0 sticky bottom-0 bg-ink-900">
            <button onClick={onClose} className="btn-secondary w-full">
              Close
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

function TimelineRow({
  color,
  label,
  value,
  valueTone,
  last,
}: {
  color: string;
  label: string;
  value: string;
  valueTone?: "blue" | "amber";
  last?: boolean;
}) {
  const valueColor = valueTone === "blue" ? "text-blue-400" : valueTone === "amber" ? "text-amber" : "text-white";
  return (
    <div className={`flex items-center justify-between py-1.5 ${last ? "" : "border-b border-ink-700/60"}`}>
      <span className="flex items-center gap-2 text-sm text-white/60">
        <span className="inline-block w-2 h-2 rounded-full" style={{ background: color }} />
        {label}
      </span>
      <span className={`text-sm font-medium ${valueColor}`}>{value}</span>
    </div>
  );
}

function DetailRow({
  label,
  value,
  tone,
  bold,
}: {
  label: string;
  value: string | number;
  tone?: "danger" | "success";
  bold?: boolean;
}) {
  const color = tone === "danger" ? "stat-danger" : tone === "success" ? "stat-success" : "text-white";
  return (
    <div className="flex justify-between py-1.5 border-b border-ink-800 last:border-0 text-sm">
      <span className="text-white/50">{label}</span>
      <span className={`${color} ${bold ? "font-semibold" : ""}`}>{value}</span>
    </div>
  );
}
