# ════════════════════════════════════════════════════════════════
# Telematics service — pulls real vehicle GPS from a carrier's OWN
# Samsara or Motive account, using a token THEY generate from their
# own fleet dashboard. Unlike EIA/ORS/FMCSA/OWM (one server-side key
# for the whole app), this is per-carrier: each driver connects their
# own account, and we only ever hold the token they gave us.
#
# Samsara: Settings → API Tokens → Add Token (read-only Vehicle
#          Statistics scope is enough for location).
#          https://developers.samsara.com/docs/getting-started
# Motive:  Admin → Developers → request an API key.
#          https://developer-docs.gomotive.com/reference/getting-started-with-your-api
#
# Both fail safely — a bad/expired/revoked token raises a clean,
# catchable RuntimeError, never a crash. NetMile never validates or
# stores anything beyond what the carrier explicitly connects.
# ════════════════════════════════════════════════════════════════
import httpx

SAMSARA_LOCATIONS_URL = "https://api.samsara.com/fleet/vehicles/locations"
MOTIVE_LOCATIONS_URL = "https://api.gomotive.com/v3/vehicle_locations"

SUPPORTED_PROVIDERS = {"samsara", "motive"}


async def test_connection(provider: str, api_token: str) -> dict:
    """
    Validate a newly-entered token by making one real call. Used at
    connect-time so a carrier finds out immediately if they pasted
    the wrong token, rather than discovering it mid-trip.

    Returns the same shape as fetch_vehicle_location() on success.
    Raises RuntimeError with a clear reason on failure.
    """
    return await fetch_vehicle_location(provider, api_token)


async def fetch_vehicle_location(provider: str, api_token: str, vehicle_id: str = "") -> dict:
    """
    Fetch the most recent GPS location for a carrier's vehicle.

    Returns: {"lat": float, "lng": float, "speedMph": float|None,
              "headingDeg": float|None, "vehicleName": str, "asOf": str}
    Raises RuntimeError on any failure (bad token, no vehicles, network
    issue, unexpected response shape) — callers catch this and fall
    back to manual browser-GPS sharing, never crashing the trip view.
    """
    provider = (provider or "").strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        raise RuntimeError(f"Unsupported telematics provider: {provider!r}")
    if not api_token or not api_token.strip():
        raise RuntimeError("No API token provided")

    if provider == "samsara":
        return await _fetch_samsara_location(api_token.strip(), vehicle_id)
    return await _fetch_motive_location(api_token.strip(), vehicle_id)


async def _fetch_samsara_location(api_token: str, vehicle_id: str) -> dict:
    headers = {"Authorization": f"Bearer {api_token}"}
    params = {}
    if vehicle_id:
        params["vehicleIds"] = vehicle_id

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(SAMSARA_LOCATIONS_URL, headers=headers, params=params)
    except httpx.RequestError as exc:
        raise RuntimeError(f"Samsara request failed: {exc}") from exc

    if res.status_code == 401:
        raise RuntimeError("Samsara rejected this token (401) — check it hasn't been revoked")
    if res.status_code != 200:
        raise RuntimeError(f"Samsara returned {res.status_code}: {res.text[:200]}")

    try:
        vehicles = res.json().get("data", [])
        if not vehicles:
            raise RuntimeError("Samsara returned no vehicles for this account/token")
        v = vehicles[0]
        loc = v["location"]
        return {
            "lat": float(loc["latitude"]),
            "lng": float(loc["longitude"]),
            "speedMph": float(loc["speed"]) if loc.get("speed") is not None else None,
            "headingDeg": float(loc["heading"]) if loc.get("heading") is not None else None,
            "vehicleName": v.get("name", "Unnamed vehicle"),
            "asOf": loc.get("time"),
        }
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError(f"Unexpected Samsara response shape: {exc}") from exc


async def _fetch_motive_location(api_token: str, vehicle_id: str) -> dict:
    headers = {"Authorization": f"Bearer {api_token}"}
    url = f"{MOTIVE_LOCATIONS_URL}/{vehicle_id}" if vehicle_id else MOTIVE_LOCATIONS_URL

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(url, headers=headers)
    except httpx.RequestError as exc:
        raise RuntimeError(f"Motive request failed: {exc}") from exc

    if res.status_code == 401:
        raise RuntimeError("Motive rejected this token (401) — check it hasn't been revoked")
    if res.status_code != 200:
        raise RuntimeError(f"Motive returned {res.status_code}: {res.text[:200]}")

    try:
        payload = res.json()
        vehicles = payload.get("vehicles") or ([payload["vehicle"]] if "vehicle" in payload else [])
        if not vehicles:
            raise RuntimeError("Motive returned no vehicles for this account/token")
        v = vehicles[0]
        loc = v.get("current_location") or v
        return {
            "lat": float(loc["lat"]),
            "lng": float(loc["lon"]),
            "speedMph": float(loc["speed"]) if loc.get("speed") is not None else None,
            "headingDeg": float(loc["bearing"]) if loc.get("bearing") is not None else None,
            "vehicleName": v.get("number") or v.get("name", "Unnamed vehicle"),
            "asOf": loc.get("located_at"),
        }
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError(f"Unexpected Motive response shape: {exc}") from exc
