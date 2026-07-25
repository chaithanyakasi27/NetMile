# ════════════════════════════════════════════════════════════════
# Routing service — wraps OpenRouteService for real road-network
# driving distance between two points, replacing the straight-line
# haversine estimate used elsewhere in freight_math.py.
#
# Free key (no credit card): https://openrouteservice.org/dev/#/signup
# Free tier: ~2,000 requests/day, 40 requests/minute.
#
# Stays unused (callers fall back to haversine) until ORS_API_KEY
# is set in .env.
# ════════════════════════════════════════════════════════════════
import httpx

from app.core.config import settings

ORS_GEOCODE_URL = "https://api.openrouteservice.org/geocode/search"


async def geocode_city(city_text: str) -> dict | None:
    """
    Convert a free-text city string (e.g. "Chicago, IL") into real
    coordinates via OpenRouteService's free geocoding endpoint (Pelias).

    Returns: {"lat": float, "lng": float, "matchedLabel": str} or None
    if ORS isn't configured, the lookup fails, or nothing matches —
    callers treat None as "no coordinates available" and skip storing
    them, exactly like a load that was never geocoded. Never raises,
    so a flaky geocode call never blocks a vendor from posting a load.
    """
    if not settings.ors_is_live or not city_text or not city_text.strip():
        return None

    params = {
        "api_key": settings.ors_api_key,
        "text": city_text.strip(),
        "size": 1,
        # Bias toward US locality/region matches (cities, not streets)
        # since freight lanes are always city-to-city.
        "layers": "locality,region,county",
        "boundary.country": "US",
    }

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            res = await client.get(ORS_GEOCODE_URL, params=params)
    except httpx.RequestError as exc:
        print(f"[geocode] ORS request failed for {city_text!r}: {exc}")
        return None

    if res.status_code != 200:
        print(f"[geocode] ORS returned {res.status_code} for {city_text!r}")
        return None

    try:
        features = res.json().get("features", [])
        if not features:
            return None
        best = features[0]
        lng, lat = best["geometry"]["coordinates"]  # GeoJSON order is [lng, lat]
        label = best.get("properties", {}).get("label", city_text)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        print(f"[geocode] Unexpected ORS geocode response shape for {city_text!r}: {exc}")
        return None

    return {"lat": round(float(lat), 5), "lng": round(float(lng), 5), "matchedLabel": label}

# HGV (Heavy Goods Vehicle) profile — ORS's truck-aware routing.
# Falls back to driving-car if the account/tier doesn't support HGV.
ORS_DRIVING_PROFILE = "driving-hgv"
ORS_BASE_URL = "https://api.openrouteservice.org/v2/directions"
# /geojson suffix returns full route coordinates (not just the summary),
# so the frontend can draw the actual road path on a map, not a straight line.
ORS_GEOJSON_SUFFIX = "/geojson"


def _hgv_weight_options(weight_lbs: float | None) -> dict:
    """
    ORS's driving-hgv profile can route AROUND roads and bridges that
    don't support a given vehicle weight, but only if we actually tell
    it the load's real weight — without this, "HGV routing" just means
    "trucks can't use footpaths," not genuine weight-restriction
    avoidance. Every load already carries a real weightLbs figure, so
    this uses it instead of routing generically.

    Only meaningful on the driving-hgv profile — ORS does not support
    vehicle restrictions on driving-car, so callers must not attach
    this when they've fallen back to the car profile.
    """
    if not weight_lbs or weight_lbs <= 0:
        return {}
    weight_tonnes = round(weight_lbs / 2204.62, 2)
    return {"options": {"profile_params": {"restrictions": {"weight": weight_tonnes}}}}


