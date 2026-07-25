// ════════════════════════════════════════════════════════════════
// Simple client-side "blocked dates" store for accepted trips.
// Your backend has no scheduling/availability endpoints yet, so this
// lives in localStorage for now — it's per-browser, not synced across
// devices or persisted server-side. Good enough to demo the "auto-block
// my schedule" flow; move this to a real backend table when you're
// ready to make it durable and cross-device.
// ════════════════════════════════════════════════════════════════

export type BlockedRange = {
  start: string; // ISO date, inclusive
  end: string; // ISO date, inclusive
  loadRef: string;
  route: string; // "Origin → Dest" for display
};

const KEY = "netmile_carrier_blocked_dates";

export function getBlockedRanges(): BlockedRange[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

export function addBlockedRange(range: BlockedRange) {
  const ranges = getBlockedRanges();
  ranges.push(range);
  localStorage.setItem(KEY, JSON.stringify(ranges));
}

export function removeBlockedRange(loadRef: string) {
  const ranges = getBlockedRanges().filter((r) => r.loadRef !== loadRef);
  localStorage.setItem(KEY, JSON.stringify(ranges));
}

/** Does the given date (any parseable string) fall inside any blocked range? */
export function isDateBlocked(dateStr: string, ranges = getBlockedRanges()): BlockedRange | null {
  const year = new Date().getFullYear();
  const d = new Date(`${dateStr} ${year}`);
  if (isNaN(d.getTime())) return null;
  for (const r of ranges) {
    const start = new Date(r.start);
    const end = new Date(r.end);
    if (d >= start && d <= end) return r;
  }
  return null;
}
