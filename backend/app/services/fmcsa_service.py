# ════════════════════════════════════════════════════════════════
# Carrier verification service — wraps the FMCSA QCMobile API for
# real DOT-number lookups: legal operating authority, safety
# rating, and insurance status.
#
# Free web key (self-serve, instant): register at
# https://mobile.fmcsa.dot.gov/developer/  (no sales contact needed)
#
# Powers the Vendor "Carrier Scorecards" feature with real
# government verification instead of synthetic grades.
#
# Stays unused (callers show "unverified") until FMCSA_WEB_KEY is
# set in .env.
# ════════════════════════════════════════════════════════════════
import httpx

from app.core.config import settings

FMCSA_BASE_URL = "https://mobile.fmcsa.dot.gov/qc/services/carriers"


async def fetch_carrier_by_dot(dot_number: str) -> dict:
    """
    Look up a carrier's real FMCSA registration by DOT number.

    Returns:
      {
        "legalName": str,
        "dotNumber": str,
        "allowedToOperate": bool,
        "safetyRating": str | None,   # "Satisfactory" | "Conditional" | "Unsatisfactory" | None
        "insuranceOnFile": bool,
        "powerUnits": int | None,
        "drivers": int | None,
      }
    Raises on any failure — callers catch this and show the carrier
    as "unverified" rather than blocking the flow, so a flaky FMCSA
    response never breaks load booking.
    """
    if not settings.fmcsa_is_live:
        raise RuntimeError("FMCSA_WEB_KEY not configured — carrier shown as unverified")

    dot_number = str(dot_number).strip()
    if not dot_number.isdigit():
        raise ValueError(f"Invalid DOT number: {dot_number!r}")

    url = f"{FMCSA_BASE_URL}/{dot_number}"
    params = {"webKey": settings.fmcsa_web_key}

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(url, params=params)
    except httpx.RequestError as exc:
        raise RuntimeError(f"FMCSA API request failed: {exc}") from exc

    if res.status_code != 200:
        raise RuntimeError(f"FMCSA API returned {res.status_code}: {res.text[:200]}")

    try:
        payload = res.json()
        record = payload["content"]["carrier"]
    except (KeyError, ValueError, TypeError) as exc:
        raise RuntimeError(f"Unexpected FMCSA response shape: {exc}") from exc

    return {
        "legalName": record.get("legalName", "Unknown"),
        "dotNumber": dot_number,
        "allowedToOperate": record.get("allowedToOperate") == "Y",
        "safetyRating": record.get("safetyRating") or None,
        "insuranceOnFile": bool(record.get("bipdInsuranceOnFile")),
        "powerUnits": record.get("totalPowerUnits"),
        "drivers": record.get("totalDrivers"),
    }
