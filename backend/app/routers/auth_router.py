# ════════════════════════════════════════════════════════════════
# Auth router — register / login / refresh / logout / me
# Supports both "carrier" and "vendor" account types.
# ════════════════════════════════════════════════════════════════
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError

from app.core.db import get_db
from app.core.deps import CurrentUser, require_auth
from app.core.security import (
    hash_password,
    sign_access_token,
    sign_refresh_token,
    verify_password,
    verify_refresh_token,
)
from app.core.security import TokenError
from app.models.user import (
    AuthResponse,
    RefreshRequest,
    UserLoginRequest,
    UserOut,
    UserRegisterRequest,
    UserUpdateRequest,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _user_to_out(doc: dict) -> UserOut:
    doc = {**doc, "_id": str(doc["_id"])}
    return UserOut.model_validate(doc)


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(body: UserRegisterRequest):
    db = get_db()

    existing = await db.users.find_one({"email": body.email.lower()})
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    now = datetime.now(timezone.utc)

    if body.role.value == "carrier":
        carrier_profile = body.carrierProfile.model_dump() if body.carrierProfile else _default_carrier_profile()
        vendor_profile = {}
    elif body.role.value == "vendor":
        carrier_profile = {}
        vendor_profile = body.vendorProfile.model_dump() if body.vendorProfile else _default_vendor_profile()
    else:
        carrier_profile = {}
        vendor_profile = {}

    doc = {
        "email": body.email.lower(),
        "passwordHash": hash_password(body.password),
        "name": body.name,
        "role": body.role.value,
        "phone": body.phone,
        "isActive": True,
        "lastLoginAt": None,
        "carrierProfile": carrier_profile,
        "vendorProfile": vendor_profile,
        "refreshTokenVersion": 0,
        "createdAt": now,
        "updatedAt": now,
    }

    try:
        result = await db.users.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    doc["_id"] = result.inserted_id
    access_token = sign_access_token(str(doc["_id"]), doc["role"], doc["email"])
    refresh_token = sign_refresh_token(str(doc["_id"]), doc["refreshTokenVersion"])

    return AuthResponse(user=_user_to_out(doc), accessToken=access_token, refreshToken=refresh_token)


def _default_carrier_profile() -> dict:
    return {
        "homeBaseCity": "Fort Worth, TX",
        "equipmentTypes": ["Dry Van"],
        "mcNumber": "",
        "dotNumber": "",
        "fleetSize": 1,
        "costProfile": {"fuel": 0.60, "driverPay": 0.45, "insurance": 0.08, "maintenance": 0.15, "tolls": 0.05},
    }


def _default_vendor_profile() -> dict:
    return {"companyName": "", "industry": "General Freight", "monthlyLoadVolume": 0, "preferredLanes": []}


@router.post("/login", response_model=AuthResponse)
async def login(body: UserLoginRequest):
    db = get_db()
    user = await db.users.find_one({"email": body.email.lower()})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.get("isActive", True):
        raise HTTPException(status_code=403, detail="Account is deactivated")
    if not verify_password(body.password, user["passwordHash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    now = datetime.now(timezone.utc)
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"lastLoginAt": now, "updatedAt": now}})
    user["lastLoginAt"] = now

    access_token = sign_access_token(str(user["_id"]), user["role"], user["email"])
    refresh_token = sign_refresh_token(str(user["_id"]), user.get("refreshTokenVersion", 0))

    return AuthResponse(user=_user_to_out(user), accessToken=access_token, refreshToken=refresh_token)


@router.post("/refresh")
async def refresh(body: RefreshRequest):
    db = get_db()
    try:
        payload = verify_refresh_token(body.refreshToken)
    except TokenError:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    try:
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
    except InvalidId:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    if not user or not user.get("isActive", True):
        raise HTTPException(status_code=401, detail="User no longer active")
    if user.get("refreshTokenVersion", 0) != payload.get("tokenVersion"):
        raise HTTPException(status_code=401, detail="Refresh token has been revoked")

    access_token = sign_access_token(str(user["_id"]), user["role"], user["email"])
    new_refresh_token = sign_refresh_token(str(user["_id"]), user.get("refreshTokenVersion", 0))
    return {"accessToken": access_token, "refreshToken": new_refresh_token}


@router.post("/logout")
async def logout(current_user: CurrentUser = Depends(require_auth)):
    """Bumps refreshTokenVersion so all outstanding refresh tokens for this
    user become invalid immediately ("log out everywhere")."""
    db = get_db()
    await db.users.update_one({"_id": ObjectId(current_user.id)}, {"$inc": {"refreshTokenVersion": 1}})
    return {"message": "Logged out"}


@router.get("/me")
async def me(current_user: CurrentUser = Depends(require_auth)):
    db = get_db()
    user = await db.users.find_one({"_id": ObjectId(current_user.id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user": _user_to_out(user)}


@router.patch("/me")
async def update_me(body: UserUpdateRequest, current_user: CurrentUser = Depends(require_auth)):
    db = get_db()
    updates = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    if updates:
        updates["updatedAt"] = datetime.now(timezone.utc)
        await db.users.update_one({"_id": ObjectId(current_user.id)}, {"$set": updates})

    user = await db.users.find_one({"_id": ObjectId(current_user.id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user": _user_to_out(user)}
