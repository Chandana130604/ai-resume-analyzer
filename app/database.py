from pymongo import MongoClient
from config import MONGO_URI, DB_NAME

_client = None
_db = None

def get_client():
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI)
    return _client

def get_db():
    global _db
    if _db is None:
        _db = get_client()[DB_NAME]
    return _db

def get_connection():
    return get_db()

# Add these functions to database.py (or wherever your DB helper functions are)

def get_tips(category):
    db = get_db()
    return list(db.tips.find({"category": category}))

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
    db.tips.update_one({"_id": tip_id}, {"$set": {"title": title, "content": content}})

def delete_tip(tip_id):
    db = get_db()
    db.tips.delete_one({"_id": tip_id})

def get_random_tips(n):
    db = get_db()
    tips = list(db.tips.aggregate([{"$sample": {"size": n}}]))
    return tips

# For interviews
def get_interviews():
    db = get_db()
    return list(db.interviews.find())

def delete_interview(interview_id):
    db = get_db()
    db.interviews.delete_one({"_id": interview_id})

# For job templates (if not already present)
def save_job_template(title, desc, skills, exp):
    db = get_db()
    db.job_templates.insert_one({
        "title": title,
        "description": desc,
        "required_skills": skills,
        "experience_required": exp,
        "created_at": datetime.utcnow()
    })

def get_job_templates():
    db = get_db()
    return list(db.job_templates.find())

def update_job_template(template_id, title, desc, skills, exp):
    db = get_db()
    db.job_templates.update_one({"_id": template_id}, {"$set": {
        "title": title, "description": desc, "required_skills": skills, "experience_required": exp
    }})

def delete_job_template(template_id):
    db = get_db()
    db.job_templates.delete_one({"_id": template_id})