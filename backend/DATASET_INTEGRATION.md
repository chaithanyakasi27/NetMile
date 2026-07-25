# NetMile — Complete Build (Notifications + Real Dataset + Visible Badge)

This package has EVERYTHING:

## 1. Notifications feature (your dev work)
app/routers/notifications_router.py + app/services/notification_service.py,
wired into app/main.py. Untouched by the dataset work.

## 2. Real dataset (15,000 loads from 100k-load broker dump, 3 formats)
app/services/dataset_provider.py, app/data/loads_seed.json (all w/ coords),
app/data/markets_seed.json (99 cities scored by real outbound density).
Selector prefers dataset > simulator. Real deadhead via haversine.
Market scores: Chicago 99, Ontario 94, Laredo 93.

## 3. Visible "LIVE DATASET" badge
/health reports "dataSource":"dataset"; NetMile.html shows a green
"● LIVE DATASET · 100K real loads" badge under the logo when connected.
Falls back to amber "SIMULATED data" if the dataset isn't active.

## Run
  conda activate netmile
  cd netmile-backend-python
  pip install -r requirements.txt -r requirements-dev.txt
  python -m tests.run_mock_server
Then open ../NetMile.html — look for the green badge under the NetMile logo.

Toggle dataset off: USE_DATASET_LOADS=false in .env
