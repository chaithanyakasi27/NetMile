# ════════════════════════════════════════════════════════════════
# Notifications router — in-app notifications for both carriers
# and vendors (e.g. "carrier started your load", "load delivered").
# ════════════════════════════════════════════════════════════════
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException

from app.core.db import get_db
from app.core.deps import CurrentUser, require_auth

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def _to_str_id(doc: dict) -> dict:
    return {**doc, "_id": str(doc["_id"])}


@router.get("")
async def list_notifications(current_user: CurrentUser = Depends(require_auth)):
    db = get_db()
    notifs = await db.notifications.find({"userId": current_user.id}).sort("createdAt", -1).limit(50).to_list(length=50)
    unread_count = await db.notifications.count_documents({"userId": current_user.id, "read": False})
    return {"count": len(notifs), "unreadCount": unread_count, "notifications": [_to_str_id(n) for n in notifs]}


@router.post("/{notif_id}/read")
async def mark_read(notif_id: str, current_user: CurrentUser = Depends(require_auth)):
    db = get_db()
    try:
        oid = ObjectId(notif_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Notification not found")

    result = await db.notifications.update_one(
        {"_id": oid, "userId": current_user.id}, {"$set": {"read": True}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"message": "Marked as read"}


@router.post("/read-all")
async def mark_all_read(current_user: CurrentUser = Depends(require_auth)):
    db = get_db()
    await db.notifications.update_many({"userId": current_user.id, "read": False}, {"$set": {"read": True}})
    return {"message": "All notifications marked as read"}
