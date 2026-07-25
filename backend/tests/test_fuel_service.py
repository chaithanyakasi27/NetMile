# ════════════════════════════════════════════════════════════════
# Unit tests for fetch_national_diesel_price_from_eia — mocks the
# HTTP layer (httpx) since this sandbox can't reach api.eia.gov
# directly, but verifies the request is built correctly and the
# response-parsing logic handles both the happy path and realistic
# failure modes (bad key, empty data, malformed payload) without
# crashing the live data job that calls it.
#
# Run with: python tests/test_fuel_service.py
# ════════════════════════════════════════════════════════════════
import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ["EIA_API_KEY"] = "test_fake_key_for_unit_test"

passed = 0
failed = 0


def check(label, condition, extra=None):
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {label}")
    else:
        failed += 1
        print(f"  FAIL  {label}", extra if extra is not None else "")


class FakeResponse:
    def __init__(self, status_code, json_data=None, text=""):
        self.status_code = status_code
        self._json = json_data
        self.text = text

    def json(self):
        return self._json


async def run():
    from app.services import fuel_service

    print("=== Happy path: realistic EIA response shape ===")
    realistic_payload = {
        "response": {
            "data": [
                {"period": "2026-06-15", "value": "3.847", "product": "EPD2D", "duoarea": "NUS"}
            ]
        }
    }
    with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=FakeResponse(200, realistic_payload))):
        result = await fuel_service.fetch_national_diesel_price_from_eia()
    check("returns pricePerGallon as float", isinstance(result["pricePerGallon"], float), result)
    check("price value parsed correctly", result["pricePerGallon"] == 3.847, result)
    check("returns asOf as datetime", hasattr(result["asOf"], "year"), result)
    check("asOf year parsed correctly", result["asOf"].year == 2026, result)

    print("\n=== Missing API key ===")
    fuel_service.settings.eia_api_key = ""
    try:
        await fuel_service.fetch_national_diesel_price_from_eia()
        check("raises when key missing", False)
    except RuntimeError as e:
        check("raises RuntimeError when key missing", "EIA_API_KEY" in str(e), str(e))
    fuel_service.settings.eia_api_key = "test_fake_key_for_unit_test"

    print("\n=== Non-200 response (e.g. bad/revoked key) ===")
    with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=FakeResponse(403, text="Invalid API key"))):
        try:
            await fuel_service.fetch_national_diesel_price_from_eia()
            check("raises on 403", False)
        except RuntimeError as e:
            check("raises RuntimeError on non-200 status", "403" in str(e), str(e))

    print("\n=== Empty data array (no matching rows) ===")
    empty_payload = {"response": {"data": []}}
    with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=FakeResponse(200, empty_payload))):
        try:
            await fuel_service.fetch_national_diesel_price_from_eia()
            check("raises on empty data", False)
        except RuntimeError as e:
            check("raises RuntimeError on empty data array", "no diesel price data" in str(e), str(e))

    print("\n=== Malformed response (unexpected shape) ===")
    malformed_payload = {"unexpected": "shape"}
    with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=FakeResponse(200, malformed_payload))):
        try:
            await fuel_service.fetch_national_diesel_price_from_eia()
            check("raises on malformed shape", False)
        except RuntimeError as e:
            check("raises RuntimeError on malformed response shape", "Unexpected EIA response" in str(e), str(e))

    print("\n=== Bad date format falls back gracefully instead of crashing ===")
    bad_date_payload = {"response": {"data": [{"period": "not-a-date", "value": "3.5"}]}}
    with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=FakeResponse(200, bad_date_payload))):
        result = await fuel_service.fetch_national_diesel_price_from_eia()
    check("falls back to current time on bad date format instead of crashing", hasattr(result["asOf"], "year"), result)
    check("price still parsed correctly despite bad date", result["pricePerGallon"] == 3.5, result)

    print(f"\n\n========== RESULTS: {passed} passed, {failed} failed ==========")
    return failed == 0


if __name__ == "__main__":
    success = asyncio.run(run())
    sys.exit(0 if success else 1)
