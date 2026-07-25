# ════════════════════════════════════════════════════════════════
# Free, $0/mo toll estimation — deliberately NOT a live toll API.
#
# Real live per-route tolls (e.g. TollGuru, Tollsmart) require a paid
# plan (~$80-260/mo minimum) with no meaningful free tier, and were
# explicitly deferred for that reason. This is the interim, no-cost
# alternative: a static per-state toll-heaviness tier, applied per
# INDIVIDUAL LOAD based on its actual origin/destination states —
# a real improvement over the single flat $0.05/mi number every load
# used to get regardless of route, even though it's still an estimate
# rather than a routed, plaza-by-plaza toll calculation.
#
# Tiers are based on well-known real toll infrastructure: states with
# major toll turnpikes/tunnels/bridges/expressways score "high"; states
# with some toll roads but not a dominant corridor score "moderate";
# everything else (most interstate highway mileage in the US is toll-
# free) scores "low".
# ════════════════════════════════════════════════════════════════

TOLL_RATE_BY_TIER = {
    "high": 0.14,
    "moderate": 0.07,
    "low": 0.025,
}

# "high" — states with a dominant, well-known toll turnpike/tunnel/bridge
# network that most interstate freight routes through that state will
# actually encounter (NJ Turnpike, PA Turnpike, NY Thruway, Ohio Turnpike,
# Indiana Toll Road, Illinois Tollway, Mass Pike, Delaware Memorial Bridge,
# West Virginia Turnpike, Florida's Turnpike + numerous expressways, NH
# tolls on I-95/I-93).
#
# "moderate" — states with real but less pervasive tolling (Dallas/Houston/
# Austin managed toll lanes in TX, DC-area/Richmond express lanes in VA,
# North Carolina's Triangle Expressway/I-77 express lanes, Georgia's
# Peach Pass express lanes, California bridge tolls, Colorado's E-470/
# express lanes).
#
# Everything else defaults to "low" — most US interstate mileage remains
# genuinely toll-free.
STATE_TOLL_TIER = {
    # high
    "NJ": "high", "PA": "high", "NY": "high", "OH": "high", "IN": "high",
    "IL": "high", "MA": "high", "DE": "high", "WV": "high", "FL": "high",
    "NH": "high",
    # moderate
    "TX": "moderate", "VA": "moderate", "NC": "moderate", "GA": "moderate",
    "CA": "moderate", "CO": "moderate", "MD": "moderate", "KS": "moderate",
    "OK": "moderate", "KY": "moderate", "ME": "moderate",
}

_TIER_RANK = {"low": 0, "moderate": 1, "high": 2}


def _state_from_city_string(city: str) -> str:
    """'Fort Worth, TX' -> 'TX'. Defensive against missing/malformed input."""
    if not city or "," not in city:
        return ""
    return city.split(",")[-1].strip().upper()


def estimate_toll_rate(origin: str, dest: str) -> float:
    """
    Returns a $/mile toll estimate for a load based on its origin and
    destination states — takes whichever endpoint has the higher toll
    tier (a load touching NJ at either end gets the NJ-level estimate,
    even if the other endpoint is toll-free), since that reflects real
    routing risk better than averaging the two.
    """
    origin_tier = STATE_TOLL_TIER.get(_state_from_city_string(origin), "low")
    dest_tier = STATE_TOLL_TIER.get(_state_from_city_string(dest), "low")
    tier = origin_tier if _TIER_RANK[origin_tier] >= _TIER_RANK[dest_tier] else dest_tier
    return TOLL_RATE_BY_TIER[tier]


def toll_estimate_detail(origin: str, dest: str) -> dict:
    """Same as estimate_toll_rate() but returns the tier + rate together,
    for surfacing a short explanation in the UI (e.g. 'High toll corridor
    — NJ/PA turnpike network')."""
    origin_tier = STATE_TOLL_TIER.get(_state_from_city_string(origin), "low")
    dest_tier = STATE_TOLL_TIER.get(_state_from_city_string(dest), "low")
    tier = origin_tier if _TIER_RANK[origin_tier] >= _TIER_RANK[dest_tier] else dest_tier
    return {
        "tier": tier,
        "ratePerMile": TOLL_RATE_BY_TIER[tier],
        "note": {
            "high": "High toll corridor — major turnpike/tunnel/bridge network",
            "moderate": "Moderate tolls — some managed/express lanes likely",
            "low": "Low toll exposure — mostly toll-free interstate",
        }[tier],
    }
