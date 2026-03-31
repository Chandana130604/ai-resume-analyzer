from database import get_db
from bson import ObjectId
from datetime import datetime
from safe_objectid import safe_objectid

def get_user_applications(user_id):
    db = get_db()
    oid = safe_objectid(user_id)
    if not oid:
        return []
    pipeline = [
        {"$match": {"user_id": oid}},
        {"$sort": {"created_at": -1}},
        {"$lookup": {
            "from": "jobs",
            "localField": "job_id",
            "foreignField": "_id",
            "as": "job"
        }},
        {"$unwind": "$job"}
    ]
    data = list(db.applications.aggregate(pipeline))
    for doc in data:
        doc["_id"] = str(doc["_id"])
        doc["user_id"] = str(doc["user_id"])
        doc["job_id"] = str(doc["job_id"])
        doc["job"]["_id"] = str(doc["job"]["_id"])
    return data

def update_application_status(app_id, status):
    db = get_db()
    oid = safe_objectid(app_id)
    if not oid:
        return
    db.applications.update_one(
        {"_id": oid},
        {"$set": {"status": status}}
    )

def get_all_applications():
    db = get_db()
    pipeline = [
        {"$lookup": {
            "from": "users",
            "localField": "user_id",
            "foreignField": "_id",
            "as": "user"
        }},
        {"$unwind": "$user"},
        {"$lookup": {
            "from": "jobs",
            "localField": "job_id",
            "foreignField": "_id",
            "as": "job"
        }},
        {"$unwind": "$job"},
        {"$sort": {"created_at": -1}}
    ]
    data = list(db.applications.aggregate(pipeline))
    for doc in data:
        doc["_id"] = str(doc["_id"])
        doc["user_id"] = str(doc["user_id"])
        doc["job_id"] = str(doc["job_id"])
        doc["user"]["_id"] = str(doc["user"]["_id"])
        doc["job"]["_id"] = str(doc["job"]["_id"])
    return data

def create_application(user_id, job_id, resume_path, scores):
    db = get_db()
    user_oid = safe_objectid(user_id) if isinstance(user_id, str) else user_id
    job_oid = safe_objectid(job_id) if isinstance(job_id, str) else job_id
    if not user_oid or not job_oid:
        return
    doc = {
        "user_id": user_oid,
        "job_id": job_oid,
        "resume_path": resume_path,
        "semantic_score": scores.get('semantic_score'),
        "keyword_score": scores.get('keyword_score'),
        "ats_score": scores.get('ats_score'),
        "score": scores.get('score'),
        "status": "Applied",
        "resume_text": scores.get('resume_text'),
        "feedback": scores.get('feedback'),
        "matched_keywords": scores.get('matched_keywords'),
        "missing_keywords": scores.get('missing_keywords'),
        "created_at": datetime.utcnow()
    }
    db.applications.insert_one(doc)

def delete_application(application_id):
    db = get_db()
    oid = safe_objectid(application_id)
    if not oid:
        return
    db.applications.delete_one({"_id": oid})