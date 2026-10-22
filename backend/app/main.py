# ════════════════════════════════════════════════════════════════
# FastAPI app — middleware + route mounting + lifespan (DB connect,
# background job start/stop, WebSocket feed).
# ════════════════════════════════════════════════════════════════
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.db import close_db, connect_db
from app.jobs.live_data_job import start_live_data_job, stop_live_data_job
from app.routers import ai_router, auth_router, carrier_router, live_router, notifications_router, vendor_router
from app.services.live_feed import live_feed


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    start_live_data_job()
    print(f"\n🚛 NetMile (Python) backend running on http://localhost:{settings.port}")
    print(f"   Environment: {settings.environment}")
    print(
        f"   AI mode:     {settings.ai_mode.upper()} "
        f"{'(add ANTHROPIC_API_KEY to .env to go live)' if settings.ai_mode == 'simulated' else ''}"
    )
    print(f"   WebSocket:   ws://localhost:{settings.port}/ws")
    print(f"   Health:      http://localhost:{settings.port}/health\n")
    yield
    stop_live_data_job()
    await close_db()


app = FastAPI(title="NetMile Backend (Python)", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.client_origin == "*" else [settings.client_origin, "http://localhost:3000", "http://localhost:4000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request, exc: StarletteHTTPException):
    detail = exc.detail
    if isinstance(detail, dict):
        body = detail
    else:
        body = {"error": detail}
    return JSONResponse(status_code=exc.status_code, content=body)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    return JSONResponse(status_code=400, content={"error": "Validation failed", "details": exc.errors()})


@app.get("/health")
async def health(request: Request):
    from app.services.market_data_provider import get_active_live_provider

    provider = get_active_live_provider()
    data_source = provider[0] if provider else "simulated"
    return {
        "status": "ok",
        "env": settings.environment,
        "aiMode": settings.ai_mode,
        "dataSource": data_source,
        "time": datetime.now(timezone.utc).isoformat(),
        "bootId": getattr(request.app.state, "boot_id", None),
    }


app.include_router(auth_router.router)
app.include_router(carrier_router.router)
app.include_router(vendor_router.router)
app.include_router(ai_router.router)
app.include_router(live_router.router)
app.include_router(notifications_router.router)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await live_feed.connect(websocket)
    try:
        while True:
            await websocket.receive_text()  # we don't expect client messages, just keep the connection open
    except WebSocketDisconnect:
        live_feed.disconnect(websocket)
