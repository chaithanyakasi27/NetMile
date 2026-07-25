# ════════════════════════════════════════════════════════════════
# AI service — single gateway for all AI features (Carrier AI
# Advisor, Vendor AI Rate Recommendation, Vendor AI Procurement
# Assistant). Credentials NEVER leave this file/server.
#
# Mode is controlled by settings.ai_mode ("simulated" | "live").
# Routing: AWS Bedrock credentials → Bedrock, else Anthropic direct.
# ════════════════════════════════════════════════════════════════
import asyncio
import httpx
import json

from app.core.config import settings


# ──────────────────────────────────────────────────────────────
# LIVE MODE — AWS Bedrock (primary) or Anthropic direct (fallback)
# ──────────────────────────────────────────────────────────────

def _use_bedrock() -> bool:
    """True when AWS Bedrock credentials are present in .env."""
    from app.core.config import Settings, _is_placeholder
    # Re-instantiate to read .env fresh — avoids stale module-level import
    s = Settings()
    key_ok = not _is_placeholder(s.aws_access_key_id)
    secret_ok = not _is_placeholder(s.aws_secret_access_key)
    result = key_ok and secret_ok
    print(f"[bedrock] _use_bedrock() → {result} (key_ok={key_ok}, secret_ok={secret_ok})")
    return result


def _bedrock_sync(system_prompt: str, messages: list[dict], max_tokens: int) -> str:
    """Synchronous Bedrock call — run in executor to avoid blocking event loop."""
    import boto3

    # Read fresh settings so we get the runtime values from .env
    from app.core.config import Settings
    s = Settings()

    client = boto3.client(
        "bedrock-runtime",
        region_name=s.aws_region,
        aws_access_key_id=s.aws_access_key_id,
        aws_secret_access_key=s.aws_secret_access_key,
    )
    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": max_tokens,
        "system": system_prompt,
        "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
    })
    response = client.invoke_model(
        modelId=s.bedrock_model_id,
        body=body,
        contentType="application/json",
        accept="application/json",
    )
    result = json.loads(response["body"].read())
    for block in result.get("content", []):
        if block.get("type") == "text":
            return block["text"]
    return ""


async def _call_bedrock(system_prompt: str, messages: list[dict], max_tokens: int) -> str:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None, lambda: _bedrock_sync(system_prompt, messages, max_tokens)
    )


async def _call_anthropic_direct(system_prompt: str, messages: list[dict], max_tokens: int) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        res = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "Content-Type": "application/json",
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": settings.anthropic_model,
                "max_tokens": max_tokens,
                "system": system_prompt,
                "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
            },
        )
    if res.status_code != 200:
        raise RuntimeError(f"Anthropic API error {res.status_code}: {res.text}")
    data = res.json()
    for block in data.get("content", []):
        if block.get("type") == "text":
            return block["text"]
    return ""


async def call_claude(system_prompt: str, messages: list[dict], max_tokens: int = 400) -> str:
    """Dispatch to Bedrock (preferred) or Anthropic direct based on credentials."""
    if settings.ai_mode != "live":
        raise RuntimeError("AI is in simulated mode — call_claude should not be invoked.")
    if _use_bedrock():
        return await _call_bedrock(system_prompt, messages, max_tokens)
    return await _call_anthropic_direct(system_prompt, messages, max_tokens)


# ──────────────────────────────────────────────────────────────
# SIMULATED MODE — deterministic, no network call, free
# ──────────────────────────────────────────────────────────────
def _fmt(n: float) -> str:
    return f"{round(n):,}"


