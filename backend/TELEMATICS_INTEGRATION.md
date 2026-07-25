# Telematics Integration — Samsara & Motive

Real vehicle GPS from a carrier's OWN Samsara or Motive account can
now feed trip tracking, instead of relying solely on the browser tab
staying open with navigator.geolocation.

## How this is different from EIA/ORS/FMCSA/OWM
Those four use ONE server-side API key (yours) for the whole app.
Telematics is per-carrier: each driver generates their own token from
their own Samsara/Motive dashboard and connects it themselves. NetMile
never has its own Samsara or Motive account.

## Getting a token (what to tell carriers)
- Samsara: Settings → Developer → API Tokens → Add an API Token.
  Read access to "Vehicle Statistics" is enough for location.
  https://developers.samsara.com/docs/getting-started
- Motive: Admin → Developers → request/generate an API key.
  https://developer-docs.gomotive.com/reference/getting-started-with-your-api

## New files
- app/services/telematics_service.py — fetches vehicle location from
  either provider; raises a clean RuntimeError on any failure
  (bad token, no vehicles, network issue) so callers can show the
  carrier exactly what went wrong.

## Files changed
- app/models/user.py — added TelematicsConnection to CarrierProfile
  (provider, apiToken, vehicleId — stored per-carrier, never
  returned to the frontend after saving)
- app/routers/carrier_router.py — 4 new endpoints:
    POST /api/carrier/telematics/connect       — validates + stores
    GET  /api/carrier/telematics/status         — connected? which provider?
    POST /api/carrier/telematics/disconnect
    POST /api/carrier/loads/{id}/telematics-sync — pulls one real GPS
                                                    fix and applies it
                                                    to the trip, same
                                                    effect as a manual
                                                    browser-GPS update
  (also fixed a pre-existing duplicate `verifyCarrier` line in the
  frontend api object while in this area of the code)
- NetMile.html —
    - Account panel: new "Fleet tracking" card — connect/disconnect,
      provider dropdown, token + optional vehicle ID inputs
    - Trip view (in_transit): new "↻ Sync GPS from Samsara/Motive"
      button, shown only when a carrier has one connected

## Verified before shipping
- Both response parsers tested against realistic Samsara/Motive
  payload shapes (confirmed via their public API docs)
- Unsupported provider / empty token correctly raise clean errors
- Token is never echoed back in any API response after connect
- All new endpoints require carrier auth (require_role)
- Full HTML syntax integrity (braces/parens/backticks) verified
- All referenced CSS classes confirmed to exist in the stylesheet

## Known simplification (documented, not hidden)
The API token is stored as plaintext in MongoDB on the user document.
For an MVP/pilot this matches how the rest of the app stores
comparable data, but before real carriers connect real fleet
accounts, this should move to encryption-at-rest (e.g. via a KMS or
application-level encryption) — flagging honestly rather than
overstating security posture.
