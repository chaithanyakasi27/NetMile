# ════════════════════════════════════════════════════════════════
# Freight math — net profit, deadhead cost, market scoring.
# This is the server-side source of truth.
# ════════════════════════════════════════════════════════════════
import math
from typing import Callable

from app.services.toll_estimate_service import toll_estimate_detail

DEFAULT_COSTS = {
    "fuel": 0.60,
    "driverPay": 0.45,
    "insurance": 0.08,
    "maintenance": 0.15,
    "tolls": 0.05,
}

# Standard loaded Class-8 truck fuel economy used to convert a live
# $/gallon diesel price into a $/mile fuel cost. 6.5 mpg is the
# widely-cited industry average for a loaded dry van/reefer combo.
ASSUMED_TRUCK_MPG = 6.5


def live_fuel_cost_per_mile(price_per_gallon: float, mpg: float = ASSUMED_TRUCK_MPG) -> float:
    """Convert a live $/gallon diesel price into $/mile fuel cost."""
    if not price_per_gallon or price_per_gallon <= 0:
        return DEFAULT_COSTS["fuel"]
    return round(price_per_gallon / mpg, 3)


# Regional non-fuel cost adjustments, informed by ATRI's Analysis of the
# Operational Costs of Trucking (national avg non-fuel: $1.854/mi,
# Northeast highest at $2.461/mi total, "South Central" cheapest at
# $2.107/mi total, West lowest driver wages at $0.690/mi). Fields with a
# directly reported ATRI figure are set to that number; fields ATRI didn't
# break out by region are left at the flat national default rather than
# guessed at. This is a benchmark starting point — every field stays
# user-editable in the cost panel exactly as before.
REGIONAL_COST_OVERRIDES = {
    # Real ATRI Operational Costs of Trucking, 2024 data year (per-mile).
    # Maintenance not broken out in the source table by region — kept at
    # the flat baseline for all regions rather than guessing.
    "Northeast": {"driverPay": 0.846, "insurance": 0.127, "fuel": 0.505, "tolls": 0.072},
    "Midwest": {"driverPay": 0.771, "insurance": 0.093, "fuel": 0.473},
    "Southeast": {"driverPay": 0.741, "insurance": 0.106, "fuel": 0.480},
    "West": {"driverPay": 0.690, "insurance": 0.090, "fuel": 0.488},
    # Source table's fifth region is "South Central," not "South" — the
    # closest real match to this app's 5-region split, applied here as
    # an assumption rather than a confirmed 1:1 mapping.
    "South": {"driverPay": 0.755, "insurance": 0.104, "fuel": 0.454},
}

STATE_TO_REGION = {
    "CT": "Northeast", "ME": "Northeast", "MA": "Northeast", "NH": "Northeast", "RI": "Northeast",
    "VT": "Northeast", "NJ": "Northeast", "NY": "Northeast", "PA": "Northeast", "DC": "Northeast",
    "IL": "Midwest", "IN": "Midwest", "MI": "Midwest", "OH": "Midwest", "WI": "Midwest",
    "IA": "Midwest", "KS": "Midwest", "MN": "Midwest", "MO": "Midwest", "NE": "Midwest",
    "ND": "Midwest", "SD": "Midwest",
    "TX": "South", "OK": "South", "AR": "South", "LA": "South", "MS": "South", "AL": "South",
    "FL": "Southeast", "GA": "Southeast", "SC": "Southeast", "NC": "Southeast", "VA": "Southeast",
    "WV": "Southeast", "TN": "Southeast", "KY": "Southeast",
    "CA": "West", "OR": "West", "WA": "West", "NV": "West", "AZ": "West", "UT": "West",
    "ID": "West", "MT": "West", "WY": "West", "CO": "West", "NM": "West", "AK": "West", "HI": "West",
}


def region_for_loc(loc: str | None) -> str:
    """Map a 'City, ST' string to one of the 5 ATRI regions. Defaults to
    Midwest for unrecognized/missing state codes, matching the old app."""
    parts = (loc or "").split(",")
    state = parts[1].strip().upper() if len(parts) > 1 else ""
    return STATE_TO_REGION.get(state, "Midwest")


