# NetMile Web (Next.js rebuild)

Replaces the single static `frontend/index.html` with a proper Next.js app:
separate `/carrier` and `/vendor` route trees, each with its own login/register
and its own auth cookie namespace (`netmile_carrier_access` /
`netmile_vendor_access`) — a carrier session cannot open vendor pages and
vice versa (enforced in `middleware.ts`).

The load board auto-refreshes: it listens on the backend's existing `/ws`
WebSocket (`loads_tick` messages) and silently re-runs the current search
whenever the board changes — no more manual re-search.

## Prerequisites
- Node.js 18+
- The existing NetMile FastAPI backend running (see main repo), by default
  on `http://localhost:4000`

## Setup

```bash
npm install
cp .env.local.example .env.local
# edit .env.local if your backend isn't on localhost:4000
npm run dev
```

Open http://localhost:3000.

## Structure

```
app/
  page.tsx                 landing page, role picker
  carrier/
    login/  register/      carrier-only auth
    dashboard/              live load board (auto-refresh)
    booked/                 booked loads
  vendor/
    login/  register/       vendor-only auth
    dashboard/              posted loads
    post/                   post-a-load form
    analytics/               lane + spend analytics
middleware.ts               route guard, per-role cookies
lib/api.ts                  typed API client (wraps FastAPI backend)
lib/useLiveFeed.ts           WebSocket hook driving auto-refresh
components/                 Logo, CarrierShell, VendorShell
```

## Notes / next steps
- This covers the core flows (auth, live board, booking, posting, basic
  analytics) wired to your existing endpoints. Trip tracking / map view,
  telematics, notifications, and the AI chat panel from the old
  `index.html` weren't ported yet — say the word and I'll bring those
  over next.
- For production, put `NEXT_PUBLIC_API_URL` behind HTTPS and set your
  FastAPI `CLIENT_ORIGIN` to your deployed Next.js domain (CORS).
- Logo is a hand-drawn SVG mark (`components/Logo.tsx`) in your black/amber
  theme — happy to iterate on it if you want a different shape.