async def fetch_road_distance_miles(
    origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float,
    weight_lbs: float | None = None,
) -> dict:
    """
    Fetch real road-network driving distance + duration + route geometry
    between two coordinates via OpenRouteService.

    `weight_lbs`, when provided, is passed to ORS as a real vehicle
    weight restriction on the driving-hgv profile — the route returned
    then genuinely avoids roads/bridges posted below that weight, not
    just a generic "truck" profile ignoring the load's actual weight.

    Returns: {"miles": float, "durationHours": float, "profile": str,
              "route": [[lat, lng], ...], "weightAware": bool}
    Raises on any failure — callers catch this and fall back to
    haversine_miles() + a straight line, so a flaky ORS response
    never breaks the app.
    """
    if not settings.ors_is_live:
        raise RuntimeError("ORS_API_KEY not configured — using haversine estimate instead")

    url = f"{ORS_BASE_URL}/{ORS_DRIVING_PROFILE}{ORS_GEOJSON_SUFFIX}"
    headers = {
        "Authorization": settings.ors_api_key,
        "Content-Type": "application/json",
    }
    # ORS expects [lng, lat] order, not [lat, lng]
    body = {
        "coordinates": [[origin_lng, origin_lat], [dest_lng, dest_lat]], "units": "mi",
        **_hgv_weight_options(weight_lbs),
    }

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            res = await client.post(url, headers=headers, json=body)
    except httpx.RequestError as exc:
        raise RuntimeError(f"OpenRouteService request failed: {exc}") from exc

    if res.status_code in (403, 404):
        # HGV profile unavailable on this ORS account tier (free tier
        # commonly returns 403, some setups return 404) — retry with
        # the standard car profile, which is available on every tier.
        return await _fetch_with_fallback_profile(origin_lat, origin_lng, dest_lat, dest_lng)

    if res.status_code == 401:
        raise RuntimeError("OpenRouteService returned 401 — check ORS_API_KEY is correct")

    if res.status_code == 429:
        raise RuntimeError("OpenRouteService rate limit hit (free tier: ~40/min, ~2k/day) — try again shortly")

    if res.status_code != 200:
        raise RuntimeError(f"OpenRouteService returned {res.status_code}: {res.text[:200]}")

    return _parse_ors_geojson_response(res.json(), ORS_DRIVING_PROFILE, weight_aware=bool(weight_lbs))


async def _fetch_with_fallback_profile(
    origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float
) -> dict:
    url = f"{ORS_BASE_URL}/driving-car{ORS_GEOJSON_SUFFIX}"
    headers = {"Authorization": settings.ors_api_key, "Content-Type": "application/json"}
    body = {"coordinates": [[origin_lng, origin_lat], [dest_lng, dest_lat]], "units": "mi"}

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            res = await client.post(url, headers=headers, json=body)
    except httpx.RequestError as exc:
        raise RuntimeError(f"OpenRouteService fallback request failed: {exc}") from exc

    if res.status_code != 200:
        raise RuntimeError(f"OpenRouteService fallback returned {res.status_code}: {res.text[:200]}")

    return _parse_ors_geojson_response(res.json(), "driving-car", weight_aware=False)


def _parse_ors_geojson_response(payload: dict, profile: str, weight_aware: bool = False) -> dict:
    try:
        feature = payload["features"][0]
        summary = feature["properties"]["summary"]
        miles = float(summary["distance"])  # already in miles (units=mi)
        duration_hours = float(summary["duration"]) / 3600
        # GeoJSON coordinates are [lng, lat] — swap to [lat, lng] for
        # Leaflet, which is what the frontend map library expects.
        raw_coords = feature["geometry"]["coordinates"]
        route = [[c[1], c[0]] for c in raw_coords]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError(f"Unexpected OpenRouteService response shape: {exc}") from exc

    return {
        "miles": round(miles, 1),
        "durationHours": round(duration_hours, 2),
        "profile": profile,
        "route": route,
        "weightAware": weight_aware,
    }


ORS_MAX_ALTERNATIVES = 3

# ORS's alternative_routes feature refuses long lanes — the free/public
# instance rejects it with error code 2004 once the approximated route
# exceeds 100,000m (~62mi) straight-line. Almost every real freight lane
# is longer than that, so this isn't an edge case — it's the common path.
# When we see it, we fall back to a normal single-route request (same as
# fetch_road_distance_miles) instead of giving up and losing the real
# road route entirely.
ORS_ALT_ROUTES_DISTANCE_LIMIT_CODE = "2004"


class _AltRoutesTooLongError(Exception):
    """Internal signal: ORS rejected alternative_routes for exceeding
    its distance cap — not a real failure, just means "fall back to a
    single route for this lane"."""