def simulated_advisor_reply(message: str, ranked_loads: list[dict], location: str, cost_per_mile: float) -> str:
    m = (message or "").lower()
    top = ranked_loads[0] if ranked_loads else None
    if not top:
        return (
            "Run a search for your location first — once I see your ranked loads I can "
            "compare them, explain the scoring, or flag markets to avoid."
        )
    if "why" in m and any(k in m for k in ["first", "ranked", "#1", "top"]):
        dest_short = top["dest"].split(",")[0]
        market = top["market"]
        return (
            f"{top['origin'].split(',')[0]} → {top['dest']} ranks #1 because it nets "
            f"${_fmt(top['net'])} ({top['marginPct']}% margin) after your ${cost_per_mile}/mi costs — "
            f"and {dest_short} is a {'strong' if market['score'] >= 80 else 'average' if market['score'] >= 60 else 'weak'} "
            f"market ({market['score']}/100, {market['loadsPerDay']} loads/day), so you won't sit waiting for a reload."
        )
    if "market" in m:
        dest_short = top["dest"].split(",")[0]
        market = top["market"]
        return (
            f"{dest_short} is sitting at {market['score']}/100 — {market['description'].lower()}. "
            f"Average outbound rate there is ${market['avgRatePerMile']}/mi with about "
            f"{market['loadsPerDay']} loads posted per day."
        )
    if "avoid" in m:
        weak = [l for l in ranked_loads if l["market"]["score"] < 55][:3]
        if not weak:
            return "None of your current top loads drop you in a weak market — they're all reasonably liquid destinations."
        names = ", ".join(l["dest"].split(",")[0] for l in weak)
        return (
            f"Watch out for {names} — those destination markets score under 55/100, meaning "
            "thinner outbound freight and longer waits for your next load."
        )
    if "compare" in m:
        if len(ranked_loads) < 2:
            return "I need at least two ranked loads to compare — search your lane first."
        a, b = ranked_loads[0], ranked_loads[1]
        return (
            f"{a['origin'].split(',')[0]}→{a['dest'].split(',')[0]} nets ${_fmt(a['net'])} ({a['marginPct']}%) "
            f"vs {b['origin'].split(',')[0]}→{b['dest'].split(',')[0]} at ${_fmt(b['net'])} ({b['marginPct']}%). "
            f"Also check destination market: {a['market']['score']} vs {b['market']['score']}/100."
        )
    dest_short = top["dest"].split(",")[0]
    return (
        f"Looking at your top load: {top['origin'].split(',')[0]} → {top['dest']}, "
        f"${_fmt(top['rate'])} gross, ${_fmt(top['net'])} net ({top['marginPct']}% margin). "
        f"{dest_short} scores {top['market']['score']}/100 for outbound freight. "
        "Ask me to compare loads, flag weak markets, or explain any number."
    )


def simulated_rate_recommendation(origin: str, dest: str, miles: float, equipment: str, market: dict) -> str:
    mid = round(miles * 2.10)
    advice = (
        "supports a market-rate post with fast pickup"
        if market["score"] >= 75
        else "means a slight premium helps avoid it sitting too long"
        if market["score"] >= 55
        else "means you may need to post above market to attract a carrier quickly"
    )
    return (
        f"For {origin} → {dest} ({miles}mi, {equipment}): post at ${_fmt(mid)} ($2.10/mi). "
        f"Destination market is {market['score']}/100 ({market['description'].lower()}), which {advice}. "
        f"Average lane rate is ~${market['avgRatePerMile']}/mi historically."
    )


def simulated_procurement_reply(message: str, form: dict) -> str:
    m = (message or "").lower()
    origin = form.get("origin") or "Chicago, IL"
    dest = form.get("dest") or "Nashville, TN"
    if "rate" in m and ("post" in m or "should" in m):
        return (
            f"For {origin} → {dest}, post at $2.10/mi — roughly 5% above the trailing 6-month average, "
            "which historically clears within a few hours on this lane."
        )
    if "carrier" in m and any(k in m for k in ["best", "on-time", "top"]):
        return "Midwest Express LLC is your strongest carrier: 96% on-time, A+ grade, 94% tender acceptance across 12 trucks."
    if "rate" in m and any(k in m for k in ["up", "next month", "forecast"]):
        return (
            "Yes — the model projects rates climbing from $2.41/mi now to roughly $2.53/mi by early July, "
            "about a 5% increase, with 84% model confidence."
        )
    if any(k in m for k in ["cut", "save", "10%"]):
        return (
            "Three levers: (1) shift more freight to Midwest Express LLC and Apex Transport (both under "
            "$2.35/mi); (2) consolidate Dry Van volume; (3) post 24–48hrs earlier to avoid last-minute rate spikes."
        )
    if "coverage" in m or "lane" in m:
        return (
            f"Your {origin.split(',')[0]} → {dest.split(',')[0]} lane has the strongest coverage profile — "
            "Midwest Express LLC gives you 94% acceptance probability."
        )
    return (
        f"Based on current data: your {origin}→{dest} lane is running about $2.41/mi with rates trending up "
        "~5% over the next month. Ask me about rates, carrier performance, forecasts, or cost-saving moves."
    )


