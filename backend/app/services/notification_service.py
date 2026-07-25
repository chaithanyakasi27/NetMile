# ════════════════════════════════════════════════════════════════
# Notification service — in-app notifications only for now (no
# email/SMS provider configured). A notification is just a document
# in the `notifications` collection tied to a userId; the recipient
# sees it next time they call GET /api/notifications.
#
# TO ADD EMAIL LATER: this is the single place to extend — call an
# email provider (e.g. Resend, SendGrid) inside notify_user() after
# the DB write, gated behind a new settings flag. No call-site
# changes needed elsewhere in the app.
# ════════════════════════════════════════════════════════════════
from datetime import datetime, timezone

from app.core.db import get_db


async def notify_user(user_id: str, notif_type: str, title: str, body: str, load_id: str | None = None) -> None:
    """Create an in-app notification for a user. Fire-and-forget —
    callers should not let a notification failure block the main
    action (e.g. starting a trip should succeed even if this fails)."""
    db = get_db()
    try:
        await db.notifications.insert_one(
            {
                "userId": user_id,
                "type": notif_type,
                "title": title,
                "body": body,
                "loadId": load_id,
                "read": False,
                "createdAt": datetime.now(timezone.utc),
            }
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[notify] Failed to create notification for user {user_id}: {exc}")
