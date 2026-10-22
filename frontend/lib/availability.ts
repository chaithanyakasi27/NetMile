// ════════════════════════════════════════════════════════════════
// Conflict detection — ported from the backend's real enforcement in
// carrier_router.py (_find_booking_conflict / _load_date_range /
// _parse_display_date). bookedLoads() is the single source of truth;
// there is no local cache and no separate "blocked ranges" concept —
// a load conflicts only if its pickup->delivery range truly overlaps
// an active booking's range.
// ════════════════════════════════════════════════════════════════

export type BookedLoad = {
  _id?: string;
  loadRef: string;
  origin: string;
  dest: string;
  pickupDate: string; // "Jul 26" — no year
  deliveryDeadline?: string; // "Jul 27" or empty/missing
  miles?: number;
  status: string;
};

export type ConflictInfo = {
  loadRef: string;
  route: string;
  start: string;
  end: string;
};

/** 'Jul 25' -> Date(this_year, 6, 25). Loads carry no year in their display
 * date, so — same assumption the backend's _parse_display_date makes — we
 * anchor to the current year. Returns null for anything that doesn't parse. */
function parseDisplayDate(s: string | undefined | null): Date | null {
  if (!s) return null;
  const year = new Date().getFullYear();
  const d = new Date(`${s} ${year}`);
  return isNaN(d.getTime()) ? null : d;
}

/** Pickup -> delivery range for a load, matching backend's _load_date_range
 * exactly: falls back to a single-day range (end = start) when there's no
 * deliveryDeadline, rather than estimating from miles. */
function loadDateRange(pickupDate: string, deliveryDeadline?: string): [Date, Date] | null {
  const start = parseDisplayDate(pickupDate);
  if (!start) return null;
  const end = parseDisplayDate(deliveryDeadline) ?? start;
  return start <= end ? [start, end] : [end, start];
}

/** True range overlap — matches backend _find_booking_conflict exactly.
 * loadRef is NOT part of the conflict test, only used to label the result. */
export function findBookingConflict(
  candidatePickupDate: string,
  candidateDeliveryDeadline: string | undefined,
  activeBookings: BookedLoad[]
): ConflictInfo | null {
  const candidateRange = loadDateRange(candidatePickupDate, candidateDeliveryDeadline);
  if (!candidateRange) return null;
  const [candStart, candEnd] = candidateRange;

  for (const booking of activeBookings) {
    if (booking.status === "delivered" || booking.status === "open") continue;
    const existingRange = loadDateRange(booking.pickupDate, booking.deliveryDeadline);
    if (!existingRange) continue;
    const [exStart, exEnd] = existingRange;
    if (candStart <= exEnd && exStart <= candEnd) {
      return {
        loadRef: booking.loadRef,
        route: `${booking.origin} → ${booking.dest}`,
        start: booking.pickupDate,
        end: booking.deliveryDeadline || booking.pickupDate,
      };
    }
  }
  return null;
}
