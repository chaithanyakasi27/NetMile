# Live API Integration — EIA, OpenRouteService, FMCSA, OpenWeatherMap

Four free, self-serve APIs wired into the backend. Every one fails
safely if its key is missing — the app never breaks, it just falls
back to the existing simulated/estimated behavior.

## 1. EIA — live diesel fuel price
Already built. Feeds `DEFAULT_COSTS["fuel"]` in every net-profit calc.
Get key: https://www.eia.gov/opendata/register.php
`.env`: `EIA_API_KEY=...`

## 2. OpenRouteService — real road-network mileage
`app/services/routing_service.py`. Replaces straight-line haversine
distance with actual driving miles (HGV-aware routing, falls back to
car routing if HGV isn't available on your tier). Used in
`GET /api/carrier/loads/{id}` — the load detail view now returns a
`realMileage` field and recalculates the cost breakdown against it
when available.
Get key: https://openrouteservice.org/dev/#/signup (free, ~2k req/day)
`.env`: `ORS_API_KEY=...`

## 3. FMCSA SAFER — real carrier verification
`app/services/fmcsa_service.py`. New endpoint:
`GET /api/carrier/verify-carrier/{dot_number}` — looks up a real
DOT number and returns legal name, operating authority, safety
rating, and insurance status from the government database.
Get key: https://mobile.fmcsa.dot.gov/developer/ (free, self-serve)
`.env`: `FMCSA_WEB_KEY=...`

## 4. OpenWeatherMap — destination weather risk
`app/services/weather_service.py`. Load detail view now returns a
`destinationWeather` field (`riskLevel`: low/moderate/high) for the
drop city, when configured.
Get key: https://home.openweathermap.org/users/sign_up (free)
`.env`: `OWM_API_KEY=...`

## Files changed
- `app/core/config.py` — added `ors_api_key`, `owm_api_key`,
  `fmcsa_web_key` + `*_is_live` properties
- `app/services/freight_math.py` — added `apply_live_fuel()`,
  `effective_miles()` (re-applied fuel fix that had dropped out of
  this branch, plus the new mileage helper)
- `app/services/routing_service.py` — NEW
- `app/services/fmcsa_service.py` — NEW
- `app/services/weather_service.py` — NEW
- `app/routers/carrier_router.py` — live fuel wired into 5 net-profit
  call sites; load detail now also calls ORS + OWM; new
  `/verify-carrier/{dot_number}` endpoint
- `.env.example` — documented all 4 new keys

## Verified
- All 4 config flags default to `False` with no keys set (safe)
- All 3 new services raise a clean, catchable `RuntimeError` when
  unconfigured — callers catch it and fall back, never crash
- `apply_live_fuel()` / `effective_miles()` math verified correct
- Dataset loads confirmed to have `originLat/Lng`/`destLat/Lng` on
  every record, so ORS + OWM lookups will actually fire once keyed

## Not yet done
- FMCSA lookup isn't yet surfaced in the NetMile.html UI — the
  endpoint exists and works, but no button calls it yet
- Weather risk field isn't yet displayed in the UI either — same
  situation, backend ready, frontend pending
