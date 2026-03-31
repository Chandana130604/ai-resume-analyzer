from database import get_db
from bson import ObjectId
from datetime import datetime
from notification import create_notification
from safe_objectid import safe_objectid

def create_job(title, desc, skills, exp):
    db = get_db()
    try:
        job = {
            "title": title,
            "description": desc,
            "required_skills": skills,
            "experience_required": exp,
            "created_at": datetime.utcnow()
        }
        result = db.jobs.insert_one(job)
        job_id = result.inserted_id
        for candidate in db.users.find({"role": "candidate"}):
            create_notification(candidate["_id"], f"New job posted: {title}")
        return str(job_id)
    except Exception as e:
        print("Create Job Error:", e)
        return False

def get_jobs():
    db = get_db()
    try:
        jobs = list(db.jobs.find().sort("created_at", -1))
        for job in jobs:
            job["_id"] = str(job["_id"])
        return jobs
    except Exception as e:
        print("Fetch Jobs Error:", e)
        return []

def get_latest_job():
    db = get_db()
    try:
        job = db.jobs.find_one(sort=[("created_at", -1)])
        if job:
            job["_id"] = str(job["_id"])
        return job
    except Exception as e:
        print("Latest Job Error:", e)
        return None

def delete_job(job_id):
    db = get_db()
    oid = safe_objectid(job_id)
    if not oid:
        return False
    try:
        db.jobs.delete_one({"_id": oid})
        return True
    except Exception as e:
        print("Delete Job Error:", e)
        return False