# ════════════════════════════════════════════════════════════════
# Market data provider — thin wrapper around external freight
# data APIs (DAT, Truckstop.com). Currently these are STUBS that
# raise because no real key is configured; the live data job falls
# back to the simulator automatically.
#
# TO GO LIVE:
#   1. Add real keys to .env (DAT_API_KEY / TRUCKSTOP_API_KEY)
#   2. Implement the fetch logic below per that provider's docs
#   3. Nothing else needs to change — settings.dat_is_live flips to
#      True automatically and app/jobs/live_data_job.py will start
#      calling these instead of the simulator.
# ════════════════════════════════════════════════════════════════
import httpx

from app.core.config import settings


async def fetch_loads_from_dat(origin: str, equipment: str, radius_miles: int = 150) -> list[dict]:
    """
    Fetch live load postings from DAT's load board API.
    Docs (once you have access): https://developer.dat.com/
    """
    if not settings.dat_is_live:
        raise RuntimeError("DAT_API_KEY not configured — using simulated data instead")

    # ── TODO: implement real DAT API call ──────────────────────────
    # Example shape once implemented:
    #
    # async with httpx.AsyncClient() as client:
    #     res = await client.post(
    #         f"{settings.dat_api_base_url}/loads/search",
    #         headers={"Authorization": f"Bearer {settings.dat_api_key}"},
    #         json={"origin": origin, "equipmentType": equipment, "radius": radius_miles},
    #     )
    #     data = res.json()
    #     return [_map_dat_load_to_internal(l) for l in data["loads"]]

    raise NotImplementedError("fetch_loads_from_dat not yet implemented — add your DAT integration here")


async def fetch_loads_from_truckstop(origin: str, equipment: str, radius_miles: int = 150) -> list[dict]:
    """
    Fetch live load postings from Truckstop.com's API.
    Docs (once you have access): https://truckstop.com/developers
    """
    if not settings.truckstop_is_live:
        raise RuntimeError("TRUCKSTOP_API_KEY not configured — using simulated data instead")
    # ── TODO: implement real Truckstop API call ────────────────────
    raise NotImplementedError("fetch_loads_from_truckstop not yet implemented — add your integration here")


def _map_dat_load_to_internal(dat_load: dict) -> dict:
    """Maps a DAT API load record into our internal Load schema shape.
    Fill this in once you can see a real DAT response payload."""
    # TODO: map fields, e.g.:
    # return {
    #     "loadRef": dat_load["loadId"],
    #     "origin": f'{dat_load["origin"]["city"]}, {dat_load["origin"]["state"]}',
    #     "dest": f'{dat_load["destination"]["city"]}, {dat_load["destination"]["state"]}',
    #     "equipment": dat_load["equipmentType"],
    #     "miles": dat_load["tripMiles"],
    #     "rate": dat_load["rate"],
    # }
    raise NotImplementedError("_map_dat_load_to_internal not yet implemented")


def get_active_live_provider():
    """Returns (name, fetch_fn) for whichever live provider is configured,
    or None if none are live yet (caller should fall back to the simulator).

    Priority: real API key > parsed dataset > simulator.
    """
    if settings.dat_is_live:
        return "dat", fetch_loads_from_dat
    if settings.truckstop_is_live:
        return "truckstop", fetch_loads_from_truckstop
    # No external API key — prefer the real parsed dataset over the simulator.
    if settings.use_dataset_loads:
        from app.services.dataset_provider import dataset_is_available, fetch_loads_from_dataset

        if dataset_is_available():
            return "dataset", fetch_loads_from_dataset
    return None
