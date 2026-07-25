"use client";

type Load = {
  _id: string;
  loadRef: string;
  origin: string;
  dest: string;
  equipment: string;
  pickupDate: string;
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

const AVG_MPH = 50; // used only to estimate drive time / delivery, no live ETA data yet

function estimateTiming(pickupDate: string, miles: number) {
  const driveHours = miles / AVG_MPH;
  const year = new Date().getFullYear();
  const pickup = new Date(`${pickupDate} ${year}`);
  if (isNaN(pickup.getTime())) return { driveHours, estDelivery: "—" };
  const delivery = new Date(pickup.getTime() + driveHours * 3600 * 1000);
  const fmt = (d: Date) => d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  return { driveHours, estDelivery: fmt(delivery) };
}

type Suggestion = {
  origin: string;
  dest: string;
  pickupDate: string;
  net: number;
  onView: () => void;
};

export function LoadCard({
  load,
  selected,
  blockedByRoute,
  blockedUntil,
  suggestion,
  onSelect,
  onViewAndAccept,
}: {
  load: Load;
  selected: boolean;
  blockedByRoute?: string;
  blockedUntil?: string;
  suggestion?: Suggestion;
  onSelect: () => void;
  onViewAndAccept: () => void;
}) {
  const l = load;
  const costs = (l.loadedCost || 0) + (l.deadheadCost || 0);
  const marginPct = l.marginPct ?? (l.rate ? Math.round(((l.rate - costs) / l.rate) * 100) : 0);
  const { estDelivery, driveHours } = estimateTiming(l.pickupDate, l.miles);
  const destMkt = l.market?.score != null ? Math.round(l.market.score) : null;
  const marginColor = marginPct >= 30 ? "stat-success" : marginPct >= 10 ? "stat-warn" : "stat-danger";
  const blocked = !!blockedByRoute;

  return (
    <div
      onClick={blocked ? undefined : onSelect}
      style={
        selected && !blocked
          ? { border: "2px solid #F5B301", boxShadow: "0 0 0 1px rgba(245,179,1,0.15)" }
          : undefined
      }
      className={`card p-4 transition-colors ${blocked ? "cursor-not-allowed" : "cursor-pointer"} ${
        selected && !blocked ? "" : "border border-ink-700 hover:border-ink-600"
      }`}
    >
      {blocked && (
        <span className="inline-flex items-center gap-1 bg-red-950 text-red-400 text-[10px] font-semibold px-2 py-0.5 rounded-md mb-2">
          🚫 Conflict
        </span>
      )}
      <div className={`flex items-center justify-between gap-3 flex-wrap mb-2.5 ${blocked ? "opacity-60" : ""}`}>
        <div>
          <p className="font-semibold text-[15px]">
            {l.origin} <span className="text-white/40">→</span> {l.dest}
          </p>
          <p className="text-xs text-white/50 mt-1">
            {l.equipment} · {l.miles} mi · pickup {l.pickupDate} · {l.broker}
          </p>
        </div>
        <div className="text-right">
          <p className="text-amber font-bold text-lg">${l.rate.toLocaleString()}</p>
          {l.netPerMile != null && <p className="text-[11px] text-white/40">${l.netPerMile.toFixed(2)}/mi net</p>}
        </div>
        <button
          disabled={blocked}
          onClick={(e) => {
            e.stopPropagation();
            onViewAndAccept();
          }}
          className="btn-primary whitespace-nowrap text-sm px-4.5 py-2.5"
        >
          {blocked ? "Unavailable" : "View and accept"}
        </button>
      </div>

      <div className={`flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-white/50 border-t border-ink-700 pt-2 ${blocked ? "opacity-60" : ""}`}>
        <span>
          Delivery <b className="text-white/70 font-medium">{estDelivery}</b>
        </span>
        <span>
          Drive <b className="text-white/70 font-medium">{driveHours.toFixed(1)}h</b>
        </span>
        <span>
          Costs <b className="stat-danger font-medium">-${Math.round(costs).toLocaleString()}</b>
        </span>
        <span>
          Dest mkt <b className="stat-warn font-medium">{destMkt != null ? `${destMkt}/100` : "—"}</b>
        </span>
        <span>
          Margin <b className={`font-medium ${marginColor}`}>{marginPct}%</b>
        </span>
      </div>

      {blocked && (
        <div className="bg-red-950/40 border border-red-500/25 rounded-lg px-3 py-2 mt-3 text-xs text-red-300">
          <b>Schedule conflict</b> — you're committed to {blockedByRoute} until {blockedUntil}. Accept button
          disabled.
        </div>
      )}

      {blocked && suggestion && (
        <button
          onClick={(e) => {
            e.stopPropagation();
            suggestion.onView();
          }}
          className="w-full text-left bg-amber/5 border border-amber/20 rounded-lg px-3 py-2 mt-2 text-xs hover:border-amber/40 transition-colors"
        >
          <span className="text-amber font-medium">AI suggests instead:</span>{" "}
          <span className="text-white/70">
            {suggestion.origin} → {suggestion.dest} on {suggestion.pickupDate} — nets ${suggestion.net.toLocaleString()} with no
            conflict.
          </span>{" "}
          <span className="text-amber underline">View →</span>
        </button>
      )}
    </div>
  );
}
