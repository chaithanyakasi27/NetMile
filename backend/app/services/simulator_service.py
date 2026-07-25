# ════════════════════════════════════════════════════════════════
# Simulator service — generates realistic, continuously-changing
# freight data: new loads, fleet telemetry (driver position/HOS/
# status), and fuel prices.
#
# This is the SIMULATED data source. Each function has a real-data
# counterpart described in the comments — swap the call site in
# app/jobs/live_data_job.py to use a real provider once you have
# API keys (DAT, Truckstop, EIA, Samsara/Motive, etc.) without
# changing any schemas or downstream routes.
# ════════════════════════════════════════════════════════════════
import time
from datetime import datetime, timedelta

from app.services.freight_math import haversine_miles
from app.services.reference_data import (
    BROKERS,
    CITIES,
    EQUIPMENT_TYPES,
    FIRST_NAMES,
    LAST_NAMES,
    MARKET_BASE,
    TRUCK_MAKES,
)


def prng(seed: float, n: float) -> float:
    """Deterministic pseudo-random generator so repeated ticks evolve
    smoothly rather than jumping randomly every refresh."""
    return abs(((seed * 9301 + n * 49297 + 233) * 7919) % 10000) / 10000


def pick(arr: list, r: float):
    return arr[int(r * len(arr)) % len(arr)]


def generate_simulated_loads(count: int = 40, tick_seed: int | None = None) -> list[dict]:
    """
    Generate a fresh batch of simulated open loads.
    REAL-DATA SWAP: replace with a call to DAT/Truckstop load search
    API (see app/services/market_data_provider.py) and map their
    response shape into the same fields below.
    """
    if tick_seed is None:
        tick_seed = int(time.time())
    loads = []
    for i in range(count):
        s = (tick_seed % 100000) + i * 17 + 3
        origin = pick(CITIES, prng(s, 1))
        dest = pick(CITIES, prng(s, 2))
        if origin["city"] == dest["city"]:
            continue

        distance = round(haversine_miles(origin["lat"], origin["lng"], dest["lat"], dest["lng"]) * 1.12)
        if distance < 50:
            continue

        equipment = pick(EQUIPMENT_TYPES, prng(s, 4))
        rate_per_mile = prng(s, 3) * 1.2 + 1.6
        rate = round(distance * rate_per_mile)
        broker = pick(BROKERS, prng(s, 8))
        req_roll = prng(s, 9)
        requirements = (
            ["Hazmat"] if req_roll > 0.92 else
            ["Team"] if req_roll > 0.85 else
            ["Liftgate"] if req_roll > 0.8 else
            []
        )
        pickup_dt = datetime.now() + timedelta(days=round(prng(s, 11) * 3))

        loads.append(
            {
                "loadRef": f"L-SIM-{tick_seed % 10000:04d}-{i:03d}",
                "origin": origin["city"],
                "originLat": origin["lat"],
                "originLng": origin["lng"],
                "dest": dest["city"],
                "destLat": dest["lat"],
                "destLng": dest["lng"],
                "equipment": equipment,
                "pickupDate": pickup_dt.strftime("%b %d"),
                "deliveryDeadline": "",
                "miles": distance,
                "rate": rate,
                "weightLbs": round(prng(s, 12) * 10000 + 30000),
                "commodity": "General Freight",
                "requirements": requirements,
                "broker": broker,
                "status": "open",
                "source": "simulated",
            }
        )
    return loads


def generate_market_tick(tick_seed: int | None = None) -> list[dict]:
    """
    Generate/refresh market intelligence scores with small organic
    fluctuation around the baseline (so the dashboard feels "live").
    REAL-DATA SWAP: replace with DAT/Truckstop market reports.
    """
    if tick_seed is None:
        tick_seed = int(time.time())
    city_by_name = {c["city"]: c for c in CITIES}
    results = []
    for idx, (city, base) in enumerate(MARKET_BASE.items()):
        s = (tick_seed % 100000) + idx * 31
        jitter = (prng(s, 5) - 0.5) * 6  # +/-3 points
        meta = city_by_name.get(city, {"lat": 0, "lng": 0})
        results.append(
            {
                "city": city,
                "lat": meta["lat"],
                "lng": meta["lng"],
                "score": max(10, min(100, round(base["score"] + jitter))),
                "loadsPerDay": max(10, round(base["loadsPerDay"] * (0.92 + prng(s, 6) * 0.16))),
                "avgRatePerMile": round(base["rpm"] * (0.96 + prng(s, 7) * 0.08), 2),
                "description": base["desc"],
                "updatedFromSource": "simulated",
            }
        )
    return results


