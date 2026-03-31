from database import get_db
from bson import ObjectId
from datetime import datetime
from safe_objectid import safe_objectid

def save_resume_history(user_id, resume_text, structured_data, analysis_result):
    db = get_db()
    oid = safe_objectid(user_id) if isinstance(user_id, str) else user_id
    if not oid:
        return
    db.resume_history.insert_one({
        "user_id": oid,
        "resume_text": resume_text,
        "structured_data": structured_data,
        "analysis_result": analysis_result,
        "created_at": datetime.utcnow()
    })

def get_user_resume_history(user_id):
    db = get_db()
    oid = safe_objectid(user_id) if isinstance(user_id, str) else user_id
    if not oid:
        return []
    history = list(db.resume_history.find({"user_id": oid}).sort("created_at", -1))
    for h in history:
        h["_id"] = str(h["_id"])
        h["user_id"] = str(h["user_id"])
    return history