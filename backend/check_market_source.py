"""
Diagnostic: shows which data source is actually feeding the DEST MKT
scores you see in the live app for Kansas City, MO and Houston, TX --
to determine whether it's reading MARKET_BASE (just updated with real
FAF5 data) or a separate markets_seed.json-derived collection.
"""
import asyncio
import sys
sys.path.insert(0, ".")

async def main():
    from tests.run_mock_server import _mock_db

    kc = await _mock_db.markets.find_one({"city": {"$regex": "^Kansas City", "$options": "i"}})
    houston = await _mock_db.markets.find_one({"city": {"$regex": "^Houston", "$options": "i"}})

    print("What's actually in db.markets right now:")
    print("  Kansas City:", kc)
    print("  Houston:    ", houston)
    print()

    from app.services.reference_data import MARKET_BASE
    print("What MARKET_BASE (just updated) says:")
    print("  Kansas City, MO:", MARKET_BASE.get("Kansas City, MO"))
    print("  Houston, TX:    ", MARKET_BASE.get("Houston, TX"))

asyncio.run(main())