# ──────────────────────────────────────────────────────────────
# PUBLIC API — used by routers
# ──────────────────────────────────────────────────────────────
async def get_advisor_reply(
    message: str, history: list[dict], ranked_loads: list[dict], location: str, cost_per_mile: float
) -> str:
    if settings.ai_mode == "live":
        top5 = ranked_loads[:5]
        load_lines = " | ".join(
            f"#{i+1}: {l['origin']}→{l['dest']}, {l['equipment']}, {l['miles']}mi, "
            f"Gross ${l['rate']}(${l['grossPerMile']}/mi), NET ${l['net']}({l['marginPct']}%), "
            f"dest market {l['market']['score']}/100({l['market']['description']})"
            for i, l in enumerate(top5)
        )
        system_prompt = (
            f"You are NetMile's AI Load Advisor. Driver based in {location}, costs ${cost_per_mile}/mi total.\n"
            f"Top loads (net ranked): {load_lines}\n"
            "Be concise (3-4 sentences). Always compare gross vs net. Use specific numbers."
        )
        try:
            return await call_claude(system_prompt, history + [{"role": "user", "content": message}], 320)
        except Exception as exc:  # noqa: BLE001
            print(f"[ai] Claude call failed, falling back to simulated reply: {exc}")
            return simulated_advisor_reply(message, ranked_loads, location, cost_per_mile)
    return simulated_advisor_reply(message, ranked_loads, location, cost_per_mile)


async def get_rate_recommendation(
    origin: str, dest: str, miles: float, equipment: str, weight_lbs: float, pickup_date: str, market: dict
) -> str:
    if settings.ai_mode == "live":
        system_prompt = (
            "You are a freight rate advisor for NetMile Shipper Intelligence Platform. "
            "Give concise, specific rate recommendations with real numbers and clear reasoning."
        )
        user_msg = (
            f"Lane: {origin}→{dest}, {miles}mi, {equipment}, {weight_lbs}lbs, pickup {pickup_date}. "
            f"Destination market: {market['score']}/100 ({market['description']}). "
            "Recommend a rate to post. Give: specific recommended rate, range, and 3 bullet reasons. Be direct."
        )
        try:
            return await call_claude(system_prompt, [{"role": "user", "content": user_msg}], 320)
        except Exception as exc:  # noqa: BLE001
            print(f"[ai] Claude call failed, falling back to simulated reply: {exc}")
            return simulated_rate_recommendation(origin, dest, miles, equipment, market)
    return simulated_rate_recommendation(origin, dest, miles, equipment, market)


async def get_procurement_reply(message: str, history: list[dict], form: dict) -> str:
    if settings.ai_mode == "live":
        origin = form.get("origin") or "Chicago"
        dest = form.get("dest") or "Nashville"
        equipment = form.get("equipment") or "Dry Van"
        system_prompt = (
            f"You are NetMile's AI Procurement Assistant for shippers. Context: shipper runs {origin}→{dest} "
            f"lane, {equipment}, monthly spend ~$50K, best carrier: Midwest Express LLC (96% on-time, A+, 94% "
            "acceptance). Rate forecast: +5% next 4 weeks. Give specific, actionable advice with real numbers "
            "in 3-4 sentences."
        )
        try:
            return await call_claude(system_prompt, history + [{"role": "user", "content": message}], 320)
        except Exception as exc:  # noqa: BLE001
            print(f"[ai] Claude call failed, falling back to simulated reply: {exc}")
            return simulated_procurement_reply(message, form)
    return simulated_procurement_reply(message, form)
