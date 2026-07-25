# NetMile

A freight load board and carrier trip-planning platform — live load search,
AI-assisted multi-leg trip planning, real routing/weather/fuel-price
integrations, and per-region cost modeling based on ATRI's Operational Costs
of Trucking data.

## Structure

```
netmile/
├── backend/     FastAPI + MongoDB Atlas — see backend/README.md
└── frontend/    Next.js 14 (carrier + vendor apps) — see frontend/README.md
```

## Getting started

- **Deploying to Railway + Vercel:** see [`DEPLOYMENT_GUIDE.md`](./DEPLOYMENT_GUIDE.md)
- **Running locally:** see the README in each subfolder — backend on
  `:4000`, frontend on `:3000`, pointed at each other via
  `NEXT_PUBLIC_API_URL` / `CLIENT_ORIGIN`

## License

MIT — see [`LICENSE`](./LICENSE).
