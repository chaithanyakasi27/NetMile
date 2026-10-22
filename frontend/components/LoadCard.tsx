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

const AVG_MPH = 50;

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
  rank,
  selected,
  blockedByRoute,
  blockedUntil,
  suggestion,
  onSelect,
  onViewAndAccept,
}: {
  load: Load;
  rank?: number;
  selected: boolean;
  blockedByRoute?: string;
  blockedUntil?: string;
  suggestion?: Suggestion;
  onSelect: () => void;
  onViewAndAccept: () => void;
}) {
  const l = load;
  const costs = (l.loadedCost || 0) + (l.deadheadCost || 0);
  const net = l.net ?? (l.rate - costs);
  const marginPct = l.marginPct ?? (l.rate ? Math.round(((l.rate - costs) / l.rate) * 100) : 0);
  const { estDelivery, driveHours } = estimateTiming(l.pickupDate, l.miles);
  const destMkt = l.market?.score != null ? Math.round(l.market.score) : null;
  const marginColor = marginPct >= 45 ? "text-green-400" : marginPct >= 30 ? "text-amber" : "text-red-400";
  const blocked = !!blockedByRoute;

  return (
    <div
      onClick={blocked ? undefined : onSelect}
      style={
        selected && !blocked
          ? { border: "2px solid #F5B301", boxShadow: "0 0 0 1px rgba(245,179,1,0.15)" }
          : undefined
      }
      className={`rounded-xl p-4 transition-colors relative ${
        blocked
          ? "bg-red-950/30 border border-red-800/50 cursor-not-allowed"
          : "card border border-ink-700 hover:border-ink-600 cursor-pointer"
      } ${selected && !blocked ? "" : ""}`}
    >
      {/* Rank + conflict badge row */}
      <div className="flex items-center gap-2 mb-2">
        {rank != null && (
          <span
            className={`text-[11px] font-bold px-2 py-0.5 rounded-md ${
              blocked ? "bg-red-900/60 text-red-300" : "bg-ink-700 text-white/50"
            }`}
          >
            #{rank}
          </span>
        )}
        {blocked && (
          <span className="inline-flex items-center gap-1 bg-red-600 text-white text-[10px] font-bold px-2 py-0.5 rounded-md tracking-wide">
            🚫 CONFLICT
          </span>
        )}
        <span className="text-[10px] text-white/25 ml-auto">{l.loadRef}</span>
      </div>

      {/* Route + rate + button */}
      <div className={`flex items-center justify-between gap-3 flex-wrap mb-3 ${blocked ? "opacity-70" : ""}`}>
        <div>
          <p className="font-semibold text-[15px]">
            {l.origin} <span className="text-white/40">→</span> {l.dest}
          </p>
          <p className="text-xs text-white/50 mt-0.5">
            {l.equipment} · {l.miles} mi · pickup {l.pickupDate} · {l.broker}
          </p>
        </div>
        <div className="text-right">
          <p className="text-amber font-bold text-lg">${net.toLocaleString()}</p>
          {l.netPerMile != null && <p className="text-[11px] text-white/40">${l.netPerMile.toFixed(2)}/mi net</p>}
        </div>
        <button
          disabled={blocked}
          onClick={(e) => {
            e.stopPropagation();
            onViewAndAccept();
          }}
          className={`whitespace-nowrap text-sm px-4 py-2 rounded-lg font-semibold transition-colors ${
            blocked
              ? "bg-red-900/40 text-red-400/60 border border-red-800/30 cursor-not-allowed"
              : "btn-primary"
          }`}
        >
          {blocked ? "Unavailable" : "View and accept"}
        </button>
      </div>

      {/* Inline cost breakdown — 4 stats matching old app layout */}
      <div className={`grid grid-cols-4 gap-2 border-t pt-2 mb-2 ${blocked ? "border-red-800/30 opacity-70" : "border-ink-700"}`}>
        <div>
          <p className="text-[9px] text-white/40 uppercase tracking-wide mb-0.5">Offered</p>
          <p className="text-[13px] font-semibold text-white">${l.rate.toLocaleString()}</p>
        </div>
        <div>
          <p className="text-[9px] text-white/40 uppercase tracking-wide mb-0.5">Costs</p>
          <p className="text-[13px] font-semibold text-red-400">-${Math.round(costs).toLocaleString()}</p>
        </div>
        <div>
          <p className="text-[9px] text-white/40 uppercase tracking-wide mb-0.5">Dest mkt</p>
          <p className="text-[13px] font-semibold text-amber">{destMkt != null ? `${destMkt}/100` : "—"}</p>
        </div>
        <div>
          <p className="text-[9px] text-white/40 uppercase tracking-wide mb-0.5">Net margin</p>
          <p className={`text-[13px] font-semibold ${marginColor}`}>{marginPct}%</p>
        </div>
      </div>

      {/* Timing row */}
      <div className={`flex flex-wrap gap-x-4 text-[11px] text-white/40 ${blocked ? "opacity-70" : ""}`}>
        <span>Delivery <b className="text-white/60">{estDelivery}</b></span>
        <span>Drive <b className="text-white/60">{driveHours.toFixed(1)}h</b></span>
      </div>

      {/* Conflict message */}
      {blocked && (
        <div className="bg-red-900/30 border border-red-700/40 rounded-lg px-3 py-2 mt-3 text-xs text-red-300">
          <b>Schedule conflict</b> — you're committed to {blockedByRoute}
          {blockedUntil ? ` until ${blockedUntil}` : ""}. Accept button disabled.
        </div>
      )}

      {/* AI suggestion */}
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
            {suggestion.origin} → {suggestion.dest} on {suggestion.pickupDate} — nets ${suggestion.net.toLocaleString()} with no conflict.
          </span>{" "}
          <span className="text-amber underline">View →</span>
        </button>
      )}
    </div>
  );
}