def generate_driver_tick(driver_index: int, tick_seed: int | None = None) -> dict:
    """
    Generate/refresh one driver's live telemetry snapshot.
    REAL-DATA SWAP: replace with Samsara/Motive ELD webhook or
    polling integration; map their position/HOS/status payload
    into these same fields.
    """
    if tick_seed is None:
        tick_seed = int(time.time())
    s = driver_index + (tick_seed // 8000)
    loc = pick(CITIES, prng(s, 1))
    dest = pick(CITIES, prng(s, 24))
    statuses = ["Driving", "On Duty", "Off Duty", "Sleeper Berth"]
    status = pick(statuses, prng(s, 4))
    hos = round(prng(s, 5) * 110) / 10
    gross = int(prng(s, 8) * 1500 + 600)
    miles = int(prng(s, 7) * 500 + 50)
    net = int(gross * (0.28 + prng(s, 9) * 0.22))
    total_miles = miles + int(prng(s, 18) * 120 + 30)

    loc_parts = loc["city"].split(",")
    dest_parts = dest["city"].split(",")

    return {
        "status": status,
        "city": loc_parts[0].strip(),
        "state": loc_parts[1].strip() if len(loc_parts) > 1 else "",
        "lat": loc["lat"],
        "lng": loc["lng"],
        "destCity": dest_parts[0].strip(),
        "destState": dest_parts[1].strip() if len(dest_parts) > 1 else "",
        "speedMph": int(prng(s, 6) * 30 + 50) if status == "Driving" else 0,
        "hosRemainingHrs": hos,
        "fuelLevelPct": int(prng(s, 31) * 80 + 20),
        "engineTempF": int(prng(s, 32) * 20 + 185),
        "safetyScore": int(prng(s, 38) * 30 + 70),
        "violations": int(prng(s, 15) * 3 + 1) if prng(s, 14) > 0.85 else 0,
        "milesLogged": miles,
        "grossRate": gross,
        "netProfit": net,
        "fuelCost": round((total_miles / 6.5) * 3.75),
        "driverPay": round(miles * 0.65),
        "lastTelemetryAt": datetime.utcnow(),
        "telemetrySource": "simulated",
    }


def generate_fuel_tick(tick_seed: int | None = None) -> list[dict]:
    """
    Generate fuel prices (national + a handful of states).
    REAL-DATA SWAP: replace with EIA Open Data API weekly diesel
    price series — see app/services/fuel_service.py.
    """
    if tick_seed is None:
        tick_seed = int(time.time())
    s = tick_seed % 100000
    national = round(3.6 + prng(s, 1) * 0.35, 2)
    states = ["TX", "CA", "IL", "GA", "TN", "OH"]
    now = datetime.utcnow()
    results = [
        {"region": "US_NATIONAL", "pricePerGallon": national, "fuelType": "diesel", "source": "simulated", "asOf": now}
    ]
    for i, st in enumerate(states):
        results.append(
            {
                "region": st,
                "pricePerGallon": round(national + (prng(s, i + 10) - 0.5) * 0.4, 2),
                "fuelType": "diesel",
                "source": "simulated",
                "asOf": now,
            }
        )
    return results


def random_first_last_name(seed: float) -> tuple[str, str]:
    return pick(FIRST_NAMES, prng(seed, 2)), pick(LAST_NAMES, prng(seed, 3))


def random_truck_make(seed: float) -> str:
    return pick(TRUCK_MAKES, prng(seed, 27))
