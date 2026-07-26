# ════════════════════════════════════════════════════════════════
# MongoDB connection (Motor — async driver for FastAPI)
# ════════════════════════════════════════════════════════════════
import certifi
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None


async def connect_db() -> AsyncIOMotorDatabase:
    global _client, _db
    if _db is not None:
        return _db

    _client = AsyncIOMotorClient(
        settings.mongo_uri,
        serverSelectionTimeoutMS=5000,
        # Minimal container images (e.g. Railway's Nixpacks build) often
        # ship without a full system CA bundle, which pymongo's TLS
        # handshake needs to verify Atlas's certificate — this shows up
        # as "SSL: TLSV1_ALERT_INTERNAL_ERROR" even with fully correct
        # credentials and network access. Pointing explicitly at
        # certifi's bundled CA file sidesteps the container's (possibly
        # incomplete) system store entirely.
        tlsCAFile=certifi.where(),
    )
    _db = _client[settings.mongo_db_name]

    # Fail fast with a clear error if Mongo isn't reachable, instead
    # of silently hanging on first real query.
    try:
        await _client.admin.command("ping")
        print(f"[db] Connected to MongoDB at {settings.mongo_uri}")
    except Exception as exc:
        print(f"[db] Failed to connect to MongoDB: {exc}")
        print(
            "[db] Make sure MongoDB is running locally, or set MONGO_URI in "
            ".env to a remote cluster (e.g. MongoDB Atlas)."
        )
        raise

    await _ensure_indexes(_db)
    return _db


async def _ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    await db.users.create_index("email", unique=True)
    await db.loads.create_index("loadRef", unique=True)
    await db.loads.create_index([("origin", 1), ("equipment", 1), ("status", 1)])
    await db.markets.create_index("city", unique=True)
    await db.carrier_companies.create_index("name", unique=True)
    await db.drivers.create_index("driverRef", unique=True)
    await db.fuel_prices.create_index("region", unique=True)
    await db.chat_sessions.create_index(
        [("userId", 1), ("assistantType", 1)], unique=True
    )


def get_db() -> AsyncIOMotorDatabase:
    if _db is None:
        raise RuntimeError("Database not connected yet — call connect_db() first")
    return _db


async def close_db() -> None:
    global _client, _db
    if _client is not None:
        _client.close()
        _client = None
        _db = None
