# ════════════════════════════════════════════════════════════════
# Vendor router — post load, coverage probability, carrier
# marketplace, lane/spend analytics, scorecards, tender
# acceptance, market forecasting. Mirrors the frontend's Vendor
# role sections.
# ════════════════════════════════════════════════════════════════
import time
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.db import get_db
from app.core.deps import CurrentUser, require_role
from app.core.utils import to_str_id
from app.models.load import LoadCreateRequest
from app.services.freight_math import DEFAULT_COSTS, calc_net
from app.services.routing_service import geocode_city

router = APIRouter(prefix="/api/vendor", tags=["vendor"])


def _object_id_or_404(id_str: str, what: str) -> ObjectId:
    try:
        return ObjectId(id_str)
    except InvalidId:
        raise HTTPException(status_code=404, detail=f"{what} not found")


@router.post("/loads", status_code=201)
async def post_load(body: LoadCreateRequest, current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    db = get_db()
    now = datetime.now(timezone.utc)

    # Geocode origin/destination so this load gets a real map + real
    # OpenRouteService mileage downstream, same as dataset loads.
    # Never blocks posting — a failed/unavailable geocode just means
    # this load falls back to the recorded mileage estimate, exactly
    # like today's behavior.
    origin_geo = await geocode_city(body.origin)
    dest_geo = await geocode_city(body.dest)

    doc = {
        "loadRef": f"L-{int(time.time() * 1000):x}".upper(),
        "origin": body.origin,
        "originLat": origin_geo["lat"] if origin_geo else None,
        "originLng": origin_geo["lng"] if origin_geo else None,
        "dest": body.dest,
        "destLat": dest_geo["lat"] if dest_geo else None,
        "destLng": dest_geo["lng"] if dest_geo else None,
        "equipment": body.equipment,
        "miles": body.miles,
        "rate": body.rate,
        "pickupDate": body.pickupDate or "TBD",
        "deliveryDeadline": body.deliveryDeadline,
        "weightLbs": body.weightLbs,
        "commodity": body.commodity,
        "requirements": body.requirements,
        "broker": "NetMile Direct",
        "status": "open",
        "postedBy": current_user.id,
        "bookedBy": None,
        "assignedCarrierCompany": "",
        "source": "vendor_posted",
        "createdAt": now,
        "updatedAt": now,
    }
    result = await db.loads.insert_one(doc)
    doc["_id"] = result.inserted_id

    estimate = calc_net(body.miles, body.rate, 0, DEFAULT_COSTS)
    return {
        "load": to_str_id(doc),
        "estimatedCarrierNet": estimate["net"],
        "geocoded": bool(origin_geo and dest_geo),
    }


@router.get("/loads/mine")
async def my_loads(current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    db = get_db()
    loads = await db.loads.find({"postedBy": current_user.id}).sort("createdAt", -1).to_list(length=None)
    return {"count": len(loads), "loads": [to_str_id(l) for l in loads]}


@router.get("/coverage-probability")
async def coverage_probability(
    dest: str = Query(...),
    equipment: str = Query("Dry Van"),
    rate: float = Query(1650),
    miles: float = Query(590),
    current_user: CurrentUser = Depends(require_role("vendor", "admin")),
):
    db = get_db()
    market_doc = await db.markets.find_one({"city": {"$regex": dest.split(",")[0], "$options": "i"}})
    market = (
        {
            "score": market_doc["score"],
            "loadsPerDay": market_doc["loadsPerDay"],
            "avgRatePerMile": market_doc["avgRatePerMile"],
            "description": market_doc.get("description", ""),
        }
        if market_doc
        else {"score": 40, "loadsPerDay": 60, "avgRatePerMile": 2.10, "description": "Regional market"}
    )

    rate_per_mile = rate / max(miles, 1)
    rate_vs_market = rate_per_mile / max(market["avgRatePerMile"], 0.01)
    rate_score = min(100, round(rate_vs_market * 50 + 50)) if market_doc else 70

    dest_score = market["score"]

    total_open = await db.loads.count_documents({"status": "open"})
    equip_open = await db.loads.count_documents({"status": "open", "equipment": equipment})
    equip_ratio = equip_open / max(total_open, 1)
    equip_score = min(100, round(equip_ratio * 200 + 30))

    pop_score = min(100, round(market["loadsPerDay"] / 5)) if market_doc else 65

    factors = [
        {"label": "Rate vs market avg", "score": rate_score, "detail": f"${rate_per_mile:.2f}/mi vs ${market['avgRatePerMile']:.2f}/mi market avg"},
        {"label": "Equipment availability", "score": equip_score, "detail": f"{equipment} — {equip_open} open loads in network"},
        {"label": "Destination demand", "score": dest_score, "detail": f"{market['score']}/100 — {market['description']}"},
        {"label": "Lead time", "score": 78, "detail": "3 days lead time — good visibility"},
        {"label": "Route popularity", "score": pop_score, "detail": f"{market['loadsPerDay']} loads/day through this market"},
    ]
    overall = round(sum(f["score"] for f in factors) / len(factors))

    return {"overall": overall, "factors": factors, "market": market}


@router.get("/carriers")
async def list_carriers(current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    db = get_db()
    carriers = await db.carrier_companies.find().sort("tenderAcceptProbability", -1).to_list(length=None)
    return {"count": len(carriers), "carriers": [to_str_id(c) for c in carriers]}


@router.post("/carriers/{carrier_id}/invite")
async def invite_carrier(carrier_id: str, current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    db = get_db()
    oid = _object_id_or_404(carrier_id, "Carrier")
    carrier = await db.carrier_companies.find_one({"_id": oid})
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    # TODO: integrate real notification (email/SMS) once available.
    return {"message": f"Invite sent to {carrier['name']}", "carrier": to_str_id(carrier)}


@router.post("/tender")
async def tender_load(body: dict, current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    db = get_db()
    load_oid = _object_id_or_404(body.get("loadId", ""), "Load")
    carrier_oid = _object_id_or_404(body.get("carrierId", ""), "Carrier")

    load = await db.loads.find_one({"_id": load_oid})
    carrier = await db.carrier_companies.find_one({"_id": carrier_oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")

    await db.loads.update_one(
        {"_id": load_oid},
        {"$set": {"status": "tendered", "assignedCarrierCompany": carrier["name"], "updatedAt": datetime.now(timezone.utc)}},
    )
    load["status"] = "tendered"
    load["assignedCarrierCompany"] = carrier["name"]

    return {
        "message": f"Tendered to {carrier['name']}",
        "acceptProbability": carrier["tenderAcceptProbability"],
        "load": to_str_id(load),
    }


@router.get("/lane-analytics")
async def lane_analytics(current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    lane_data = [
        {"m": "Jan", "rate": 2.15, "vol": 234}, {"m": "Feb", "rate": 2.28, "vol": 267},
        {"m": "Mar", "rate": 2.41, "vol": 312}, {"m": "Apr", "rate": 2.35, "vol": 298},
        {"m": "May", "rate": 2.52, "vol": 345}, {"m": "Jun", "rate": 2.38, "vol": 321},
    ]
    return {
        "laneData": lane_data,
        "summary": {"avgRate6mo": 2.35, "rateTrend": "+$0.20/mi", "avgVolume": 296, "peakMonth": "May"},
    }


@router.get("/spend-analytics")
async def spend_analytics(current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    spend_data = [
        {"m": "Jan", "v": 42000}, {"m": "Feb", "v": 38000}, {"m": "Mar", "v": 55000},
        {"m": "Apr", "v": 48000}, {"m": "May", "v": 61000}, {"m": "Jun", "v": 53000},
    ]
    equipment_spend = [
        {"name": "Dry Van", "value": 45}, {"name": "Reefer", "value": 28},
        {"name": "Flatbed", "value": 18}, {"name": "Step Deck", "value": 9},
    ]
    total = sum(m["v"] for m in spend_data)
    return {
        "spendData": spend_data,
        "equipmentSpend": equipment_spend,
        "summary": {"totalSpend6mo": total, "avgPerLoad": 1847, "vsMarketRate": "-8.2%", "loadsMoved": 163},
    }


@router.get("/forecast")
async def forecast(current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    forecast_data = [
        {"w": "W-2", "actual": 2.42, "forecast": None}, {"w": "W-1", "actual": 2.38, "forecast": None},
        {"w": "Now", "actual": 2.41, "forecast": 2.41}, {"w": "W+1", "actual": None, "forecast": 2.45},
        {"w": "W+2", "actual": None, "forecast": 2.49}, {"w": "W+3", "actual": None, "forecast": 2.46},
        {"w": "W+4", "actual": None, "forecast": 2.53},
    ]
    return {
        "forecast": forecast_data,
        "summary": {
            "currentAvgRate": 2.41, "predictedPeak": 2.53, "peakWeek": "Week of Jul 7",
            "direction": "+5.0%", "modelConfidence": 84,
        },
    }


@router.get("/loads/requests")
async def load_requests(current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    db = get_db()
    my_loads = await db.loads.find({"postedBy": current_user.id}).to_list(length=None)
    load_ids = [str(l["_id"]) for l in my_loads]
    if not load_ids:
        return {"count": 0, "requests": []}
    requests = await db.load_requests.find({"loadId": {"$in": load_ids}}).sort("createdAt", -1).to_list(length=None)
    return {"count": len(requests), "requests": [to_str_id(r) for r in requests]}


@router.post("/loads/{load_id}/approve/{carrier_id}")
async def approve_request(
    load_id: str,
    carrier_id: str,
    current_user: CurrentUser = Depends(require_role("vendor", "admin")),
):
    db = get_db()
    try:
        load_oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": load_oid, "postedBy": current_user.id})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.get("status") != "open":
        raise HTTPException(status_code=409, detail="Load is no longer available")

    request = await db.load_requests.find_one({"loadId": load_id, "carrierId": carrier_id, "status": "pending"})
    if not request:
        raise HTTPException(status_code=404, detail="No pending request from this carrier")

    now = datetime.now(timezone.utc)
    await db.loads.update_one(
        {"_id": load_oid},
        {"$set": {"status": "booked", "bookedBy": carrier_id, "updatedAt": now}},
    )
    await db.load_requests.update_many(
        {"loadId": load_id},
        {"$set": {"status": "rejected", "updatedAt": now}},
    )
    await db.load_requests.update_one(
        {"_id": request["_id"]},
        {"$set": {"status": "approved", "updatedAt": now}},
    )

    return {"message": "Request approved, load booked"}


@router.post("/loads/{load_id}/reject/{carrier_id}")
async def reject_request(
    load_id: str,
    carrier_id: str,
    current_user: CurrentUser = Depends(require_role("vendor", "admin")),
):
    db = get_db()
    request = await db.load_requests.find_one({"loadId": load_id, "carrierId": carrier_id, "status": "pending"})
    if not request:
        raise HTTPException(status_code=404, detail="No pending request from this carrier")

    now = datetime.now(timezone.utc)
    await db.load_requests.update_one(
        {"_id": request["_id"]},
        {"$set": {"status": "rejected", "updatedAt": now}},
    )

    return {"message": "Request rejected"}
