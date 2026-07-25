# ════════════════════════════════════════════════════════════════
# Standalone smoke test: boots the real FastAPI app (app.main:app)
# with MongoDB swapped for mongomock-motor's in-memory async fake,
# then fires real HTTP requests at it via FastAPI's TestClient to
# validate routing, auth, role-gating, load ranking, and all AI
# endpoints end-to-end — no real MongoDB required.
#
# Run with: python -m tests.test_smoke   (from the project root)
# or:       python tests/test_smoke.py
# ════════════════════════════════════════════════════════════════
import os
import sys
import time

os.environ["JWT_ACCESS_SECRET"] = "test_secret_access"
os.environ["JWT_REFRESH_SECRET"] = "test_secret_refresh"
os.environ["MONGO_URI"] = "mongodb://localhost:27017"
os.environ["MONGO_DB_NAME"] = "netmile_test"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mongomock_motor import AsyncMongoMockClient  # noqa: E402

import app.core.db as db_module  # noqa: E402

# Monkey-patch connect_db to use the in-memory mock instead of a real
# MongoDB connection, before importing the FastAPI app (which triggers
# router imports that depend on app.core.db.get_db at call time, not
# import time, so this patch is safe regardless of import order).
_mock_client = AsyncMongoMockClient()
_mock_db = _mock_client["netmile_test"]


async def _fake_connect_db():
    db_module._db = _mock_db
    return _mock_db


db_module.connect_db = _fake_connect_db
db_module.get_db = lambda: _mock_db

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)

passed = 0
failed = 0


def check(label: str, condition: bool, extra=None):
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {label}")
    else:
        failed += 1
        print(f"  FAIL  {label}", extra if extra is not None else "")


