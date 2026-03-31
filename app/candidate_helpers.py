# Candidate helper functions
import random
import requests
from bs4 import BeautifulSoup
from gtts import gTTS
import os
import openai
from database import get_db

def compare_multiple_jobs(resume_text, jobs):
    from ai_engine import analyze_resume_with_job
    results = []
    for job in jobs:
        job_desc = job["description"] + " " + job.get("required_skills", "")
        result = analyze_resume_with_job(resume_text, job_desc)
        results.append({
            "title": job["title"],
            "score": result.get("final_score", 0),
            "missing": result.get("missing_keywords", [])
        })
    return results

def career_suggestions(user_skills):
    # Simple keyword-based suggestions (can be enhanced with AI)
    career_map = {
        "python": "Data Scientist, Machine Learning Engineer, Backend Developer",
        "java": "Software Engineer, Android Developer",
        "sql": "Database Administrator, Data Analyst",
        "javascript": "Frontend Developer, Full Stack Developer",
        "html": "Web Developer, UI/UX Designer",
        "css": "Frontend Developer, Web Designer",
        "react": "React Developer, Frontend Engineer",
        "node": "Backend Developer, Full Stack Developer",
        "mongodb": "Database Administrator, Backend Developer",
        "aws": "Cloud Architect, DevOps Engineer"
    }
    suggestions = set()
    for skill in user_skills:
        if skill.lower() in career_map:
            suggestions.add(career_map[skill.lower()])
    if not suggestions:
        suggestions.add("General Software Developer")
    return list(suggestions)[:3]

def generate_interview_questions(job_description):
    # Use OpenAI or simple template
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        openai.api_key = api_key
        prompt = f"Generate 5 interview questions for the following job description:\n{job_description}"
        try:
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,
                temperature=0.7
            )
            return response.choices[0].message.content.strip().split("\n")
        except:
            pass
    # Fallback: generic questions
    return [
        "What interests you about this role?",
        "Can you describe a challenging project you worked on?",
        "How do you stay updated with industry trends?",
        "Tell me about a time you had to work under pressure.",
        "Where do you see yourself in 5 years?"
    ]

def analyze_linkedin_profile(url):
    # This is a placeholder – real scraping requires authentication and is against ToS.
    # We'll simulate a simple extraction.
    try:
        response = requests.get(url)
        soup = BeautifulSoup(response.text, 'html.parser')
        # Very basic: just extract some text
        text = soup.get_text()
        # Extract name (rough)
        name = "Unknown"
        # You would need to parse properly with LinkedIn's API
        return {"name": name, "skills": ["Python", "Java"]}  # dummy
    except:
        return None

def text_to_speech(text):
    tts = gTTS(text, lang='en')
    tts.save("feedback.mp3")
    return open("feedback.mp3", "rb")