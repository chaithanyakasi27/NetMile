import { carrierApi } from "@/lib/api";
import { regionalDefaults } from "@/lib/regionalCosts";

export type TripLeg = {
  load: any;
  isFinalLeg: boolean; // arrived within threshold of the current goal (target or home)
  hos: HosResult;
  timing: { pickup: Date; delivery: Date; free: Date };
};

const ARRIVAL_THRESHOLD_MI = 75; // "close enough" to the goal to call it reached
const MAX_HOPS = 15; // old app allows up to 40; capped lower here to bound API round-trips

// ── HOS-aware multi-day timing, ported from the original app ─────────
export type HosResult = {
  driveHours: number;
  restBreaks: number;
  transitDays: number;
  totalHours: number;
};

export function calcHOS(miles: number): HosResult {
  const AVG_MPH = 55;
  const MAX_DRIVE_H = 8;
  const REST_H = 10;
  const rawDrive = miles / AVG_MPH;
  const transitDays = Math.max(1, Math.ceil(rawDrive / MAX_DRIVE_H));
  const restBreaks = transitDays - 1; // one rest period between each driving day
  const totalHours = rawDrive + restBreaks * REST_H;
  return {
    driveHours: Math.round(rawDrive * 10) / 10,
    restBreaks,
    transitDays,
    totalHours: Math.round(totalHours * 10) / 10,
  };
}

export function calcLoadTiming(load: any, startFrom: Date) {
  const hos = calcHOS(load.miles);
  const delivery = new Date(startFrom.getTime() + hos.totalHours * 3600 * 1000);
  const free = new Date(delivery.getTime() + 2 * 3600 * 1000); // +2h unloading
  return { pickup: startFrom, delivery, free, hos };
}

