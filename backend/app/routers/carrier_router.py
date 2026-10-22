# ════════════════════════════════════════════════════════════════
# Carrier router — load search/ranking, market intel, reload
# prediction. Mirrors the frontend's Carrier role tabs.
# ════════════════════════════════════════════════════════════════
import json
from datetime import date, datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import CurrentUser, require_role
from app.models.load import TripPositionUpdate
from app.services.fmcsa_service import fetch_carrier_by_dot
from app.services.freight_math import (
    apply_live_fuel,
    calc_net,
    cost_per_mile,
    effective_miles,
    haversine_miles,
    rank_loads_by_net_profit,
    regional_defaults,
)
from app.services.notification_service import notify_user
from app.services.reference_data import CITIES
from app.services.routing_service import fetch_road_distance_miles, fetch_road_routes_multi
from app.services.telematics_service import fetch_vehicle_location, test_connection
from app.services.toll_estimate_service import toll_estimate_detail
from app.services.weather_service import fetch_route_weather_risk

router = APIRouter(prefix="/api/carrier", tags=["carrier"])

DFW_ALIASES = ["fort worth", "dallas", "arlington"]
DEFAULT_MARKET = {"score": 40, "loadsPerDay": 60, "avgRatePerMile": 2.10, "description": "Regional market"}


def _to_str_id(doc: dict) -> dict:
    doc = {**doc, "_id": str(doc["_id"])}
    return doc


async def _live_fuel_price(db) -> float | None:
    """Today's live EIA national diesel price ($/gal), or None if the
    live-data job hasn't populated it yet."""
    doc = await db.fuel_prices.find_one({"region": "US_NATIONAL"})
    return doc.get("pricePerGallon") if doc else None


@router.get("/loads/search")
async def search_loads(
    origin: str = Query(...),
    equipment: str = Query("Any"),
    costs: str | None = Query(None),
    limit: int = Query(20),
    current_user: CurrentUser = Depends(require_role("carrier", "admin")),
):
    db = get_db()

    cost_profile = regional_defaults(origin)
    if costs:
        try:
            cost_profile = {**cost_profile, **json.loads(costs)}
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="costs must be valid JSON")
    else:
        user = await db.users.find_one({"_id": ObjectId(current_user.id)})
        if user and user.get("carrierProfile", {}).get("costProfile"):
            cost_profile = user["carrierProfile"]["costProfile"]

    cost_profile = apply_live_fuel(cost_profile, await _live_fuel_price(db))

    short_origin = origin.split(",")[0].strip()
    is_dfw = short_origin.lower() in DFW_ALIASES

    query: dict = {"status": "open"}
    if equipment != "Any":
        query["equipment"] = equipment
    if is_dfw:
        query["origin"] = {"$regex": f"^({'|'.join(DFW_ALIASES)})", "$options": "i"}
    else:
        query["origin"] = {"$regex": f"^{short_origin}", "$options": "i"}

    candidate_loads = await db.loads.find(query).limit(500).to_list(length=500)

    unique_dests = list({l["dest"] for l in candidate_loads})
    market_docs = await db.markets.find({"city": {"$in": unique_dests}}).to_list(length=None)
    market_map = {m["city"]: m for m in market_docs}

    def market_lookup(city: str) -> dict:
        m = market_map.get(city)
        if m:
            return {
                "score": m["score"],
                "loadsPerDay": m["loadsPerDay"],
                "avgRatePerMile": m["avgRatePerMile"],
                "description": m.get("description", ""),
            }
        return dict(DEFAULT_MARKET)

    simplified = [
        {
            "_id": str(l["_id"]),
            "loadRef": l["loadRef"],
            "origin": l["origin"],
            "dest": l["dest"],
            "equipment": l["equipment"],
            "pickupDate": l["pickupDate"],
            "miles": l["miles"],
            "rate": l["rate"],
            "requirements": l.get("requirements", []),
            "broker": l.get("broker", ""),
            "originLat": l.get("originLat"),
            "originLng": l.get("originLng"),
            "destLat": l.get("destLat"),
            "destLng": l.get("destLng"),
        }
        for l in candidate_loads
    ]

    ranked = rank_loads_by_net_profit(simplified, market_lookup, cost_profile)[: limit or 20]

    return {
        "origin": origin,
        "equipment": equipment,
        "costPerMile": cost_per_mile(cost_profile),
        "count": len(ranked),
        "loads": ranked,
    }


@router.get("/markets")
async def list_markets(current_user: CurrentUser = Depends(require_role("carrier", "vendor", "admin"))):
    db = get_db()
    markets = await db.markets.find().sort("score", -1).to_list(length=None)
    return {"count": len(markets), "markets": [_to_str_id(m) for m in markets]}


