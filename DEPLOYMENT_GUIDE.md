# NetMile — Full Deployment Guide
**Stack: MongoDB Atlas (DB) + Railway (Backend) + Vercel (Frontend)**
All free. No credit card required for any of these steps.

---

## Step 1 — MongoDB Atlas (Database)

1. Go to https://cloud.mongodb.com → **Sign up** (free, no card)
2. Create a **Free M0 cluster** → choose any region (pick US East for low latency)
3. **Database Access** → Add database user:
   - Username: `netmile`
   - Password: generate a strong one, **copy it**
   - Role: Read and write to any database
4. **Network Access** → Add IP Address → **Allow Access from Anywhere** (`0.0.0.0/0`)
   - (Railway uses dynamic IPs so we need this)
5. **Connect** → Drivers → Copy the connection string. It looks like:
   ```
   mongodb+srv://netmile:<password>@cluster0.xxxxx.mongodb.net/netmile?retryWrites=true&w=majority
   ```
   Replace `<password>` with the password you saved.
6. **Keep this connection string** — you'll paste it as `MONGO_URI` in Railway.

---

## Step 2 — Railway (Backend)

1. Go to https://railway.app → **Sign up with GitHub** (free $5/mo credit)
2. Click **New Project** → **Deploy from GitHub repo**
3. Connect your GitHub account → select your NetMile repo
   - Since backend and frontend live in the same repo (`backend/` and `frontend/` subfolders), set **Root Directory** to `backend/` in the service's Settings tab
   - If not pushed to GitHub yet: Railway also supports **Deploy from local directory** via CLI (see below)
4. Railway auto-detects Python/FastAPI. Once deployed, go to **Variables** tab and add ALL of these:

   | Variable | Value |
   |---|---|
   | `MONGO_URI` | Your Atlas connection string |
   | `MONGO_DB_NAME` | `netmile` |
   | `ENVIRONMENT` | `production` |
   | `CLIENT_ORIGIN` | `https://your-app.vercel.app` (fill in after Step 3) |
   | `JWT_ACCESS_SECRET` | Run: `python3 -c "import secrets; print(secrets.token_hex(48))"` |
   | `JWT_REFRESH_SECRET` | Run same command again (different value) |
   | `ANTHROPIC_API_KEY` | Your Anthropic key |
   | `AI_PROVIDER_MODE` | `live` |
   | `EIA_API_KEY` | Your EIA key |
   | `ORS_API_KEY` | Your ORS key |
   | `OWM_API_KEY` | Your OWM key |
   | `FMCSA_WEB_KEY` | Your FMCSA key |

5. Railway auto-assigns a public URL like `https://netmile-backend.up.railway.app`
   → **Copy this URL**

### Alternative: Deploy via Railway CLI (if not on GitHub yet)
```bash
npm install -g @railway/cli
cd netmile/backend
railway login
railway init        # creates new project
railway up          # deploys current folder
railway variables set MONGO_URI="mongodb+srv://..."   # set each variable
```

### Seed the database after first deploy:
```bash
railway run python -m app.seed
```

---

## Step 3 — Vercel (Frontend)

The frontend is a Next.js 14 app (`frontend/`), not static HTML — it reads its
API URL from an environment variable at build time, so there's no file to
hand-edit before deploying.

1. Go to https://vercel.com → **Sign up with GitHub** (free)
2. Click **Add New → Project** → import your NetMile repo
3. Since backend and frontend live in the same repo, set **Root Directory**
   to `frontend/` in the import screen (Vercel auto-detects Next.js once you
   do — no build command changes needed)
4. Under **Environment Variables**, add:
   ```
   NEXT_PUBLIC_API_URL = https://netmile-backend.up.railway.app
   ```
   (your actual Railway URL from Step 2)
5. Deploy — Vercel gives you a URL like `https://netmile.vercel.app`

6. **Go back to Railway** → update `CLIENT_ORIGIN` variable to your Vercel URL:
   ```
   CLIENT_ORIGIN=https://netmile.vercel.app
   ```
   Railway auto-redeploys when you change variables.

---

## Step 4 — Seed the Database

After Railway is running, seed the markets and carrier companies:

```bash
# Via Railway CLI
railway run python -m app.seed

# Or via Railway Dashboard → your service → Shell tab:
python -m app.seed
```

---

## Step 5 — Verify Everything Works

1. Visit `https://your-railway-url.up.railway.app/health` — should return:
   ```json
   {"status": "ok", "env": "production", "aiMode": "live", ...}
   ```
2. Open your Vercel URL — NetMile should load and connect to the backend
3. Register an account, search loads, check the AI advisor

---

## Free Tier Limits (nothing to worry about at pilot scale)

| Service | Free Limit |
|---|---|
| MongoDB Atlas M0 | 512 MB storage, shared compute, no time limit |
| Railway | $5/mo credit (~500 hrs of a small service) |
| Vercel | Unlimited static deploys, 100 GB bandwidth/mo |
| EIA | No rate limit on free tier |
| ORS | ~2,000 req/day |
| OWM | 1,000 req/day |
| FMCSA | No stated limit |

---

## Custom Domain (optional, free on both platforms)

- **Vercel**: Project Settings → Domains → add `app.netmile.io` → update DNS CNAME
- **Railway**: Service Settings → Networking → Custom Domain → add `api.netmile.io`