// ── Haversine + city coordinate resolution ────────────────────────────
export function haversineMiles(lat1: number, lng1: number, lat2: number, lng2: number) {
  const R = 3958.8;
  const toRad = (d: number) => (d * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

type CityCoordMap = Record<string, [number, number]>;

/** Builds a city→[lat,lng] lookup from the real 99-market list (exact
 * name match first, then loose substring match), same resolution order
 * as the original app's resolveCityCoords. */
function resolveCityCoords(cityName: string, coordMap: CityCoordMap): [number, number] | null {
  if (!cityName) return null;
  if (coordMap[cityName]) return coordMap[cityName];
  const needle = cityName.trim().toLowerCase();
  const exactKey = Object.keys(coordMap).find((c) => c.toLowerCase() === needle);
  if (exactKey) return coordMap[exactKey];
  const partialKey = Object.keys(coordMap).find(
    (c) => c.toLowerCase().includes(needle) || needle.includes(c.split(",")[0].toLowerCase())
  );
  return partialKey ? coordMap[partialKey] : null;
}

function loadDestCoords(load: any, coordMap: CityCoordMap): [number, number] | null {
  if (typeof load.destLat === "number" && typeof load.destLng === "number") return [load.destLat, load.destLng];
  return resolveCityCoords(load.dest, coordMap);
}

/** Is this destination one of the known markets? Same exact/loose match
 * rules as resolveCityCoords, so "known" here means "search from here is
 * likely to actually return loads." */
function isKnownMarket(cityName: string, coordMap: CityCoordMap): boolean {
  if (!cityName) return false;
  if (coordMap[cityName]) return true;
  const needle = cityName.trim().toLowerCase();
  return Object.keys(coordMap).some(
    (c) => c.toLowerCase() === needle || c.toLowerCase().includes(needle) || needle.includes(c.split(",")[0].toLowerCase())
  );
}

async function loadCoordMap(): Promise<CityCoordMap> {
  const { markets } = await carrierApi.markets();
  const map: CityCoordMap = {};
  for (const m of markets) {
    if (typeof m.lat === "number" && typeof m.lng === "number") map[m.city] = [m.lat, m.lng];
  }
  return map;
}

// ── Sequential planner: chains real loads toward a goal, scoring each
// candidate by net profit adjusted for how much closer it actually gets
// the truck — not pure profit, and not a blind "does the city name match"
// check. Ported from the original app's autoPlanWeek(). ──────────────
export async function planTrip({
  origin,
  destination,
  equipment,
  tripType,
  startDate,
}: {
  origin: string;
  destination: string;
  equipment: string;
  tripType: "One-way" | "Round trip" | "Any";
  startDate?: string; // ISO date string e.g. "2026-07-27" — defaults to today
}): Promise<{ legs: TripLeg[]; reachedDestination: boolean; note: string | null }> {
  const coordMap = await loadCoordMap();
  const targetCoords = resolveCityCoords(destination, coordMap);
  const homeCoords = resolveCityCoords(origin, coordMap);

  if (!targetCoords) {
    return {
      legs: [],
      reachedDestination: false,
      note: `Couldn't find coordinates for "${destination}" among known markets — try a major hub city.`,
    };
  }

  const avoid = new Set<string>();
  const legs: TripLeg[] = [];
  let currentCity = origin;
  let currentCoords = homeCoords;
  let priorCity: string | null = null;
  // Start from the user's requested date if provided, otherwise today.
  let cursor = startDate ? new Date(startDate + "T00:00:00") : new Date();
  let headingHome = false;
  let reachedDestination = false;
  let ranOutOfLoads = false;

  for (let hop = 0; hop < MAX_HOPS; hop++) {
    let candidates: any[];
    try {
      const data = await carrierApi.searchLoads(currentCity, equipment, regionalDefaults(currentCity), 500);
      candidates = (data.loads || []).filter((l: any) => !avoid.has(l._id));
    } catch {
      candidates = [];
    }
    if (candidates.length === 0) {
      ranOutOfLoads = true;
      break;
    }

    // Block immediately backtracking to the city we just left, unless
    // it's genuinely the only option (dead-end city).
    const nonBacktrack = priorCity ? candidates.filter((l) => l.dest !== priorCity) : candidates;
    const pool = nonBacktrack.length ? nonBacktrack : candidates;

    const goal = headingHome ? homeCoords : targetCoords;
    let chosen: any;
    if (goal && currentCoords) {
      const distFromHere = haversineMiles(currentCoords[0], currentCoords[1], goal[0], goal[1]);
      const withProgress = pool.map((l) => {
        const destC = loadDestCoords(l, coordMap);
        const distAfter = destC ? haversineMiles(destC[0], destC[1], goal[0], goal[1]) : distFromHere;
        const progressMiles = distFromHere - distAfter; // positive = closer to goal
        return { l, progressMiles };
      });

      // Direction is a real filter, not just a small tiebreaker — a
      // $5,000 load to the opposite coast should never outrank a $500
      // load that's actually heading toward the goal. Only candidates
      // making genuine progress are eligible; if none exist, fall back
      // to whichever candidate loses the least ground.
      const movingForward = withProgress.filter((x) => x.progressMiles > 0);
      const eligible = movingForward.length ? movingForward : withProgress;

      // Known-market destinations (one of the 99 FAF5 hubs) are only a
      // soft preference, not a requirement — a real, geocoded load to an
      // unlisted city (e.g. a vendor-posted load to Oklahoma City) is
      // still a completely valid leg and must stay eligible. Hard-
      // excluding non-hub destinations here used to silently drop every
      // vendor-posted load to a non-hub city from consideration, no
      // matter how well it scored. Known-market status is folded into
      // the score below as a small bonus instead, on par with the same
      // 0.15 npm tie tolerance used for the progress tiebreak — it can
      // only tip genuinely close calls, never override a real npm edge.
      const scoringPool = eligible;
      const KNOWN_MARKET_BONUS = 0.15;

      // Among directionally-sound candidates, rank by net-per-mile
      // (not raw dollar net) so a long, barely-profitable haul doesn't
      // beat a short, genuinely efficient one just because its total
      // dollar figure is bigger — then use progress as the tiebreaker.
      scoringPool.sort((a, b) => {
        const npmA = (a.l.net ?? 0) / Math.max(1, a.l.miles ?? 1) + (isKnownMarket(a.l.dest, coordMap) ? KNOWN_MARKET_BONUS : 0);
        const npmB = (b.l.net ?? 0) / Math.max(1, b.l.miles ?? 1) + (isKnownMarket(b.l.dest, coordMap) ? KNOWN_MARKET_BONUS : 0);
        if (Math.abs(npmB - npmA) > 0.15) return npmB - npmA;
        return b.progressMiles - a.progressMiles;
      });
      chosen = scoringPool[0].l;
    } else {
      chosen = [...pool].sort((a, b) => (b.net ?? 0) - (a.net ?? 0))[0];
    }

    const timing = calcLoadTiming(chosen, cursor);
    const destC = loadDestCoords(chosen, coordMap);
    const distToGoal = destC && goal ? haversineMiles(destC[0], destC[1], goal[0], goal[1]) : Infinity;
    const arrivedThisLeg = distToGoal <= ARRIVAL_THRESHOLD_MI;

    legs.push({ load: chosen, isFinalLeg: arrivedThisLeg, hos: timing.hos, timing });
    avoid.add(chosen._id);
    cursor = timing.free;
    priorCity = currentCity;
    currentCity = chosen.dest;
    currentCoords = destC || currentCoords;

    if (arrivedThisLeg) {
      if (tripType === "Round trip" && !headingHome) {
        headingHome = true; // reached target — now head back toward home base
        reachedDestination = true;
      } else {
        reachedDestination = true;
        break;
      }
    }
  }

  let note: string | null = null;
  if (!reachedDestination) {
    note = ranOutOfLoads
      ? `Ran out of nearby loads while heading toward ${destination} — showing the route as far as it got.`
      : `Couldn't fully reach ${destination} within a reasonable number of hops — showing the best route found so far.`;
  } else if (tripType === "Round trip" && !legs[legs.length - 1]?.isFinalLeg) {
    note = "Outbound route reached the destination, but couldn't chain a return leg back to your base yet.";
  }

  return { legs, reachedDestination, note };
}

export function tripTotals(legs: TripLeg[]) {
  const profit = legs.reduce((sum, l) => sum + (l.load.net ?? 0), 0);
  const loadedMiles = legs.reduce((sum, l) => sum + (l.load.miles ?? 0), 0);
  const totalMiles = legs.reduce((sum, l) => sum + (l.load.miles ?? 0) + (l.load.deadheadMiles ?? 0), 0);
  const util = totalMiles > 0 ? Math.round((loadedMiles / totalMiles) * 100) : 0;
  const spanDays = legs.length ? legs.reduce((sum, l) => sum + l.hos.transitDays, 0) : 0;
  return { profit: Math.round(profit), util, spanDays };
}
