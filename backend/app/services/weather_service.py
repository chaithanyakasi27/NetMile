# ════════════════════════════════════════════════════════════════
# Weather service — wraps OpenWeatherMap for a lightweight risk
# signal on a load's destination (severe weather = harder reload,
# possible delay).
#
# Free key (instant): https://home.openweathermap.org/users/sign_up
#
# Stays unused (callers show no weather flag) until OWM_API_KEY is
# set in .env.
# ════════════════════════════════════════════════════════════════
import httpx

from app.core.config import settings

OWM_BASE_URL = "https://api.openweathermap.org/data/2.5/weather"

# Condition codes that materially affect trucking (severe weather
# groups per OWM's condition-code docs) — everything else is treated
# as normal driving conditions.
SEVERE_CONDITION_GROUPS = {
    2: "thunderstorm",
    6: "snow",
}
SEVERE_CONDITION_IDS = {
    781: "tornado",
    771: "squall",
    511: "freezing rain",
}


async def fetch_route_weather_risk(lat: float, lng: float) -> dict:
    """
    Fetch current weather at a location (typically a load's
    destination) and classify it into a simple risk signal for
    drivers.

    Returns: {"condition": str, "tempF": float, "riskLevel": "low"|"moderate"|"high", "raw": str}
    Raises on any failure — callers catch this and simply omit the
    weather flag, so a flaky OWM response never breaks load search.
    """
    if not settings.owm_is_live:
        raise RuntimeError("OWM_API_KEY not configured — weather risk flag unavailable")

    params = {
        "lat": lat,
        "lon": lng,
        "appid": settings.owm_api_key,
        "units": "imperial",
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(OWM_BASE_URL, params=params)
    except httpx.RequestError as exc:
        raise RuntimeError(f"OpenWeatherMap request failed: {exc}") from exc

    if res.status_code != 200:
        raise RuntimeError(f"OpenWeatherMap returned {res.status_code}: {res.text[:200]}")

    try:
        payload = res.json()
        weather = payload["weather"][0]
        temp_f = float(payload["main"]["temp"])
        condition_id = int(weather["id"])
        condition_main = weather["main"]
        condition_desc = weather["description"]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError(f"Unexpected OpenWeatherMap response shape: {exc}") from exc

    risk_level = _classify_risk(condition_id)

    return {
        "condition": condition_main,
        "tempF": round(temp_f, 1),
        "riskLevel": risk_level,
        "raw": condition_desc,
    }


def _classify_risk(condition_id: int) -> str:
    if condition_id in SEVERE_CONDITION_IDS:
        return "high"
    group = condition_id // 100
    if group in SEVERE_CONDITION_GROUPS:
        return "moderate" if group == 6 else "high"  # snow=moderate, storms=high
    if group == 5:  # rain
        return "moderate" if condition_id >= 502 else "low"  # heavy+ rain
    return "low"
