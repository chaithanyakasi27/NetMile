# ════════════════════════════════════════════════════════════════
# Boots the REAL FastAPI app (app.main:app) on a real HTTP port,
# with MongoDB swapped for mongomock-motor's in-memory async fake
# (same technique as tests/test_smoke.py), so you can run and
# click around the real backend without a real MongoDB.
#
# Run with: python -m tests.run_mock_server   (from project root)
# Then visit http://localhost:4000/health or point the frontend's
# API_BASE_URL at it.
#
# NOTE: data does not persist across restarts — it's all in memory.
# For real persistent data, follow the README to run real MongoDB.
# ════════════════════════════════════════════════════════════════
import asyncio
import os
import sys

os.environ["JWT_ACCESS_SECRET"] = "dev_access_secret_change_me_please_123456789"
os.environ["JWT_REFRESH_SECRET"] = "dev_refresh_secret_change_me_please_987654321"
os.environ["PORT"] = "4000"
os.environ["CLIENT_ORIGIN"] = "*"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mongomock_motor import AsyncMongoMockClient  # noqa: E402

import app.core.db as db_module  # noqa: E402

_mock_client = AsyncMongoMockClient()
_mock_db = _mock_client["netmile_mock"]


async def _fake_connect_db():
    db_module._db = _mock_db
    return _mock_db


db_module.connect_db = _fake_connect_db
db_module.get_db = lambda: _mock_db


async def _seed_demo_data() -> None:
    await _mock_db.markets.insert_many(
        [
            {"city": "Kansas City, MO", "lat": 39.1, "lng": -94.6, "score": 85, "loadsPerDay": 521, "avgRatePerMile": 2.34, "description": "Central crossroads hub"},
            {"city": "Fort Worth, TX", "lat": 32.75, "lng": -97.33, "score": 88, "loadsPerDay": 641, "avgRatePerMile": 2.34, "description": "DFW logistics complex"},
            {"city": "Dallas, TX", "lat": 32.78, "lng": -96.8, "score": 92, "loadsPerDay": 723, "avgRatePerMile": 2.38, "description": "South-central powerhouse"},
        ]
    )
    await _mock_db.carrier_companies.insert_one(
        {"name": "Midwest Express LLC", "trucks": 12, "onTimePct": 96, "acceptRatePct": 91, "avgRatePerMile": 2.35, "grade": "A+", "tenderAcceptProbability": 94, "safetyScore": 92}
    )
    await _mock_db.loads.insert_one(
        {
            "loadRef": "L-SEED-001", "origin": "Fort Worth, TX", "dest": "Kansas City, MO",
            "equipment": "Dry Van", "pickupDate": "Jun 22", "miles": 548, "rate": 1675,
            "weightLbs": 38000, "commodity": "General Freight", "requirements": [],
            "broker": "NetMile Direct", "status": "open", "source": "vendor_posted",
            "originLat": 32.75, "originLng": -97.33,  # Fort Worth, TX — matches seeded market above
            "destLat": 39.1, "destLng": -94.6,  # Kansas City, MO — matches seeded market above
        }
    )
    print("[mock] Seeded demo markets, carrier, and load.")


if __name__ == "__main__":
    import uvicorn

    asyncio.run(_seed_demo_data())

    from app.main import app  # import after monkey-patching db_module

    print("MOCK_SERVER_READY on http://localhost:4000 (in-memory data, no real MongoDB)")
    uvicorn.run(app, host="0.0.0.0", port=4000)
