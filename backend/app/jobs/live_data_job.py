# ════════════════════════════════════════════════════════════════
# Live data job — runs on an interval (SIM_TICK_INTERVAL_SECONDS),
# refreshes loads / markets / drivers / fuel_prices collections, and
# broadcasts the changes over WebSocket.
#
# Automatically prefers a real data provider (DAT/Truckstop/EIA)
# when one is configured as live; otherwise uses the built-in
# simulator. See app/services/market_data_provider.py and
# app/services/fuel_service.py for where real integrations attach.
# ════════════════════════════════════════════════════════════════
import asyncio

from app.core.config import settings
from app.core.db import get_db
from app.services.fuel_service import fetch_national_diesel_price_from_eia
from app.services.live_feed import live_feed
from app.services.market_data_provider import get_active_live_provider
from app.services.simulator_service import (
    generate_driver_tick,
    generate_fuel_tick,
    generate_market_tick,
    generate_simulated_loads,
    random_first_last_name,
    random_truck_make,
)

SIMULATED_FLEET_SIZE = 20
_task: asyncio.Task | None = None


async def tick_loads() -> None:
    db = get_db()
    live_provider = get_active_live_provider()

    if live_provider:
        name, fetch_fn = live_provider
        try:
            # Sample size matters here: this batch fully replaces the
            # `loads` collection every tick, and search only ever sees
            # whatever's in that window. 200 out of a 15k+ pool meant
            # any given city's loads (including the newer synthetic
            # supplement) had low, constantly-shifting odds of being
            # present at the moment someone actually searched. A much
            # larger sample makes city-specific results reliably show
            # up instead of flickering in and out every 8 seconds.
            # Insert the WHOLE dataset every tick, not a partial random
            # sample. A partial sample (even a large one) means any city
            # with only a handful of matching loads — like most cities in
            # the synthetic 60-day supplement — has a real chance of
            # having zero of its loads present at the exact moment
            # someone searches, purely due to the random draw. This is a
            # local/demo server, not something under real production
            # load, so there's no good reason to sample at all here.
            loads = await fetch_fn("Dallas, TX", "Any", 999999)

        except Exception as exc:  # noqa: BLE001
            print(f'[sim] Live provider "{name}" failed, falling back to simulator: {exc}')
            loads = generate_simulated_loads(40)
    else:
        name = "simulated"
        loads = generate_simulated_loads(40)

    # Expire old machine-fed loads, insert fresh ones (vendor-posted loads untouched).
    await db.loads.delete_many(
        {"source": {"$in": ["simulated", "dataset", "dataset_60day", "dat", "truckstop"]}, "status": "open"}
    )
    if loads:
        try:
            await db.loads.insert_many(loads, ordered=False)
        except Exception as exc:  # noqa: BLE001
            print(f"[sim] tick_loads insert error: {exc}")

    await live_feed.broadcast("loads_tick", {"count": len(loads), "source": name})


async def tick_markets() -> None:
    db = get_db()
    # Prefer real dataset-derived market scores; fall back to simulator.
    market_docs = None
    if settings.use_dataset_loads:
        try:
            from app.services.dataset_provider import dataset_is_available, market_docs_from_dataset

            if dataset_is_available():
                market_docs = market_docs_from_dataset()
        except Exception as exc:  # noqa: BLE001
            print(f"[sim] dataset markets failed, using simulator: {exc}")
    if not market_docs:
        market_docs = generate_market_tick()
    for m in market_docs:
        await db.markets.update_one({"city": m["city"]}, {"$set": m}, upsert=True)
    await live_feed.broadcast("markets_tick", {"count": len(market_docs)})


async def tick_fleet() -> None:
    db = get_db()
    existing_count = await db.drivers.count_documents({"telemetrySource": "simulated"})

    # Bootstrap the simulated fleet on first run
    if existing_count < SIMULATED_FLEET_SIZE:
        to_create = []
        for i in range(existing_count, SIMULATED_FLEET_SIZE):
            first_name, last_name = random_first_last_name(i + 1)
            doc = {
                "driverRef": f"DRV-SIM-{i + 1:04d}",
                "dotNumber": str(1000000 + (i * 137) % 8999999),
                "firstName": first_name,
                "lastName": last_name,
                "vehicleId": f"TRK-{1000 + (i * 91) % 8999}",
                "truckType": ["Dry Van", "Reefer", "Flatbed", "Step Deck"][i % 4],
                "make": random_truck_make(i + 1),
                "year": 2014 + (i % 10),
                "telemetrySource": "simulated",
                **generate_driver_tick(i + 1),
            }
            to_create.append(doc)
        if to_create:
            try:
                await db.drivers.insert_many(to_create, ordered=False)
            except Exception:  # noqa: BLE001
                pass

    drivers = await db.drivers.find({"telemetrySource": "simulated"}, {"_id": 1}).to_list(length=None)
    import time as _time

    tick_seed = int(_time.time())
    for idx, d in enumerate(drivers):
        await db.drivers.update_one({"_id": d["_id"]}, {"$set": generate_driver_tick(idx + 1, tick_seed)})

    await live_feed.broadcast("fleet_tick", {"count": len(drivers)})


async def tick_fuel() -> None:
    db = get_db()
    if settings.eia_is_live:
        try:
            live = await fetch_national_diesel_price_from_eia()
            fuel_docs = [
                {
                    "region": "US_NATIONAL",
                    "pricePerGallon": live["pricePerGallon"],
                    "fuelType": "diesel",
                    "source": "eia",
                    "asOf": live["asOf"],
                }
            ]
        except Exception as exc:  # noqa: BLE001
            print(f"[sim] EIA fetch failed, falling back to simulator: {exc}")
            fuel_docs = generate_fuel_tick()
    else:
        fuel_docs = generate_fuel_tick()

    for f in fuel_docs:
        await db.fuel_prices.update_one({"region": f["region"]}, {"$set": f}, upsert=True)
    await live_feed.broadcast("fuel_tick", {"count": len(fuel_docs)})


async def run_tick() -> None:
    try:
        await asyncio.gather(tick_loads(), tick_markets(), tick_fleet(), tick_fuel())
    except Exception as exc:  # noqa: BLE001
        print(f"[sim] tick failed: {exc}")


async def _loop() -> None:
    while True:
        await run_tick()
        await asyncio.sleep(settings.sim_tick_interval_seconds)


def start_live_data_job() -> None:
    global _task
    if _task is not None:
        return
    print(f"[sim] Starting live data job (interval {settings.sim_tick_interval_seconds}s)")
    _task = asyncio.create_task(_loop())


def stop_live_data_job() -> None:
    global _task
    if _task is not None:
        _task.cancel()
        _task = None
