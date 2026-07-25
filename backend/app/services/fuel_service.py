# ════════════════════════════════════════════════════════════════
# Fuel price service — wraps the EIA (US Energy Information
# Administration) Open Data API for live diesel prices. Free key:
# https://www.eia.gov/opendata/register.php
#
# Stays in simulated mode until EIA_API_KEY is set in .env.
# ════════════════════════════════════════════════════════════════
import httpx

from datetime import datetime

from app.core.config import settings

# EIA v2 API — weekly US retail on-highway diesel price ($/gal).
# Series: PET.EMD_EPD2D_PTE_NUS_DPG.W
#   PET        = Petroleum
#   EMD        = "On-Highway Diesel Fuel Prices" product group
#   EPD2D      = No. 2 Diesel
#   PTE        = "Retail Price" process
#   NUS        = US (national average) duoarea/region code
#   DPG        = Dollars per Gallon
#   W          = Weekly frequency
EIA_DIESEL_SERIES_ID = "PET.EMD_EPD2D_PTE_NUS_DPG.W"

EIA_BASE_URL = "https://api.eia.gov/v2/petroleum/pri/gnd/data/"


async def fetch_national_diesel_price_from_eia() -> dict:
    """
    Fetch the latest national weekly diesel price from EIA.
    Docs: https://www.eia.gov/opendata/documentation.php

    Returns: {"pricePerGallon": float, "asOf": datetime}
    Raises on any failure (missing key, network error, unexpected
    response shape) — callers (see app/jobs/live_data_job.py) catch
    this and fall back to the simulator, so a flaky EIA response
    never breaks the app.
    """
    if not settings.eia_is_live:
        raise RuntimeError("EIA_API_KEY not configured — using simulated fuel price instead")

    params = {
        "api_key": settings.eia_api_key,
        "frequency": "weekly",
        "data[0]": "value",
        "facets[product][]": "EPD2D",  # No. 2 Diesel
        "facets[duoarea][]": "NUS",  # US national average
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "offset": "0",
        "length": "1",
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.get(EIA_BASE_URL, params=params)
    except httpx.RequestError as exc:
        raise RuntimeError(f"EIA API request failed: {exc}") from exc

    if res.status_code != 200:
        raise RuntimeError(f"EIA API returned {res.status_code}: {res.text[:200]}")

    try:
        payload = res.json()
        rows = payload["response"]["data"]
    except (KeyError, ValueError) as exc:
        raise RuntimeError(f"Unexpected EIA response shape: {exc}") from exc

    if not rows:
        raise RuntimeError("EIA API returned no diesel price data for the requested filters")

    latest = rows[0]
    try:
        price = float(latest["value"])
        period = latest["period"]  # e.g. "2026-06-15"
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError(f"Could not parse EIA price row: {latest}") from exc

    try:
        as_of = datetime.strptime(period, "%Y-%m-%d")
    except ValueError:
        as_of = datetime.utcnow()  # fall back rather than fail on a date-format surprise

    return {"pricePerGallon": price, "asOf": as_of}
