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
import uuid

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
    # No seed load here on purpose — a fixed, non-rotating demo load with a
    # frozen pickup date and no expiry (tick_loads() only cleans up
    # "simulated"/"dataset"-sourced loads) sits in the board forever with a
    # score that never ages, and can silently outscore or short-circuit
    # real trip planning (it did: it hijacked Trip Planner's Dallas -> KC
    # chaining because it looked like an unbeatable one-hop route straight
    # to the destination). Real loads come from the dataset/simulator tick
    # or from actually posting one as a vendor.
    print("[mock] Seeded demo markets and carrier.")


if __name__ == "__main__":
    import uvicorn

    asyncio.run(_seed_demo_data())

    from app.main import app  # import after monkey-patching db_module

    # A random ID per process start, surfaced on /health as "bootId" —
    # in-memory data (and every _id it hands out) doesn't survive a
    # restart, but restarts print the exact same log lines as a
    # long-running process, so there's no other way to tell them apart
    # from the outside.
    boot_id = str(uuid.uuid4())
    app.state.boot_id = boot_id

    print(f"MOCK_SERVER_READY on http://localhost:4000 (in-memory data, no real MongoDB) — bootId={boot_id}")
    uvicorn.run(app, host="0.0.0.0", port=4000)
