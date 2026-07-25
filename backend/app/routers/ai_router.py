# ════════════════════════════════════════════════════════════════
# AI router — the ONLY place the frontend talks to for AI features.
# Persists chat history per user/assistant-type in chat_sessions.
# ════════════════════════════════════════════════════════════════
from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import CurrentUser, require_role
from app.models.misc import AdvisorMessageRequest, ProcurementMessageRequest, RateRecommendationRequest
from app.services.ai_service import get_advisor_reply, get_procurement_reply, get_rate_recommendation
from app.services.freight_math import DEFAULT_COSTS, cost_per_mile, rank_loads_by_net_profit

router = APIRouter(prefix="/api/ai", tags=["ai"])

DFW_ALIASES = ["fort worth", "dallas", "arlington"]
DEFAULT_MARKET = {"score": 40, "loadsPerDay": 60, "avgRatePerMile": 2.10, "description": "Regional market"}

ADVISOR_WELCOME = (
    "Hi! I'm your NetMile AI Advisor.\n\n"
    "I show you TRUE net profitability — not just gross rates. Set your location below and "
    "tap Find My Best Loads, then ask me anything."
)
PROCUREMENT_WELCOME = (
    "Hi! I'm your NetMile Procurement AI.\n\n"
    "I can help you:\n"
    "• Optimize posting rates by lane\n"
    "• Predict carrier acceptance before tendering\n"
    "• Identify cost-saving opportunities in your network\n"
    "• Forecast rate movements for procurement planning\n\n"
    "What would you like to optimize?"
)


async def _get_or_create_session(user_id: str, assistant_type: str, welcome: str | None = None) -> dict:
    db = get_db()
    session = await db.chat_sessions.find_one({"userId": user_id, "assistantType": assistant_type})
    if not session:
        now = datetime.now(timezone.utc)
        doc = {
            "userId": user_id,
            "assistantType": assistant_type,
            "messages": [{"role": "assistant", "content": welcome, "createdAt": now}] if welcome else [],
            "createdAt": now,
            "updatedAt": now,
        }
        result = await db.chat_sessions.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc
    return session


@router.get("/mode")
async def ai_mode(current_user: CurrentUser = Depends(require_role("carrier", "vendor", "admin"))):
    return {"mode": settings.ai_mode, "model": settings.anthropic_model if settings.ai_mode == "live" else "local-simulated-engine"}


@router.get("/advisor/history")
async def advisor_history(current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    session = await _get_or_create_session(current_user.id, "carrier_advisor", ADVISOR_WELCOME)
    return {"messages": session["messages"]}


@router.post("/advisor/message")
async def advisor_message(body: AdvisorMessageRequest, current_user: CurrentUser = Depends(require_role("carrier", "admin"))):
    db = get_db()
    session = await _get_or_create_session(current_user.id, "carrier_advisor")

    short_origin = body.origin.split(",")[0].strip()
    is_dfw = short_origin.lower() in DFW_ALIASES
    query: dict = {"status": "open"}
    if body.equipment != "Any":
        query["equipment"] = body.equipment
    query["origin"] = (
        {"$regex": f"^({'|'.join(DFW_ALIASES)})", "$options": "i"}
        if is_dfw
        else {"$regex": f"^{short_origin}", "$options": "i"}
    )

    candidate_loads = await db.loads.find(query).limit(200).to_list(length=200)
    unique_dests = list({l["dest"] for l in candidate_loads})
    market_docs = await db.markets.find({"city": {"$in": unique_dests}}).to_list(length=None)
    market_map = {m["city"]: m for m in market_docs}

    def market_lookup(city: str) -> dict:
        m = market_map.get(city)
        if m:
            return {"score": m["score"], "loadsPerDay": m["loadsPerDay"], "avgRatePerMile": m["avgRatePerMile"], "description": m.get("description", "")}
        return dict(DEFAULT_MARKET)

    simplified = [
        {"origin": l["origin"], "dest": l["dest"], "equipment": l["equipment"], "miles": l["miles"], "rate": l["rate"]}
        for l in candidate_loads
    ]
    ranked_loads = rank_loads_by_net_profit(simplified, market_lookup, DEFAULT_COSTS)

    history = [{"role": m["role"], "content": m["content"]} for m in session["messages"][-10:]]
    reply = await get_advisor_reply(body.message, history, ranked_loads, body.origin, cost_per_mile(DEFAULT_COSTS))

    now = datetime.now(timezone.utc)
    new_messages = session["messages"] + [
        {"role": "user", "content": body.message, "createdAt": now},
        {"role": "assistant", "content": reply, "createdAt": now},
    ]
    await db.chat_sessions.update_one(
        {"_id": session["_id"]}, {"$set": {"messages": new_messages, "updatedAt": now}}
    )

    return {"reply": reply, "messages": new_messages}


@router.post("/rate-recommendation")
async def rate_recommendation(body: RateRecommendationRequest, current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    db = get_db()
    market_doc = await db.markets.find_one({"city": {"$regex": body.dest.split(",")[0], "$options": "i"}})
    market = (
        {"score": market_doc["score"], "loadsPerDay": market_doc["loadsPerDay"], "avgRatePerMile": market_doc["avgRatePerMile"], "description": market_doc.get("description", "")}
        if market_doc
        else dict(DEFAULT_MARKET)
    )

    recommendation = await get_rate_recommendation(
        body.origin, body.dest, body.miles, body.equipment, body.weightLbs, body.pickupDate, market
    )
    return {"recommendation": recommendation, "market": market}


@router.get("/procurement/history")
async def procurement_history(current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    session = await _get_or_create_session(current_user.id, "vendor_procurement", PROCUREMENT_WELCOME)
    return {"messages": session["messages"]}


@router.post("/procurement/message")
async def procurement_message(body: ProcurementMessageRequest, current_user: CurrentUser = Depends(require_role("vendor", "admin"))):
    db = get_db()
    session = await _get_or_create_session(current_user.id, "vendor_procurement")

    history = [{"role": m["role"], "content": m["content"]} for m in session["messages"][-10:]]
    form = {"origin": body.origin, "dest": body.dest, "equipment": body.equipment}
    reply = await get_procurement_reply(body.message, history, form)

    now = datetime.now(timezone.utc)
    new_messages = session["messages"] + [
        {"role": "user", "content": body.message, "createdAt": now},
        {"role": "assistant", "content": reply, "createdAt": now},
    ]
    await db.chat_sessions.update_one(
        {"_id": session["_id"]}, {"$set": {"messages": new_messages, "updatedAt": now}}
    )

    return {"reply": reply, "messages": new_messages}
