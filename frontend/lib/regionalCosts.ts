export type Costs = { fuel: number; driverPay: number; insurance: number; maintenance: number; tolls: number };
export const DEFAULT_COSTS: Costs = { fuel: 0.6, driverPay: 0.45, insurance: 0.08, maintenance: 0.15, tolls: 0.05 };

// Regional non-fuel cost adjustments, informed by ATRI's Analysis of the
// Operational Costs of Trucking (national avg non-fuel: $1.854/mi,
// Northeast highest at $2.461/mi total, "South Central" cheapest at
// $2.107/mi total, West lowest driver wages at $0.690/mi). Fields with a
// directly reported ATRI figure are set to that number; fields ATRI didn't
// break out by region are left at the flat national default rather than
// guessed at. Mirrors app/services/freight_math.py on the backend.
// Single source of truth — Load Board and Trip Planner both import this,
// so the two never drift apart.
const REGIONAL_COST_OVERRIDES: Record<string, Partial<Costs>> = {
  Northeast: { driverPay: 0.846, insurance: 0.127, fuel: 0.505, tolls: 0.072 },
  Midwest: { driverPay: 0.771, insurance: 0.093, fuel: 0.473 },
  Southeast: { driverPay: 0.741, insurance: 0.106, fuel: 0.480 },
  West: { driverPay: 0.690, insurance: 0.090, fuel: 0.488 },
  South: { driverPay: 0.755, insurance: 0.104, fuel: 0.454 },
};

const STATE_TO_REGION: Record<string, string> = {
  CT: "Northeast", ME: "Northeast", MA: "Northeast", NH: "Northeast", RI: "Northeast", VT: "Northeast", NJ: "Northeast", NY: "Northeast", PA: "Northeast", DC: "Northeast",
  IL: "Midwest", IN: "Midwest", MI: "Midwest", OH: "Midwest", WI: "Midwest", IA: "Midwest", KS: "Midwest", MN: "Midwest", MO: "Midwest", NE: "Midwest", ND: "Midwest", SD: "Midwest",
  TX: "South", OK: "South", AR: "South", LA: "South", MS: "South", AL: "South",
  FL: "Southeast", GA: "Southeast", SC: "Southeast", NC: "Southeast", VA: "Southeast", WV: "Southeast", TN: "Southeast", KY: "Southeast",
  CA: "West", OR: "West", WA: "West", NV: "West", AZ: "West", UT: "West", ID: "West", MT: "West", WY: "West", CO: "West", NM: "West", AK: "West", HI: "West",
};

function regionForLoc(loc: string): string {
  const state = loc.split(",")[1]?.trim().toUpperCase();
  return (state && STATE_TO_REGION[state]) || "Midwest";
}

export function regionalDefaults(loc: string): Costs {
  const overrides = REGIONAL_COST_OVERRIDES[regionForLoc(loc)] || {};
  return { ...DEFAULT_COSTS, ...overrides };
}