@router.get("/reload-prediction")
async def reload_prediction(
    destCity: str = Query(...),
    current_user: CurrentUser = Depends(require_role("carrier", "admin")),
):
    db = get_db()
    short_name = destCity.split(",")[0].strip()

    market_doc = await db.markets.find_one({"city": {"$regex": f"^{short_name}", "$options": "i"}})
    market = (
        {
            "score": market_doc["score"],
            "loadsPerDay": market_doc["loadsPerDay"],
            "avgRatePerMile": market_doc["avgRatePerMile"],
            "description": market_doc.get("description", ""),
        }
        if market_doc
        else dict(DEFAULT_MARKET)
    )

    reload_candidates = await db.loads.find(
        {"origin": {"$regex": f"^{short_name}", "$options": "i"}, "status": "open"}
    ).limit(4).to_list(length=4)

    live_fuel = await _live_fuel_price(db)
    region_costs = apply_live_fuel(regional_defaults(destCity), live_fuel)
    reloads = []
    for l in reload_candidates:
        profit = calc_net(l["miles"], l["rate"], 0, region_costs)
        reloads.append({**_to_str_id(l), **profit})

    estimated_wait = "< 2 hrs" if market["score"] >= 75 else "4–8 hrs" if market["score"] >= 60 else "> 12 hrs"

    return {"destCity": destCity, "market": market, "estimatedWait": estimated_wait, "reloads": reloads}