async def fetch_road_routes_multi(
    origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float,
    weight_lbs: float | None = None,
) -> list[dict]:
    """
    Fetch up to ORS_MAX_ALTERNATIVES real road-network route options
    between two coordinates.

    `weight_lbs`, when provided, makes every attempted route (both the
    native alternative_routes call and the waypoint-biased fallback)
    genuinely avoid roads/bridges below that weight limit on the
    driving-hgv profile — see _hgv_weight_options() for why this
    matters for heavy loads specifically.

    Short lanes (<~62mi): tries ORS's native alternative_routes feature
    first, which is the most accurate way to get genuine alternates.

    Longer lanes (the vast majority of real freight — this is the
    common path, not an edge case): ORS's free tier rejects
    alternative_routes outright (error 2004, distance cap ~62mi/100km).
    Instead of losing alternates entirely, we generate our own by
    routing through offset waypoints perpendicular to the direct path —
    ordinary ORS directions requests (no distance cap), so each result
    is still a real, ORS-computed road route, just biased toward a
    different highway corridor. Candidates that end up close to
    identical to the primary route (ORS often merges back onto the same
    interstate) are filtered out rather than shown as fake choices.

    Returns: [{"miles", "durationHours", "profile", "route", "weightAware"}, ...]
    ordered recommended-first. Raises on total failure — callers fall
    back to a straight-line estimate.
    """
    if not settings.ors_is_live:
        raise RuntimeError("ORS_API_KEY not configured — using haversine estimate instead")

    try:
        routes = await _fetch_alternatives(ORS_DRIVING_PROFILE, origin_lat, origin_lng, dest_lat, dest_lng, weight_lbs)
        if routes is not None:
            return routes
        routes = await _fetch_alternatives("driving-car", origin_lat, origin_lng, dest_lat, dest_lng, None)
        if routes is not None:
            return routes
    except _AltRoutesTooLongError:
        return await _fetch_waypoint_biased_routes(origin_lat, origin_lng, dest_lat, dest_lng, weight_lbs)

    raise RuntimeError("OpenRouteService: unable to fetch route alternatives on any available profile")


# How far off the direct path to push each candidate waypoint, as a
# fraction of the total straight-line distance. Small enough that ORS
# still picks a sane highway route through it, large enough to actually
# pull the path onto a different corridor rather than snapping straight
# back to the same interstate.
_WAYPOINT_OFFSET_FRACTION = 0.14

# Two candidates below this % distance difference from the primary
# route are treated as "the same road, not a real choice" and deduped.
_DEDUP_DISTANCE_THRESHOLD_PCT = 0.025


async def _fetch_waypoint_biased_routes(
    origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float,
    weight_lbs: float | None = None,
) -> list[dict]:
    profile = ORS_DRIVING_PROFILE if settings.ors_is_live else "driving-car"

    primary = await fetch_road_distance_miles(origin_lat, origin_lng, dest_lat, dest_lng, weight_lbs)
    results = [primary]
    used_profile = primary["profile"]  # honors HGV->car fallback already applied inside fetch_road_distance_miles
    # If the primary request fell back to driving-car, weight restrictions
    # aren't supported there either — don't pretend alternates honor them.
    effective_weight = weight_lbs if used_profile == ORS_DRIVING_PROFILE else None

    for side in (1, -1):
        if len(results) >= ORS_MAX_ALTERNATIVES:
            break
        wp_lat, wp_lng = _perpendicular_offset_point(
            origin_lat, origin_lng, dest_lat, dest_lng, side, _WAYPOINT_OFFSET_FRACTION
        )
        try:
            candidate = await _fetch_via_waypoint(
                used_profile, origin_lat, origin_lng, wp_lat, wp_lng, dest_lat, dest_lng, effective_weight
            )
        except Exception as exc:  # noqa: BLE001 — a failed alternate shouldn't break the primary route
            print(f"[routing] waypoint-biased alternate failed, skipping: {exc}")
            continue

        pct_diff = abs(candidate["miles"] - primary["miles"]) / primary["miles"]
        if pct_diff < _DEDUP_DISTANCE_THRESHOLD_PCT:
            continue  # ORS routed back onto essentially the same road — not a real choice

        results.append(candidate)

    return results


