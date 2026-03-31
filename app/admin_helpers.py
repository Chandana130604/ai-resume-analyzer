from database import get_db
from datetime import datetime, timedelta
import pandas as pd
from safe_objectid import safe_objectid

def get_dashboard_stats():
    db = get_db()
    total_users = db.users.count_documents({})
    total_resumes = db.applications.count_documents({})
    active_users = db.users.count_documents({"last_login": {"$gte": datetime.utcnow() - timedelta(days=30)}})
    # Most used skills from applications' matched_keywords field
    pipeline = [
        {"$match": {"matched_keywords": {"$exists": True, "$ne": ""}}},
        {"$project": {"skills": {"$split": ["$matched_keywords", ", "]}}},
        {"$unwind": "$skills"},
        {"$group": {"_id": "$skills", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 5}
    ]
    result = list(db.applications.aggregate(pipeline))
    skill_counts = [(item["_id"], item["count"]) for item in result]
    return total_users, total_resumes, active_users, skill_counts

def get_all_users():
    db = get_db()
    users = list(db.users.find())
    for u in users:
        u["_id"] = str(u["_id"])
        u["blocked"] = u.get("blocked", False)
    return users

def block_user(user_id):
    db = get_db()
    oid = safe_objectid(user_id)
    if oid:
        db.users.update_one({"_id": oid}, {"$set": {"blocked": True}})

def unblock_user(user_id):
    db = get_db()
    oid = safe_objectid(user_id)
    if oid:
        db.users.update_one({"_id": oid}, {"$set": {"blocked": False}})

def delete_user(user_id):
    db = get_db()
    oid = safe_objectid(user_id)
    if oid:
        db.applications.delete_many({"user_id": oid})
        db.resume_history.delete_many({"user_id": oid})
        db.users.delete_one({"_id": oid})

def get_all_applications_data():
    db = get_db()
    apps = list(db.applications.find())
    for a in apps:
        a["_id"] = str(a["_id"])
        a["user_id"] = str(a["user_id"])
        a["job_id"] = str(a["job_id"])
    return apps

def get_job_templates():
    db = get_db()
    templates = list(db.job_templates.find())
    for t in templates:
        t["_id"] = str(t["_id"])
    return templates

def save_job_template(title, description, skills, exp):
    db = get_db()
    db.job_templates.insert_one({
        "title": title,
        "description": description,
        "required_skills": skills,
        "experience_required": exp,
        "created_at": datetime.utcnow()
    })

def update_job_template(template_id, title, description, skills, exp):
    db = get_db()
    oid = safe_objectid(template_id)
    if oid:
        db.job_templates.update_one({"_id": oid}, {"$set": {
            "title": title,
            "description": description,
            "required_skills": skills,
            "experience_required": exp
        }})

def delete_job_template(template_id):
    db = get_db()
    oid = safe_objectid(template_id)
    if oid:
        db.job_templates.delete_one({"_id": oid})

def get_settings():
    db = get_db()
    settings = db.settings.find_one()
    if not settings:
        settings = {"scoring_weights": {"semantic": 0.4, "keyword": 0.3, "ats": 0.3}, "keyword_list": []}
        db.settings.insert_one(settings)
    return settings

def update_settings(weights, keyword_list):
    db = get_db()
    db.settings.update_one({}, {"$set": {"scoring_weights": weights, "keyword_list": keyword_list}}, upsert=True)

def get_feedback():
    db = get_db()
    feedback = list(db.feedback.find().sort("created_at", -1))
    for f in feedback:
        f["_id"] = str(f["_id"])
        f["user_id"] = str(f["user_id"])
    return feedback

def add_feedback(user_id, feedback_text):
    db = get_db()
    oid = safe_objectid(user_id)
    if oid:
        db.feedback.insert_one({
            "user_id": oid,
            "feedback": feedback_text,
            "created_at": datetime.utcnow()
        })

def get_tips(category):
    db = get_db()
    tips = list(db.tips.find({"category": category}))
    for t in tips:
        t["_id"] = str(t["_id"])
    return tips

def add_tip(category, title, content):
    db = get_db()
    db.tips.insert_one({
        "category": category,
        "title": title,
        "content": content,
        "created_at": datetime.utcnow()
    })

def update_tip(tip_id, title, content):
    db = get_db()
    oid = safe_objectid(tip_id)
    if oid:
        db.tips.update_one({"_id": oid}, {"$set": {"title": title, "content": content}})

def delete_tip(tip_id):
    db = get_db()
    oid = safe_objectid(tip_id)
    if oid:
        db.tips.delete_one({"_id": oid})

def skill_demand_trends():
    db = get_db()
    pipeline = [
        {"$unwind": {"path": "$matched_keywords", "preserveNullAndEmptyArrays": True}},
        {"$group": {"_id": {"skill": "$matched_keywords", "date": {"$dateToString": {"format": "%Y-%m", "date": "$created_at"}}}, "count": {"$sum": 1}}},
        {"$sort": {"_id.date": 1}}
    ]
    result = list(db.applications.aggregate(pipeline))
    if not result:
        return pd.DataFrame()
    df = pd.DataFrame(result)
    df[["skill", "month"]] = df["_id"].apply(lambda x: pd.Series([x["skill"], x["date"]]))
    df = df.drop(columns=["_id"])
    pivot = df.pivot(index="month", columns="skill", values="count").fillna(0)
    return pivot

def most_missing_skills():
    db = get_db()
    pipeline = [
        {"$unwind": {"path": "$missing_keywords", "preserveNullAndEmptyArrays": True}},
        {"$group": {"_id": "$missing_keywords", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 10}
    ]
    result = list(db.applications.aggregate(pipeline))
    return result