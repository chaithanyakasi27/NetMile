"use client";

function estimateTiming(pickupDate: string, miles: number) {
  const AVG_MPH = 55;
  const driveHours = miles / AVG_MPH;
  const year = new Date().getFullYear();
  const pickup = new Date(`${pickupDate} ${year} 08:00:00`);
  if (isNaN(pickup.getTime())) return { driveHours, pu: "—", del: "—", free: "—" };
  const del = new Date(pickup.getTime() + driveHours * 3600 * 1000);
  const free = new Date(del.getTime() + 2 * 3600 * 1000);
  const fmt = (d: Date) =>
    d.toLocaleDateString(undefined, { month: "short", day: "numeric" }) +
    " " +
    d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  return { driveHours, pu: fmt(pickup), del: fmt(del), free: fmt(free) };
}

function marginBadge(marginPct: number) {
  if (marginPct >= 45) return { label: "Great", cls: "bg-emerald-100 text-emerald-800" };
  if (marginPct >= 25) return { label: "Good", cls: "bg-emerald-100 text-emerald-800" };
  if (marginPct >= 10) return { label: "Fair", cls: "bg-amber-100 text-amber-800" };
  return { label: "Low", cls: "bg-red-100 text-red-800" };
}

export function LegCard({
  load,
  label,
  isBest,
  draggable,
  booked,
  blockedByRoute,
  hosTiming, // optional precomputed { pickup, delivery, free, hos } from the sequential planner
  onDragStart,
  onRemove,
  onViewAndAccept,
}: {
  load: any;
  label?: string;
  isBest?: boolean;
  draggable?: boolean;
  booked?: boolean;
  blockedByRoute?: string;
  hosTiming?: { pickup: Date; delivery: Date; free: Date; hos: { driveHours: number; transitDays: number; restBreaks: number } };
  onDragStart?: () => void;
  onRemove?: () => void;
  onViewAndAccept?: () => void;
}) {
  const fmt = (d: Date) =>
    d.toLocaleDateString(undefined, { month: "short", day: "numeric" }) +
    " " +
    d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });

  const timing = hosTiming
    ? { driveHours: hosTiming.hos.driveHours, pu: fmt(hosTiming.pickup), del: fmt(hosTiming.delivery), free: fmt(hosTiming.free) }
    : estimateTiming(load.pickupDate, load.miles);

  const marginPct = load.marginPct ?? 0;
  const badge = marginBadge(marginPct);
  const marketScore = load.market?.score != null ? Math.round(load.market.score) : null;
  const disabled = booked || !!blockedByRoute;
  const multiDay = hosTiming && hosTiming.hos.transitDays > 1;

  return (
    <div
      draggable={draggable && !disabled}
      onDragStart={onDragStart}
      className={`min-w-[220px] max-w-[240px] overflow-hidden shrink-0 rounded-xl border ${
        blockedByRoute
          ? "bg-red-950/30 border-red-800/50"
          : "card border-ink-700"
      }`}
    >
      {label && (
        <div className={`px-3 py-1.5 text-[11px] font-semibold flex items-center justify-between ${
          blockedByRoute
            ? "bg-red-900/40 text-red-300"
            : isBest
            ? "bg-amber text-ink-950"
            : "bg-ink-800 text-white/70"
        }`}>
          <span>{label} {isBest && "· #1 BEST"}</span>
          {onRemove && (
            <button onClick={onRemove} className="hover:opacity-70">×</button>
          )}
        </div>
      )}
      <div className={`p-3 ${blockedByRoute ? "opacity-80" : ""}`}>
        <p className="font-semibold text-sm">
          {load.origin.split(",")[0]} <span className="text-white/40">→</span> {load.dest}
        </p>
        <p className="text-[11px] text-white/40 mt-0.5">
          {load.miles} mi · DH {load.deadheadMiles ?? 0}
          {multiDay && <span className="text-amber"> · {hosTiming!.hos.transitDays}-day transit</span>}
        </p>

        {booked && <p className="text-[10px] text-emerald-400 mt-1.5">✓ Booked</p>}
        {!booked && blockedByRoute && (
          <div className="flex items-center gap-1 mt-1.5">
            <span className="bg-red-600 text-white text-[9px] font-bold px-1.5 py-0.5 rounded-md">🚫 CONFLICT</span>
          </div>
        )}

        <div className="text-[10px] text-white/50 mt-2 space-y-0.5">
          <p>PU {timing.pu}</p>
          <p>Del {timing.del}</p>
          <p>
            Drv {timing.driveHours.toFixed(1)}h total
            {hosTiming && hosTiming.hos.restBreaks > 0 && ` (+${hosTiming.hos.restBreaks}×10h rest)`}
          </p>
          <p>Free {timing.free}</p>
        </div>

        <div className="grid grid-cols-2 gap-1.5 mt-2.5">
          <div className={`rounded-lg p-1.5 text-center ${blockedByRoute ? "bg-red-900/30" : "bg-ink-800"}`}>
            <p className="text-[9px] text-white/40 uppercase">Ofr</p>
            <p className="text-xs font-semibold">${load.rate?.toLocaleString()}</p>
          </div>
          <div className={`rounded-lg p-1.5 text-center ${blockedByRoute ? "bg-red-900/30" : "bg-ink-800"}`}>
            <p className="text-[9px] text-white/40 uppercase">Mkt</p>
            <p className="text-xs font-semibold text-amber">{marketScore ?? "—"}</p>
          </div>
        </div>

        <div className="bg-ink-700 h-1 rounded-full overflow-hidden mt-2">
          <div className="bg-emerald-400/70 h-1 rounded-full" style={{ width: `${Math.max(0, Math.min(100, marginPct))}%` }} />
        </div>

        <div className="flex items-center justify-between mt-2">
          <span className={`text-[10px] font-medium px-1.5 py-0.5 rounded ${badge.cls}`}>{badge.label}</span>
          <span className="text-emerald-400 font-semibold text-sm">${load.net?.toLocaleString()} net</span>
        </div>

        {blockedByRoute && (
          <div className="bg-red-900/30 border border-red-700/40 rounded-lg px-2 py-1.5 mt-2 text-[10px] text-red-300">
            <b>Conflict</b> — committed to {blockedByRoute} on this date.
          </div>
        )}

        {onViewAndAccept && (
          <button
            onClick={onViewAndAccept}
            disabled={disabled}
            className={`w-full mt-2.5 !py-1.5 text-xs rounded-lg font-semibold transition-colors ${
              booked
                ? "bg-ink-700 text-white/50 cursor-not-allowed"
                : blockedByRoute
                ? "bg-red-900/40 text-red-400/60 border border-red-800/30 cursor-not-allowed"
                : "btn-primary"
            }`}
          >
            {booked ? "Booked" : blockedByRoute ? "Unavailable" : "View and accept"}
          </button>
        )}
      </div>
    </div>
  );
}