def _perpendicular_offset_point(
    origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float, side: int, fraction: float
) -> tuple[float, float]:
    """Midpoint of origin->dest, nudged perpendicular to the direct line
    by `fraction` of the total lat/lng span. `side` is +1 or -1 for
    which direction to nudge. Simple planar approximation — fine at
    freight-lane distances, no need for great-circle math here."""
    mid_lat = (origin_lat + dest_lat) / 2
    mid_lng = (origin_lng + dest_lng) / 2
    d_lat = dest_lat - origin_lat
    d_lng = dest_lng - origin_lng
    # Perpendicular vector to (d_lat, d_lng) is (-d_lng, d_lat)
    return (mid_lat + side * fraction * (-d_lng), mid_lng + side * fraction * d_lat)


async def _fetch_via_waypoint(
    profile: str,
    origin_lat: float, origin_lng: float,
    wp_lat: float, wp_lng: float,
    dest_lat: float, dest_lng: float,
    weight_lbs: float | None = None,
) -> dict:
    """Same as fetch_road_distance_miles but routes through an extra
    waypoint — a normal multi-coordinate ORS request, so it has none of
    alternative_routes' distance restrictions."""
    url = f"{ORS_BASE_URL}/{profile}{ORS_GEOJSON_SUFFIX}"
    headers = {"Authorization": settings.ors_api_key, "Content-Type": "application/json"}
    body = {
        "coordinates": [[origin_lng, origin_lat], [wp_lng, wp_lat], [dest_lng, dest_lat]],
        "units": "mi",
        **(_hgv_weight_options(weight_lbs) if profile == ORS_DRIVING_PROFILE else {}),
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        res = await client.post(url, headers=headers, json=body)

    if res.status_code != 200:
        raise RuntimeError(f"OpenRouteService waypoint route returned {res.status_code}: {res.text[:150]}")

    return _parse_ors_geojson_response(res.json(), profile, weight_aware=bool(weight_lbs and profile == ORS_DRIVING_PROFILE))


async def _fetch_alternatives(
    profile: str, origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float,
    weight_lbs: float | None = None,
) -> list[dict] | None:
    """Returns None (not raises) on a profile-unavailable response, so
    the caller can cleanly try the next profile. Raises
    _AltRoutesTooLongError when the lane is too long for ORS's
    alternative_routes distance cap. Raises RuntimeError for genuine
    errors (auth, rate limit, malformed response)."""
    url = f"{ORS_BASE_URL}/{profile}{ORS_GEOJSON_SUFFIX}"
    headers = {"Authorization": settings.ors_api_key, "Content-Type": "application/json"}
    weight_aware = bool(weight_lbs and profile == ORS_DRIVING_PROFILE)
    body = {
        "coordinates": [[origin_lng, origin_lat], [dest_lng, dest_lat]],
        "units": "mi",
        "alternative_routes": {
            "target_count": ORS_MAX_ALTERNATIVES,
            "weight_factor": 1.6,
            "share_factor": 0.6,
        },
        **(_hgv_weight_options(weight_lbs) if weight_aware else {}),
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post(url, headers=headers, json=body)
    except httpx.RequestError as exc:
        raise RuntimeError(f"OpenRouteService request failed: {exc}") from exc

    if res.status_code in (403, 404):
        return None

    if res.status_code == 401:
        raise RuntimeError("OpenRouteService returned 401 — check ORS_API_KEY is correct")

    if res.status_code == 429:
        raise RuntimeError("OpenRouteService rate limit hit (free tier: ~40/min, ~2k/day) — try again shortly")

    if res.status_code == 400 and ORS_ALT_ROUTES_DISTANCE_LIMIT_CODE in res.text:
        raise _AltRoutesTooLongError()

    if res.status_code != 200:
        raise RuntimeError(f"OpenRouteService returned {res.status_code}: {res.text[:200]}")

    payload = res.json()
    features = payload.get("features", [])
    if not features:
        raise RuntimeError("OpenRouteService returned no routes")

    out = []
    for feature in features[:ORS_MAX_ALTERNATIVES]:
        try:
            summary = feature["properties"]["summary"]
            miles = float(summary["distance"])
            duration_hours = float(summary["duration"]) / 3600
            raw_coords = feature["geometry"]["coordinates"]
            route = [[c[1], c[0]] for c in raw_coords]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise RuntimeError(f"Unexpected OpenRouteService response shape: {exc}") from exc
        out.append({
            "miles": round(miles, 1),
            "durationHours": round(duration_hours, 2),
            "profile": profile,
            "route": route,
            "weightAware": weight_aware,
        })
    return out