def regional_defaults(loc: str | None) -> dict:
    """Cost profile seeded with ATRI regional overrides for the given
    origin location, falling back to DEFAULT_COSTS for any field the
    region doesn't override. Every field remains user-editable after
    this — it's just the starting point, same as the old app's
    'auto-applied' cost profile."""
    overrides = REGIONAL_COST_OVERRIDES.get(region_for_loc(loc), {})
    return {**DEFAULT_COSTS, **overrides}


def apply_live_fuel(costs: dict, live_price_per_gallon: float | None) -> dict:
    """
    Return a copy of `costs` with the fuel line overridden by today's
    live EIA diesel price, if one is available. Only the fuel line
    is ever auto-updated — driver pay, insurance, maintenance, and
    tolls stay as the driver entered them.
    """
    if not live_price_per_gallon:
        return costs
    return {**costs, "fuel": live_fuel_cost_per_mile(live_price_per_gallon)}


def effective_miles(load_miles: float, real_road_miles: float | None) -> float:
    """
    Prefer real OpenRouteService road-network miles over the
    dataset's recorded mileage, when available. A meaningful gap
    between the two (>5%) usually means the recorded mileage was a
    straight-line estimate, not actual driving distance.
    """
    if not real_road_miles or real_road_miles <= 0:
        return load_miles
    return real_road_miles


def cost_per_mile(costs: dict) -> float:
    return round(sum(costs.values()), 2)


def calc_net(miles: float, rate: float, deadhead_miles: float, costs: dict) -> dict:
    """Calculate true net profit for a load given deadhead miles and a cost profile."""
    vc = cost_per_mile(costs)
    loaded_cost = miles * vc
    deadhead_cost = deadhead_miles * (costs["fuel"] * 0.88)
    net = rate - loaded_cost - deadhead_cost
    total_miles = miles + max(deadhead_miles, 1)

    return {
        "net": round(net),
        "netPerMile": round(net / total_miles, 2),
        "grossPerMile": round(rate / miles, 2),
        "marginPct": round((net / rate) * 100),
        "loadedCost": round(loaded_cost),
        "deadheadCost": round(deadhead_cost),
    }


def haversine_miles(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Haversine distance in miles between two lat/lng points."""
    r = 3958.8
    to_rad = math.radians
    d_lat = to_rad(lat2 - lat1)
    d_lng = to_rad(lng2 - lng1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(to_rad(lat1)) * math.cos(to_rad(lat2)) * math.sin(d_lng / 2) ** 2
    )
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def rank_loads_by_net_profit(
    loads: list[dict],
    market_lookup: Callable[[str], dict],
    costs: dict,
) -> list[dict]:
    """
    Rank a list of loads (already filtered to an origin/equipment) by true
    net profit + destination market strength + estimated reload speed
    (cycle time bonus for shorter hauls).
    """
    ranked = []
    for load in loads:
        # Per-load toll estimate overrides the carrier's flat tolls
        # default — same precedent as apply_live_fuel() always overriding
        # the static fuel line, just for tolls instead, based on this
        # specific load's actual origin/destination states rather than
        # one number applied to every load in the batch.
        toll_detail = toll_estimate_detail(load["origin"], load["dest"])
        load_costs = {**costs, "tolls": toll_detail["ratePerMile"]}
        profit = calc_net(load["miles"], load["rate"], 0, load_costs)
        market = market_lookup(load["dest"])
        cycle_bonus = max(0, 30 - (load["miles"] / 1000) * 15)
        score = (
            max(0, profit["netPerMile"]) * 40
            + market["score"] * 0.32
            + cycle_bonus
        )
        ranked.append(
            {
                **load,
                **profit,
                "deadheadMiles": 0,
                "market": market,
                "tollEstimate": toll_detail,
                "score": round(score, 4),
            }
        )
    ranked.sort(key=lambda x: x["score"], reverse=True)
    return ranked
