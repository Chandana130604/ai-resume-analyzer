from database import get_db
from bson import ObjectId
from datetime import datetime
from safe_objectid import safe_objectid

def create_notification(user_id, message):
    db = get_db()
    oid = safe_objectid(user_id) if isinstance(user_id, str) else user_id
    if not oid:
        return
    db.notifications.insert_one({
        "user_id": oid,
        "message": message,
        "is_read": False,
        "created_at": datetime.utcnow()
    })

def get_notifications(user_id):
    db = get_db()
    oid = safe_objectid(user_id) if isinstance(user_id, str) else user_id
    if not oid:
        return []
    notifications = list(db.notifications.find({"user_id": oid}).sort("created_at", -1))
    for n in notifications:
        n["_id"] = str(n["_id"])
        n["user_id"] = str(n["user_id"])
    return notifications

def mark_as_read(notification_id):
    db = get_db()
    oid = safe_objectid(notification_id)
    if not oid:
        return
    db.notifications.update_one(
        {"_id": oid},
        {"$set": {"is_read": True}}
    )