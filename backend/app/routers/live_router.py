# ════════════════════════════════════════════════════════════════
# Live data router — fleet telemetry + fuel prices, used by the
# FreightIQ-style dashboard views.
# ════════════════════════════════════════════════════════════════
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.db import get_db
from app.core.deps import CurrentUser, require_auth

router = APIRouter(prefix="/api/live", tags=["live"])


def _to_str_id(doc: dict) -> dict:
    doc = {**doc, "_id": str(doc["_id"])}
    return doc


@router.get("/fleet")
async def get_fleet(
    status: str | None = Query(None),
    search: str | None = Query(None),
    current_user: CurrentUser = Depends(require_auth),
):
    db = get_db()
    query: dict = {}
    if status:
        query["status"] = status
    if search:
        query["$or"] = [
            {"firstName": {"$regex": search, "$options": "i"}},
            {"lastName": {"$regex": search, "$options": "i"}},
            {"city": {"$regex": search, "$options": "i"}},
            {"driverRef": {"$regex": search, "$options": "i"}},
            {"vehicleId": {"$regex": search, "$options": "i"}},
        ]
    drivers = await db.drivers.find(query).sort("updatedAt", -1).to_list(length=None)
    return {"count": len(drivers), "drivers": [_to_str_id(d) for d in drivers]}


@router.get("/fleet/{driver_ref}")
async def get_driver(driver_ref: str, current_user: CurrentUser = Depends(require_auth)):
    db = get_db()
    driver = await db.drivers.find_one({"driverRef": driver_ref})
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    return {"driver": _to_str_id(driver)}


@router.get("/fuel")
async def get_fuel(current_user: CurrentUser = Depends(require_auth)):
    db = get_db()
    prices = await db.fuel_prices.find().to_list(length=None)
    national = next((p for p in prices if p["region"] == "US_NATIONAL"), None)
    by_region = [p for p in prices if p["region"] != "US_NATIONAL"]
    return {
        "national": _to_str_id(national) if national else None,
        "byRegion": [_to_str_id(p) for p in by_region],
    }