@router.post("/cost-profile")
async def save_cost_profile(
    body: dict,
    current_user: CurrentUser = Depends(require_role("carrier", "admin")),
):
    db = get_db()
    cost_profile = {k: body.get(k) for k in ["fuel", "driverPay", "insurance", "maintenance", "tolls"]}
    await db.users.update_one(
        {"_id": ObjectId(current_user.id)}, {"$set": {"carrierProfile.costProfile": cost_profile}}
    )
    user = await db.users.find_one({"_id": ObjectId(current_user.id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"carrierProfile": user.get("carrierProfile", {})}


def _build_cost_breakdown(load: dict, costs: dict, miles_override: float | None = None) -> dict:
    """Single source of truth for the full per-line cost breakdown
    shape used by both the booking response and the load-detail view,
    so the two never drift out of sync with each other. Pass
    miles_override to price against real OpenRouteService road
    mileage instead of the dataset's recorded distance."""
    miles = miles_override if miles_override else load["miles"]
    # Per-load toll estimate (free static state-tier lookup) overrides the
    # carrier's flat tolls default, same precedent as live fuel always
    # overriding the static fuel line — see toll_estimate_service.py.
    toll_detail = toll_estimate_detail(load["origin"], load["dest"])
    costs = {**costs, "tolls": toll_detail["ratePerMile"]}
    profit = calc_net(miles, load["rate"], 0, costs)
    return {
        "grossRate": load["rate"],
        "fuelCost": round(miles * costs.get("fuel", 0)),
        "driverPayCost": round(miles * costs.get("driverPay", 0)),
        "insuranceCost": round(miles * costs.get("insurance", 0)),
        "maintenanceCost": round(miles * costs.get("maintenance", 0)),
        "tollsCost": round(miles * costs.get("tolls", 0)),
        "totalCost": profit["loadedCost"],
        "netProfit": profit["net"],
        "netPerMile": profit["netPerMile"],
        "marginPct": profit["marginPct"],
        "tollEstimate": toll_detail,
    }


def _parse_display_date(s: str | None) -> date | None:
    """'Jul 25' -> date(this_year, 7, 25). Loads carry no year in their
    display date, so — same assumption the frontend's conflict UI already
    makes — we anchor to the current year. Returns None for anything that
    doesn't parse, so callers can fail open rather than block a booking
    over a formatting quirk in the data."""
    if not s:
        return None
    try:
        return datetime.strptime(f"{s} {datetime.now(timezone.utc).year}", "%b %d %Y").date()
    except ValueError:
        return None


def _load_date_range(load: dict) -> tuple[date, date] | None:
    start = _parse_display_date(load.get("pickupDate"))
    if not start:
        return None
    end = _parse_display_date(load.get("deliveryDeadline")) or start
    return (start, end) if start <= end else (end, start)


async def _find_booking_conflict(db, carrier_id: str, candidate: dict) -> dict | None:
    """Real server-side enforcement — this is the actual rule, not just a
    UI hint. The Load Board's conflict badge is a convenience; without a
    check here, any booking path (a fresh search, the detail popup, Trip
    Planner) that doesn't happen to render that badge could silently
    double-book a carrier into overlapping trips. Returns the first
    conflicting active booking found, or None."""
    candidate_range = _load_date_range(candidate)
    if not candidate_range:
        return None
    cand_start, cand_end = candidate_range

    active = await db.loads.find(
        {"bookedBy": carrier_id, "status": {"$nin": ["open", "delivered"]}}
    ).to_list(length=None)

    for existing in active:
        existing_range = _load_date_range(existing)
        if not existing_range:
            continue
        ex_start, ex_end = existing_range
        if cand_start <= ex_end and ex_start <= cand_end:
            return existing
    return None


@router.post("/loads/{load_id}/book")
async def book_load(
    load_id: str,
    body: dict | None = None,
    current_user: CurrentUser = Depends(require_role("carrier", "admin")),
):
    """
    Books a load for the current carrier. Uses an atomic
    find_one_and_update with status='open' in the filter, so if two
    carriers tap "Accept Load" on the same load at the same time, only
    the first request's update actually matches a document — the
    second gets a clean 409 instead of silently double-booking it.

    Also rejects the booking outright if its date range overlaps any of
    the carrier's other active (non-delivered) bookings — enforced here,
    server-side, so it can't be bypassed by any UI path that doesn't
    happen to show the conflict warning first.
    """
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load_before = await db.loads.find_one({"_id": oid})
    if not load_before:
        raise HTTPException(status_code=404, detail="Load not found")

    # Trip Planner sends the chain-computed pickup/delivery for this leg
    # (drift from earlier legs pushing the truck later) instead of the
    # load's original board-listing date — without this, a booking made
    # from a multi-leg plan would silently keep the stale board date,
    # and "My Loads" / conflict detection would both be checking the
    # wrong day. Board-only bookings (Load Board, no chain) omit these
    # and keep the load's own date, unchanged.
    date_override = {}
    if isinstance(body, dict):
        if body.get("pickupDate"):
            date_override["pickupDate"] = body["pickupDate"]
        if body.get("deliveryDeadline"):
            date_override["deliveryDeadline"] = body["deliveryDeadline"]

    conflict_candidate = {**load_before, **date_override}
    conflict = await _find_booking_conflict(db, current_user.id, conflict_candidate)
    if conflict:
        raise HTTPException(
            status_code=409,
            detail=(
                f"You're already committed to {conflict.get('origin')} → {conflict.get('dest')} "
                f"({conflict.get('pickupDate')}"
                f"{' – ' + conflict['deliveryDeadline'] if conflict.get('deliveryDeadline') else ''})"
                " — accept or complete that trip first."
            ),
        )

    costs = (body or {}).get("costs") or regional_defaults(load_before.get("origin"))
    costs = apply_live_fuel(costs, await _live_fuel_price(db))

    now = datetime.now(timezone.utc)
    result = await db.loads.find_one_and_update(
        {"_id": oid, "status": "open"},
        {
            "$set": {
                "status": "booked",
                "bookedBy": current_user.id,
                "updatedAt": now,
                **date_override,
            }
        },
        return_document=True,
    )

    if not result:
        # Either it never existed, or someone else booked it first.
        current = await db.loads.find_one({"_id": oid})
        if current and current.get("status") != "open":
            raise HTTPException(
                status_code=409,
                detail="This load was just booked by another carrier — try a different one.",
            )
        raise HTTPException(status_code=404, detail="Load not found")

    await _log_activity(db, oid, "Load booked")

    return {
        "message": "Load booked successfully",
        "load": _to_str_id(result),
        "breakdown": _build_cost_breakdown(result, costs),
    }


@router.get("/loads/booked")
async def my_booked_loads(current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    """All loads currently booked by the logged-in carrier, with full
    cost breakdown for each (used by the carrier's 'My Loads' / load
    detail view — fuel cost, driver pay, etc.)."""
    db = get_db()

    user = await db.users.find_one({"_id": ObjectId(current_user.id)})
    saved_costs = (user or {}).get("carrierProfile", {}).get("costProfile")
    live_fuel = await _live_fuel_price(db)

    loads = await db.loads.find({"bookedBy": current_user.id}).sort("updatedAt", -1).to_list(length=None)

    out = []
    for l in loads:
        # No saved carrier profile → each load prices against its own
        # origin region rather than one flat national default, same as
        # the rest of the app.
        costs = apply_live_fuel(saved_costs or regional_defaults(l.get("origin")), live_fuel)
        profit = calc_net(l["miles"], l["rate"], 0, costs)
        out.append({**_to_str_id(l), **profit})

    return {"count": len(out), "loads": out}


@router.get("/loads/{load_id}")
async def get_load_detail(
    load_id: str,
    current_user: CurrentUser = Depends(require_role("carrier", "admin")),
):
    """Full detail view for a single load — gross, every cost line,
    net, and destination market — used by the 'View details' button
    on a load card before/after booking."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")

    user = await db.users.find_one({"_id": ObjectId(current_user.id)})
    costs = (user or {}).get("carrierProfile", {}).get("costProfile") or regional_defaults(load.get("origin"))
    costs = apply_live_fuel(costs, await _live_fuel_price(db))

    real_miles_info = None
    real_mileage_note = None
    route_options = None  # list of {..., "costBreakdown": {...}} — one per real route alternative
    if not settings.ors_is_live:
        real_mileage_note = "ORS_API_KEY not configured — showing recorded distance"
    elif not (load.get("originLat") and load.get("destLat")):
        real_mileage_note = "This load has no coordinates on file"
    else:
        try:
            routes = await fetch_road_routes_multi(
                load["originLat"], load["originLng"], load["destLat"], load["destLng"],
                weight_lbs=load.get("weightLbs"),
            )
            # First route from ORS is the recommended/fastest path — keep
            # everything downstream (realMileage, default cost calc) keyed
            # to that one for backward compatibility with existing UI.
            real_miles_info = routes[0]
            route_options = []
            labels = ["Recommended", "Alt route 1", "Alt route 2"]
            for i, r in enumerate(routes):
                route_options.append({
                    **r,
                    "label": labels[i] if i < len(labels) else f"Alt route {i}",
                    "costBreakdown": _build_cost_breakdown(load, costs, miles_override=r["miles"]),
                })
        except Exception as exc:  # noqa: BLE001
            real_mileage_note = str(exc)
            print(f"[routing] ORS lookup failed, using recorded mileage: {exc}")

    miles_for_calc = effective_miles(load["miles"], real_miles_info["miles"] if real_miles_info else None)

    market_doc = await db.markets.find_one({"city": {"$regex": f"^{load['dest'].split(',')[0]}", "$options": "i"}})
    market = (
        {
            "score": market_doc["score"],
            "loadsPerDay": market_doc["loadsPerDay"],
            "avgRatePerMile": market_doc["avgRatePerMile"],
            "description": market_doc.get("description", ""),
        }
        if market_doc
        else dict(DEFAULT_MARKET)
    )

    is_bookable = load.get("status") == "open"
    is_booked_by_me = load.get("bookedBy") == current_user.id

    weather_risk = None
    if settings.owm_is_live and load.get("destLat"):
        try:
            weather_risk = await fetch_route_weather_risk(load["destLat"], load["destLng"])
        except Exception as exc:  # noqa: BLE001
            print(f"[weather] OWM lookup failed, omitting risk flag: {exc}")

    return {
        "load": _to_str_id(load),
        "costBreakdown": _build_cost_breakdown(load, costs, miles_override=miles_for_calc),
        "market": market,
        "isBookable": is_bookable,
        "isBookedByMe": is_booked_by_me,
        "realMileage": real_miles_info,  # None unless ORS is live and coords present
        "realMileageNote": real_mileage_note,  # explains why realMileage is None, shown in UI
        "routeOptions": route_options,  # None unless ORS is live; else 1-3 route alternatives, each with its own costBreakdown
        "destinationWeather": weather_risk,  # None unless OWM is live and coords present
    }


# ════════════════════════════════════════════════════════════════
# TRIP TRACKING — start trip, live GPS position updates (from the
# driver's phone browser via navigator.geolocation, no paid API),
# ETA estimation, and marking delivered. The vendor who posted the
# load gets an in-app notification at each milestone.
# ════════════════════════════════════════════════════════════════

AVG_TRUCK_SPEED_MPH = 55  # used for ETA when we don't have a live speed reading yet

_CITY_COORDS = {c["city"]: (c["lat"], c["lng"]) for c in CITIES}


def _coords_for_city(city: str) -> tuple[float, float] | None:
    """Best-effort lookup of a city's lat/lng from our reference list,
    matching on the short city name (before the comma) since lane
    cities are sometimes written slightly differently."""
    if city in _CITY_COORDS:
        return _CITY_COORDS[city]
    short = city.split(",")[0].strip().lower()
    for name, coords in _CITY_COORDS.items():
        if name.split(",")[0].strip().lower() == short:
            return coords
    return None


async def _log_activity(db, oid, event: str) -> None:
    """Append a timestamped entry to this load's activity log — the
    single source of truth both the carrier and the vendor read from
    to see the full booking-to-delivery timeline."""
    await db.loads.update_one(
        {"_id": oid},
        {"$push": {"activityLog": {"event": event, "at": datetime.now(timezone.utc)}}},
    )


@router.post("/loads/{load_id}/start-loading")
async def start_loading(load_id: str, current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    """Carrier marks that they've arrived at pickup and started loading.
    First step of the trip lifecycle after booking. Notifies the vendor
    and records the event in the load's activity log."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.get("bookedBy") != current_user.id:
        raise HTTPException(status_code=403, detail="Not your load")
    if load.get("status") != "booked":
        raise HTTPException(status_code=409, detail=f"Load is '{load.get('status')}', not 'booked' — can't start loading")

    now = datetime.now(timezone.utc)
    await db.loads.update_one({"_id": oid}, {"$set": {"status": "loading", "loadingStartedAt": now, "updatedAt": now}})
    await _log_activity(db, oid, "Arrived & started loading")

    if load.get("postedBy"):
        await notify_user(
            user_id=load["postedBy"],
            notif_type="loading_started",
            title="Carrier arrived — loading started",
            body=f"The carrier has arrived at pickup and started loading {load['origin']} → {load['dest']}.",
            load_id=str(oid),
        )

    updated = await db.loads.find_one({"_id": oid})
    return {"message": "Loading started", "load": _to_str_id(updated)}


@router.post("/loads/{load_id}/start-trip")
async def start_trip(load_id: str, current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    """Carrier marks a loaded load as in-transit. Notifies the vendor
    who posted the load (in-app notification)."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.get("bookedBy") != current_user.id:
        raise HTTPException(status_code=403, detail="You can only start a trip for a load you've booked")
    if load.get("status") not in ("booked", "loading"):
        raise HTTPException(status_code=409, detail=f"Load is '{load.get('status')}' — can't start trip from this stage")

    now = datetime.now(timezone.utc)
    origin_coords = _coords_for_city(load["origin"])

    update_doc = {
        "$set": {
            "status": "in_transit",
            "tripStartedAt": now,
            "currentLat": origin_coords[0] if origin_coords else None,
            "currentLng": origin_coords[1] if origin_coords else None,
            "lastPositionAt": now,
            "updatedAt": now,
        }
    }
    if origin_coords:
        update_doc["$push"] = {
            "positionHistory": {"lat": origin_coords[0], "lng": origin_coords[1], "at": now}
        }

    await db.loads.update_one({"_id": oid}, update_doc)
    await _log_activity(db, oid, "Trip started")

    if load.get("postedBy"):
        await notify_user(
            user_id=load["postedBy"],
            notif_type="trip_started",
            title="Trip started",
            body=f"Your load {load['origin']} → {load['dest']} is now in transit.",
            load_id=str(oid),
        )

    updated = await db.loads.find_one({"_id": oid})
    return {"message": "Trip started", "load": _to_str_id(updated)}


@router.post("/loads/{load_id}/position")
async def post_trip_position(
    load_id: str,
    body: TripPositionUpdate,
    current_user: CurrentUser = Depends(require_role("carrier", "admin")),
):
    """Carrier's browser posts a real GPS position (from
    navigator.geolocation) periodically while a trip is in progress.
    Used to compute remaining distance / ETA and to draw the live
    position on the map."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.get("bookedBy") != current_user.id:
        raise HTTPException(status_code=403, detail="Not your load")
    if load.get("status") != "in_transit":
        raise HTTPException(status_code=409, detail="Trip is not in progress")

    now = datetime.now(timezone.utc)
    await db.loads.update_one(
        {"_id": oid},
        {
            "$set": {
                "currentLat": body.lat,
                "currentLng": body.lng,
                "currentSpeedMph": body.speedMph,
                "currentHeadingDeg": body.headingDeg,
                "lastPositionAt": now,
                "updatedAt": now,
            },
            "$push": {"positionHistory": {"lat": body.lat, "lng": body.lng, "at": now}},
        },
    )
    return {"message": "Position updated"}


@router.get("/loads/{load_id}/trip")
async def get_trip_status(load_id: str, current_user: CurrentUser = Depends(require_role("carrier", "vendor", "admin"))):
    """Live trip status: current position, distance/ETA remaining,
    position history for drawing a trail on the map. Readable by
    the booking carrier OR the vendor who posted the load (so the
    vendor can track their own freight)."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")

    is_carrier_owner = load.get("bookedBy") == current_user.id
    is_vendor_owner = load.get("postedBy") == current_user.id
    if not (is_carrier_owner or is_vendor_owner or current_user.role == "admin"):
        raise HTTPException(status_code=403, detail="Not authorized to view this trip")

    dest_coords = _coords_for_city(load["dest"])
    current_lat = load.get("currentLat")
    current_lng = load.get("currentLng")

    miles_remaining = None
    eta = None
    pct_complete = None

    if current_lat is not None and current_lng is not None and dest_coords:
        miles_remaining = round(haversine_miles(current_lat, current_lng, dest_coords[0], dest_coords[1]), 1)
        hours_remaining = miles_remaining / AVG_TRUCK_SPEED_MPH
        eta_ts = datetime.now(timezone.utc).timestamp() + hours_remaining * 3600
        eta = datetime.fromtimestamp(eta_ts, tz=timezone.utc)
        total_miles = load.get("miles") or 1
        pct_complete = max(0, min(100, round((1 - miles_remaining / total_miles) * 100)))

    return {
        "status": load.get("status"),
        "tripStartedAt": load.get("tripStartedAt"),
        "deliveredAt": load.get("deliveredAt"),
        "currentLat": current_lat,
        "currentLng": current_lng,
        "currentSpeedMph": load.get("currentSpeedMph"),
        "lastPositionAt": load.get("lastPositionAt"),
        "destLat": dest_coords[0] if dest_coords else None,
        "destLng": dest_coords[1] if dest_coords else None,
        "milesRemaining": miles_remaining,
        "estimatedArrival": eta,
        "pctComplete": pct_complete,
        "positionHistory": load.get("positionHistory", [])[-200:],
        "activityLog": load.get("activityLog", []),
        "onBreak": load.get("onBreak", False),
        "breakReason": load.get("breakReason"),
        "breakStartedAt": load.get("breakStartedAt"),
    }


@router.post("/loads/{load_id}/arrive")
async def arrive_at_destination(load_id: str, current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    """Carrier marks that they've arrived at the destination, but haven't
    started unloading yet — a distinct milestone from start-unloading so
    the vendor gets a heads-up the moment the truck shows up."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.get("bookedBy") != current_user.id:
        raise HTTPException(status_code=403, detail="Not your load")
    if load.get("status") not in ("booked", "loading", "in_transit"):
        raise HTTPException(status_code=409, detail=f"Load is '{load.get('status')}' — can't mark arrived from this stage")
    await _log_activity(db, oid, "Arrived at destination")

    if load.get("postedBy"):
        await notify_user(
            user_id=load["postedBy"],
            notif_type="arrived_at_destination",
            title="Carrier arrived at destination",
            body=f"The carrier has arrived at the destination for {load['origin']} → {load['dest']}.",
            load_id=str(oid),
        )

    updated = await db.loads.find_one({"_id": oid})
    return {"message": "Arrival recorded", "load": _to_str_id(updated)}


@router.post("/loads/{load_id}/start-unloading")
async def start_unloading(load_id: str, current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    """Carrier marks that unloading has begun at the destination."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.get("bookedBy") != current_user.id:
        raise HTTPException(status_code=403, detail="Not your load")
    if load.get("status") not in ("booked", "loading", "in_transit", "arrived"):
        raise HTTPException(status_code=409, detail=f"Load is '{load.get('status')}' — can't start unloading from this stage")

    now = datetime.now(timezone.utc)
    await db.loads.update_one({"_id": oid}, {"$set": {"status": "unloading", "unloadingStartedAt": now, "updatedAt": now}})
    await _log_activity(db, oid, "Started unloading")

    if load.get("postedBy"):
        await notify_user(
            user_id=load["postedBy"],
            notif_type="unloading_started",
            title="Unloading started",
            body=f"Unloading has started for {load['origin']} → {load['dest']}.",
            load_id=str(oid),
        )

    updated = await db.loads.find_one({"_id": oid})
    return {"message": "Unloading started", "load": _to_str_id(updated)}


class BreakStartRequest(BaseModel):
    reason: str = "Rest break"


@router.post("/loads/{load_id}/break/start")
async def start_break(
    load_id: str,
    body: BreakStartRequest,
    current_user: CurrentUser = Depends(require_role("carrier", "admin")),
):
    """Driver is taking a break mid-trip (fuel, rest, food, etc.) —
    only valid while actively in transit. Notifies the vendor and logs
    the reason + start time so it shows up in the activity timeline."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.get("bookedBy") != current_user.id:
        raise HTTPException(status_code=403, detail="Not your load")
    if load.get("status") != "in_transit":
        raise HTTPException(status_code=409, detail="Breaks can only be logged while in transit")
    if load.get("onBreak"):
        raise HTTPException(status_code=409, detail="Already on a break")

    now = datetime.now(timezone.utc)
    reason = (body.reason or "Rest break").strip() or "Rest break"
    await db.loads.update_one(
        {"_id": oid},
        {"$set": {"onBreak": True, "breakReason": reason, "breakStartedAt": now, "updatedAt": now}},
    )
    await _log_activity(db, oid, f"Driver started a break ({reason})")

    if load.get("postedBy"):
        await notify_user(
            user_id=load["postedBy"],
            notif_type="break_started",
            title="Driver on a break",
            body=f"The driver for {load['origin']} → {load['dest']} started a break ({reason}).",
            load_id=str(oid),
        )

    updated = await db.loads.find_one({"_id": oid})
    return {"message": "Break started", "load": _to_str_id(updated)}


@router.post("/loads/{load_id}/break/end")
async def end_break(load_id: str, current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    """Driver resumes the trip after a break. Notifies the vendor."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.get("bookedBy") != current_user.id:
        raise HTTPException(status_code=403, detail="Not your load")
    if not load.get("onBreak"):
        raise HTTPException(status_code=409, detail="Not currently on a break")

    now = datetime.now(timezone.utc)
    reason = load.get("breakReason", "break")
    await db.loads.update_one(
        {"_id": oid},
        {"$set": {"onBreak": False, "updatedAt": now}, "$unset": {"breakReason": "", "breakStartedAt": ""}},
    )
    await _log_activity(db, oid, f"Driver resumed trip after {reason.lower()}")

    if load.get("postedBy"):
        await notify_user(
            user_id=load["postedBy"],
            notif_type="break_ended",
            title="Trip resumed",
            body=f"The driver for {load['origin']} → {load['dest']} resumed the trip after a break.",
            load_id=str(oid),
        )

    updated = await db.loads.find_one({"_id": oid})
    return {"message": "Break ended", "load": _to_str_id(updated)}


@router.post("/loads/{load_id}/deliver")
async def mark_delivered(load_id: str, current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    """Carrier marks a load as delivered. Notifies the vendor."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.get("bookedBy") != current_user.id:
        raise HTTPException(status_code=403, detail="Not your load")
    if load.get("status") not in ("booked", "loading", "in_transit", "arrived", "unloading"):
        raise HTTPException(status_code=409, detail=f"Load is '{load.get('status')}' — can't mark delivered from this stage")

    now = datetime.now(timezone.utc)
    await db.loads.update_one(
        {"_id": oid}, {"$set": {"status": "delivered", "deliveredAt": now, "updatedAt": now}}
    )
    await _log_activity(db, oid, "Delivered")

    if load.get("postedBy"):
        await notify_user(
            user_id=load["postedBy"],
            notif_type="trip_delivered",
            title="Load delivered",
            body=f"Your load {load['origin']} → {load['dest']} has been delivered.",
            load_id=str(oid),
        )

    updated = await db.loads.find_one({"_id": oid})
    return {"message": "Marked as delivered", "load": _to_str_id(updated)}


@router.post("/loads/{load_id}/cancel")
async def cancel_booking(load_id: str, current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    """Carrier cancels a load they've booked, releasing it back onto the
    open board. Only allowed before the trip has started — once a load
    is in_transit or delivered, cancelling doesn't make sense."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.get("bookedBy") != current_user.id:
        raise HTTPException(status_code=403, detail="Not your load")
    if load.get("status") != "booked":
        raise HTTPException(
            status_code=409,
            detail=f"Load is '{load.get('status')}' — can only cancel a load that hasn't started transit",
        )

    now = datetime.now(timezone.utc)
    await db.loads.update_one(
        {"_id": oid},
        {
            "$set": {"status": "open", "updatedAt": now},
            "$unset": {"bookedBy": ""},
        },
    )

    if load.get("postedBy"):
        await notify_user(
            user_id=load["postedBy"],
            notif_type="booking_cancelled",
            title="Booking cancelled",
            body=f"A carrier cancelled their booking for {load['origin']} → {load['dest']}. Load is open again.",
            load_id=str(oid),
        )

    updated = await db.loads.find_one({"_id": oid})
    return {"message": "Booking cancelled", "load": _to_str_id(updated)}


# ════════════════════════════════════════════════════════════════
# CARRIER VERIFICATION — real FMCSA SAFER lookup by DOT number.
# Powers a "Verify carrier" action anywhere a carrier's legitimacy
# matters (e.g. before a vendor accepts a bid). Read-only, no auth
# requirement beyond being logged in — this is public government
# data, not sensitive.
# ════════════════════════════════════════════════════════════════
@router.get("/verify-carrier/{dot_number}")
async def verify_carrier(
    dot_number: str,
    current_user: CurrentUser = Depends(require_role("carrier", "vendor", "admin")),
):
    """Look up a carrier's real FMCSA registration, safety rating,
    and insurance status by DOT number. Returns verified=False with
    a reason (not an error) if FMCSA isn't configured or the lookup
    fails, so the UI can show 'unverified' without breaking."""
    if not settings.fmcsa_is_live:
        return {"verified": False, "reason": "FMCSA_WEB_KEY not configured"}

    try:
        record = await fetch_carrier_by_dot(dot_number)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        return {"verified": False, "reason": f"FMCSA lookup failed: {exc}"}

    return {"verified": True, "carrier": record}


# ════════════════════════════════════════════════════════════════
# TELEMATICS — connect a carrier's own Samsara/Motive account so
# real vehicle GPS can feed trip tracking, instead of relying on
# the browser's navigator.geolocation staying open. The token is
# always the CARRIER's own (generated from their own fleet
# dashboard) — NetMile never has its own Samsara/Motive account.
# ════════════════════════════════════════════════════════════════
class TelematicsConnectRequest(BaseModel):
    provider: str  # "samsara" | "motive"
    apiToken: str
    vehicleId: str = ""


@router.post("/telematics/connect")
async def connect_telematics(
    body: TelematicsConnectRequest,
    current_user: CurrentUser = Depends(require_role("carrier", "admin")),
):
    """Validate the token with one real call, then store it on the
    carrier's own profile. Returns 400 with the exact reason if the
    token doesn't work, so the carrier finds out immediately rather
    than mid-trip."""
    provider = body.provider.strip().lower()
    if provider not in {"samsara", "motive"}:
        raise HTTPException(status_code=400, detail="provider must be 'samsara' or 'motive'")

    try:
        location = await test_connection(provider, body.apiToken)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc))

    db = get_db()
    await db.users.update_one(
        {"_id": ObjectId(current_user.id)},
        {"$set": {
            "carrierProfile.telematics": {
                "provider": provider,
                "apiToken": body.apiToken.strip(),
                "vehicleId": body.vehicleId.strip(),
            }
        }},
    )
    return {"connected": True, "provider": provider, "vehicleName": location.get("vehicleName")}


@router.get("/telematics/status")
async def telematics_status(current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    """Whether this carrier has a telematics account connected.
    Never returns the token itself — only what's safe to show in the UI."""
    db = get_db()
    user = await db.users.find_one({"_id": ObjectId(current_user.id)})
    tele = (user or {}).get("carrierProfile", {}).get("telematics", {}) or {}
    provider = tele.get("provider", "")
    return {"connected": bool(provider), "provider": provider or None}


@router.post("/telematics/disconnect")
async def disconnect_telematics(current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    db = get_db()
    await db.users.update_one(
        {"_id": ObjectId(current_user.id)},
        {"$set": {"carrierProfile.telematics": {"provider": "", "apiToken": "", "vehicleId": ""}}},
    )
    return {"connected": False}


@router.post("/loads/{load_id}/telematics-sync")
async def sync_telematics_position(
    load_id: str,
    current_user: CurrentUser = Depends(require_role("carrier", "admin")),
):
    """Pull the carrier's real vehicle GPS from their connected
    Samsara/Motive account and apply it as this trip's current
    position — the same effect as a manual browser-GPS update, but
    sourced from the truck's own hardware instead of the browser tab
    staying open."""
    db = get_db()
    try:
        oid = ObjectId(load_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Load not found")

    load = await db.loads.find_one({"_id": oid})
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.get("bookedBy") != current_user.id:
        raise HTTPException(status_code=403, detail="Not your load")
    if load.get("status") != "in_transit":
        raise HTTPException(status_code=409, detail="Trip is not in progress")

    user = await db.users.find_one({"_id": ObjectId(current_user.id)})
    tele = (user or {}).get("carrierProfile", {}).get("telematics", {}) or {}
    if not tele.get("provider"):
        raise HTTPException(status_code=400, detail="No telematics account connected")

    try:
        loc = await fetch_vehicle_location(tele["provider"], tele["apiToken"], tele.get("vehicleId", ""))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Telematics sync failed: {exc}")

    now = datetime.now(timezone.utc)
    await db.loads.update_one(
        {"_id": oid},
        {
            "$set": {
                "currentLat": loc["lat"],
                "currentLng": loc["lng"],
                "currentSpeedMph": loc.get("speedMph"),
                "currentHeadingDeg": loc.get("headingDeg"),
                "lastPositionAt": now,
                "updatedAt": now,
                "positionSource": tele["provider"],
            },
            "$push": {"positionHistory": {"lat": loc["lat"], "lng": loc["lng"], "at": now}},
        },
    )
    return {"message": "Position synced from " + tele["provider"], "location": loc}