def run():
    print("=== Health check ===")
    r = client.get("/health")
    check("GET /health returns 200", r.status_code == 200, r.text)
    check("health reports aiMode", "aiMode" in r.json(), r.json())

    print("\n=== Auth: register carrier ===")
    r = client.post(
        "/api/auth/register",
        json={"email": "carrier1@test.com", "password": "password123", "name": "Carl Carrier", "role": "carrier"},
    )
    check("register carrier -> 201", r.status_code == 201, r.text)
    body = r.json()
    check("response has accessToken", bool(body.get("accessToken")), body)
    check("response has refreshToken", bool(body.get("refreshToken")), body)
    check("user role is carrier", body.get("user", {}).get("role") == "carrier", body.get("user"))
    check("passwordHash not exposed", "passwordHash" not in body.get("user", {}), body.get("user"))
    carrier_token = body["accessToken"]
    carrier_refresh = body["refreshToken"]

    print("\n=== Auth: register vendor ===")
    r = client.post(
        "/api/auth/register",
        json={"email": "vendor1@test.com", "password": "password123", "name": "Vera Vendor", "role": "vendor"},
    )
    check("register vendor -> 201", r.status_code == 201, r.text)
    vendor_token = r.json()["accessToken"]

    print("\n=== Auth: duplicate email rejected ===")
    r = client.post(
        "/api/auth/register",
        json={"email": "carrier1@test.com", "password": "password123", "name": "Dupe", "role": "carrier"},
    )
    check("duplicate register -> 409", r.status_code == 409, r.text)

    print("\n=== Auth: weak password rejected ===")
    r = client.post(
        "/api/auth/register",
        json={"email": "weak@test.com", "password": "123", "name": "Weak", "role": "carrier"},
    )
    check("weak password -> 400", r.status_code in (400, 422), r.text)

    print("\n=== Auth: login ===")
    r = client.post("/api/auth/login", json={"email": "carrier1@test.com", "password": "password123"})
    check("login -> 200", r.status_code == 200, r.text)
    check("login returns accessToken", bool(r.json().get("accessToken")), r.json())

    print("\n=== Auth: login wrong password ===")
    r = client.post("/api/auth/login", json={"email": "carrier1@test.com", "password": "wrongpass"})
    check("wrong password -> 401", r.status_code == 401, r.text)

    print("\n=== Auth: /me requires token ===")
    r = client.get("/api/auth/me")
    check("no token -> 401", r.status_code == 401, r.text)

    print("\n=== Auth: /me with valid token ===")
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {carrier_token}"})
    check("/me -> 200", r.status_code == 200, r.text)
    check("/me returns correct email", r.json().get("user", {}).get("email") == "carrier1@test.com", r.json())

    print("\n=== Auth: refresh token flow ===")
    r = client.post("/api/auth/refresh", json={"refreshToken": carrier_refresh})
    check("refresh -> 200", r.status_code == 200, r.text)
    check("refresh returns new accessToken", bool(r.json().get("accessToken")), r.json())

    print("\n=== Role gating: vendor token can't hit carrier route ===")
    r = client.get(
        "/api/carrier/loads/search",
        params={"origin": "Dallas, TX"},
        headers={"Authorization": f"Bearer {vendor_token}"},
    )
    check("vendor blocked from carrier route -> 403", r.status_code == 403, r.text)

    print("\n=== Vendor: post a load ===")
    r = client.post(
        "/api/vendor/loads",
        headers={"Authorization": f"Bearer {vendor_token}"},
        json={
            "origin": "Dallas, TX", "dest": "Kansas City, MO", "equipment": "Dry Van",
            "miles": 500, "rate": 1200, "pickupDate": "Jun 25",
        },
    )
    check("vendor post load -> 201", r.status_code == 201, r.text)
    check("posted load has estimatedCarrierNet", isinstance(r.json().get("estimatedCarrierNet"), int), r.json())

    print("\n=== Seed a market for Kansas City, then carrier search ===")
    import asyncio

    asyncio.run(
        _mock_db.markets.insert_one(
            {
                "city": "Kansas City, MO", "lat": 39.1, "lng": -94.6, "score": 85,
                "loadsPerDay": 500, "avgRatePerMile": 2.3, "description": "Central hub",
            }
        )
    )

    r = client.get(
        "/api/carrier/loads/search",
        params={"origin": "Dallas, TX", "equipment": "Dry Van"},
        headers={"Authorization": f"Bearer {carrier_token}"},
    )
    check("carrier loads/search -> 200", r.status_code == 200, r.text)
    loads = r.json().get("loads", [])
    check("search finds the posted load", len(loads) >= 1, r.json())
    if loads:
        check("ranked load has net field", isinstance(loads[0].get("net"), int), loads[0])
        check("ranked load has market field", bool(loads[0].get("market")), loads[0])

    print("\n=== Vendor: coverage probability ===")
    r = client.get(
        "/api/vendor/coverage-probability",
        params={"dest": "Kansas City, MO", "rate": 1800, "miles": 500},
        headers={"Authorization": f"Bearer {vendor_token}"},
    )
    check("coverage-probability -> 200", r.status_code == 200, r.text)
    check("has overall score", isinstance(r.json().get("overall"), int), r.json())
    check("has 5 factors", len(r.json().get("factors", [])) == 5, r.json())

    print("\n=== Vendor: carriers marketplace ===")
    r = client.get("/api/vendor/carriers", headers={"Authorization": f"Bearer {vendor_token}"})
    check("carriers -> 200", r.status_code == 200, r.text)

    print("\n=== AI: mode endpoint ===")
    r = client.get("/api/ai/mode", headers={"Authorization": f"Bearer {carrier_token}"})
    check("ai/mode -> 200", r.status_code == 200, r.text)
    check("ai mode is simulated (no real key in env)", r.json().get("mode") == "simulated", r.json())

    print("\n=== AI: advisor history (auto-creates welcome message) ===")
    r = client.get("/api/ai/advisor/history", headers={"Authorization": f"Bearer {carrier_token}"})
    check("advisor/history -> 200", r.status_code == 200, r.text)
    check("has welcome message", len(r.json().get("messages", [])) == 1, r.json())

    print("\n=== AI: advisor message (simulated reply) ===")
    r = client.post(
        "/api/ai/advisor/message",
        headers={"Authorization": f"Bearer {carrier_token}"},
        json={"message": "Why is load #1 ranked first?", "origin": "Dallas, TX", "equipment": "Dry Van"},
    )
    check("advisor/message -> 200", r.status_code == 200, r.text)
    check("reply is non-empty string", len(r.json().get("reply", "")) > 10, r.json())

    print("\n=== AI: rate recommendation (vendor) ===")
    r = client.post(
        "/api/ai/rate-recommendation",
        headers={"Authorization": f"Bearer {vendor_token}"},
        json={"origin": "Chicago, IL", "dest": "Kansas City, MO", "miles": 500, "equipment": "Dry Van"},
    )
    check("rate-recommendation -> 200", r.status_code == 200, r.text)
    check("has recommendation text", isinstance(r.json().get("recommendation"), str), r.json())

    print("\n=== AI: procurement message (vendor), multi-turn ===")
    r = client.post(
        "/api/ai/procurement/message",
        headers={"Authorization": f"Bearer {vendor_token}"},
        json={"message": "What rate should I post for Chicago to Nashville?"},
    )
    check("procurement/message -> 200", r.status_code == 200, r.text)
    check("procurement reply non-empty", len(r.json().get("reply", "")) > 5, r.json())

    r2 = client.post(
        "/api/ai/procurement/message",
        headers={"Authorization": f"Bearer {vendor_token}"},
        json={"message": "How can I cut my freight spend by 10%?"},
    )
    check("2nd procurement message -> 200 (session persistence works)", r2.status_code == 200, r2.text)
    check("history grows across turns", len(r2.json().get("messages", [])) > len(r.json().get("messages", [])), r2.json())

    print("\n=== AI: carrier cannot hit vendor AI route ===")
    r = client.post(
        "/api/ai/rate-recommendation",
        headers={"Authorization": f"Bearer {carrier_token}"},
        json={"dest": "Nashville, TN", "miles": 300},
    )
    check("carrier blocked from vendor AI route -> 403", r.status_code == 403, r.text)

    print("\n=== Carrier: book a load ===")
    # Post a fresh load to book (the earlier one may already be in a non-open state)
    r = client.post(
        "/api/vendor/loads",
        headers={"Authorization": f"Bearer {vendor_token}"},
        json={"origin": "Dallas, TX", "dest": "Atlanta, GA", "equipment": "Dry Van", "miles": 800, "rate": 1900},
    )
    check("post bookable load -> 201", r.status_code == 201, r.text)
    bookable_load_id = r.json()["load"]["_id"]

    r = client.post(f"/api/carrier/loads/{bookable_load_id}/book", headers={"Authorization": f"Bearer {carrier_token}"})
    check("book load -> 200", r.status_code == 200, r.text)
    check("breakdown has netProfit field", isinstance(r.json().get("breakdown", {}).get("netProfit"), int), r.json())
    check("load status now booked", r.json().get("load", {}).get("status") == "booked", r.json())

    print("\n=== Carrier: double-booking the same load is rejected ===")
    # Register a second carrier and have them try to book the same (now-booked) load
    r = client.post(
        "/api/auth/register",
        json={"email": "carrier2@test.com", "password": "password123", "name": "Cara Carrier2", "role": "carrier"},
    )
    carrier2_token = r.json()["accessToken"]
    r = client.post(f"/api/carrier/loads/{bookable_load_id}/book", headers={"Authorization": f"Bearer {carrier2_token}"})
    check("second carrier blocked from booking same load -> 409", r.status_code == 409, r.text)

    # Original carrier trying to book it again (double-click) is also rejected, not silently re-booked
    r = client.post(f"/api/carrier/loads/{bookable_load_id}/book", headers={"Authorization": f"Bearer {carrier_token}"})
    check("re-booking same load by same carrier -> 409", r.status_code == 409, r.text)

    print("\n=== Carrier: booking a nonexistent load -> 404 ===")
    r = client.post("/api/carrier/loads/000000000000000000000000/book", headers={"Authorization": f"Bearer {carrier_token}"})
    check("book nonexistent load -> 404", r.status_code == 404, r.text)

    print("\n=== Carrier: my booked loads list ===")
    r = client.get("/api/carrier/loads/booked", headers={"Authorization": f"Bearer {carrier_token}"})
    check("booked loads list -> 200", r.status_code == 200, r.text)
    check("booked loads contains our load", any(l["_id"] == bookable_load_id for l in r.json().get("loads", [])), r.json())

    print("\n=== Carrier: load detail view (cost breakdown) ===")
    r = client.get(f"/api/carrier/loads/{bookable_load_id}", headers={"Authorization": f"Bearer {carrier_token}"})
    check("load detail -> 200", r.status_code == 200, r.text)
    breakdown = r.json().get("costBreakdown", {})
    check("detail has fuelCost", "fuelCost" in breakdown, breakdown)
    check("detail has netProfit", "netProfit" in breakdown, breakdown)
    check("detail marks isBookedByMe true", r.json().get("isBookedByMe") is True, r.json())

    print("\n=== Vendor cannot book a load (role-gated) ===")
    r = client.post(f"/api/carrier/loads/{bookable_load_id}/book", headers={"Authorization": f"Bearer {vendor_token}"})
    check("vendor blocked from booking -> 403", r.status_code == 403, r.text)

    print("\n=== Trip tracking: start trip ===")
    r = client.post(f"/api/carrier/loads/{bookable_load_id}/start-trip", headers={"Authorization": f"Bearer {carrier_token}"})
    check("start-trip -> 200", r.status_code == 200, r.text)
    check("load status now in_transit", r.json().get("load", {}).get("status") == "in_transit", r.json())

    print("\n=== Trip tracking: starting an already-started trip fails cleanly ===")
    r = client.post(f"/api/carrier/loads/{bookable_load_id}/start-trip", headers={"Authorization": f"Bearer {carrier_token}"})
    check("re-starting trip -> 409", r.status_code == 409, r.text)

    print("\n=== Trip tracking: vendor got notified that trip started ===")
    r = client.get("/api/notifications", headers={"Authorization": f"Bearer {vendor_token}"})
    check("vendor notifications -> 200", r.status_code == 200, r.text)
    notifs = r.json().get("notifications", [])
    check("vendor has a trip_started notification", any(n["type"] == "trip_started" for n in notifs), notifs)
    check("unreadCount is at least 1", r.json().get("unreadCount", 0) >= 1, r.json())
    trip_started_notif_id = next(n["_id"] for n in notifs if n["type"] == "trip_started")

    print("\n=== Trip tracking: carrier posts a GPS position update ===")
    r = client.post(
        f"/api/carrier/loads/{bookable_load_id}/position",
        headers={"Authorization": f"Bearer {carrier_token}"},
        json={"lat": 33.749, "lng": -84.388, "speedMph": 62},
    )
    check("position update -> 200", r.status_code == 200, r.text)

    print("\n=== Trip tracking: get trip status (carrier view) ===")
    r = client.get(f"/api/carrier/loads/{bookable_load_id}/trip", headers={"Authorization": f"Bearer {carrier_token}"})
    check("trip status -> 200 (carrier)", r.status_code == 200, r.text)
    check("trip status is in_transit", r.json().get("status") == "in_transit", r.json())
    check("has currentLat/Lng", r.json().get("currentLat") == 33.749, r.json())
    check("has milesRemaining computed", isinstance(r.json().get("milesRemaining"), (int, float)), r.json())
    check("has estimatedArrival", r.json().get("estimatedArrival") is not None, r.json())
    check("has positionHistory", len(r.json().get("positionHistory", [])) >= 1, r.json())

    print("\n=== Trip tracking: vendor can also view trip status (their own load) ===")
    r = client.get(f"/api/carrier/loads/{bookable_load_id}/trip", headers={"Authorization": f"Bearer {vendor_token}"})
    check("trip status -> 200 (vendor, their own load)", r.status_code == 200, r.text)

    print("\n=== Trip tracking: a different carrier cannot view this trip ===")
    r = client.post(
        "/api/auth/register",
        json={"email": "carrier3@test.com", "password": "password123", "name": "Cara Carrier3", "role": "carrier"},
    )
    carrier3_token = r.json()["accessToken"]
    r = client.get(f"/api/carrier/loads/{bookable_load_id}/trip", headers={"Authorization": f"Bearer {carrier3_token}"})
    check("unrelated carrier blocked from trip status -> 403", r.status_code == 403, r.text)

    print("\n=== Trip tracking: position update from non-owning carrier is rejected ===")
    r = client.post(
        f"/api/carrier/loads/{bookable_load_id}/position",
        headers={"Authorization": f"Bearer {carrier3_token}"},
        json={"lat": 30.0, "lng": -90.0},
    )
    check("position update from wrong carrier -> 403", r.status_code == 403, r.text)

    print("\n=== Trip tracking: mark delivered ===")
    r = client.post(f"/api/carrier/loads/{bookable_load_id}/deliver", headers={"Authorization": f"Bearer {carrier_token}"})
    check("deliver -> 200", r.status_code == 200, r.text)
    check("load status now delivered", r.json().get("load", {}).get("status") == "delivered", r.json())

    print("\n=== Trip tracking: vendor got notified that load was delivered ===")
    r = client.get("/api/notifications", headers={"Authorization": f"Bearer {vendor_token}"})
    notifs = r.json().get("notifications", [])
    check("vendor has a trip_delivered notification", any(n["type"] == "trip_delivered" for n in notifs), notifs)

    print("\n=== Trip tracking: can't post position or deliver again after delivery ===")
    r = client.post(
        f"/api/carrier/loads/{bookable_load_id}/position",
        headers={"Authorization": f"Bearer {carrier_token}"},
        json={"lat": 33.0, "lng": -84.0},
    )
    check("position update after delivery -> 409", r.status_code == 409, r.text)
    r = client.post(f"/api/carrier/loads/{bookable_load_id}/deliver", headers={"Authorization": f"Bearer {carrier_token}"})
    check("re-deliver -> 409", r.status_code == 409, r.text)

    print("\n=== Notifications: mark one as read ===")
    r = client.post(f"/api/notifications/{trip_started_notif_id}/read", headers={"Authorization": f"Bearer {vendor_token}"})
    check("mark notification read -> 200", r.status_code == 200, r.text)

    print("\n=== Notifications: mark all as read ===")
    r = client.post("/api/notifications/read-all", headers={"Authorization": f"Bearer {vendor_token}"})
    check("mark all read -> 200", r.status_code == 200, r.text)
    r = client.get("/api/notifications", headers={"Authorization": f"Bearer {vendor_token}"})
    check("unreadCount now 0", r.json().get("unreadCount") == 0, r.json())

    print("\n=== Logout invalidates refresh token ===")
    r = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {carrier_token}"})
    check("logout -> 200", r.status_code == 200, r.text)
    r = client.post("/api/auth/refresh", json={"refreshToken": carrier_refresh})
    check("old refresh token now rejected -> 401", r.status_code == 401, r.text)

    print("\n=== 404 handler ===")
    r = client.get("/api/nonexistent-route")
    check("unknown route -> 404", r.status_code == 404, r.text)

    print(f"\n\n========== RESULTS: {passed} passed, {failed} failed ==========")
    return failed == 0


if __name__ == "__main__":
    success = run()
    sys.exit(0 if success else 1)
