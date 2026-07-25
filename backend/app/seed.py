# ════════════════════════════════════════════════════════════════
# One-time seed script — populates markets and carrier_companies
# collections so the app has sensible data on first run, before
# the live data job has ticked.
#
# Run with: python -m app.seed
# ════════════════════════════════════════════════════════════════
import asyncio

from app.core.db import close_db, connect_db
from app.services.reference_data import CARRIER_COMPANIES_SEED, CITIES, MARKET_BASE


async def seed() -> None:
    db = await connect_db()
    print("[seed] Connected. Seeding markets and carrier companies...")

    city_by_name = {c["city"]: c for c in CITIES}
    market_count = 0
    for city, base in MARKET_BASE.items():
        meta = city_by_name.get(city, {"lat": 0, "lng": 0})
        doc = {
            "city": city,
            "lat": meta["lat"],
            "lng": meta["lng"],
            "score": base["score"],
            "loadsPerDay": base["loadsPerDay"],
            "avgRatePerMile": base["rpm"],
            "description": base["desc"],
            "updatedFromSource": "simulated",
        }
        await db.markets.update_one({"city": city}, {"$set": doc}, upsert=True)
        market_count += 1
    print(f"[seed] Upserted {market_count} markets.")

    carrier_count = 0
    for c in CARRIER_COMPANIES_SEED:
        await db.carrier_companies.update_one({"name": c["name"]}, {"$set": c}, upsert=True)
        carrier_count += 1
    print(f"[seed] Upserted {carrier_count} carrier companies.")

    print("[seed] Done.")
    await close_db()


if __name__ == "__main__":
    asyncio.run(seed())
