import spacy
from sentence_transformers import SentenceTransformer
import numpy as np
import re
import os
import openai
from streamlit import cache_resource

# Load spaCy model (once)
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    import subprocess
    subprocess.run(["python", "-m", "spacy", "download", "en_core_web_sm"])
    nlp = spacy.load("en_core_web_sm")

@cache_resource
def load_embedding_model():
    """Load sentence transformer model (cached)."""
    return SentenceTransformer('all-MiniLM-L6-v2')

def compute_semantic_similarity(text1, text2):
    """Return cosine similarity percentage between two texts."""
    if not text1.strip() or not text2.strip():
        return 0.0
    model = load_embedding_model()
    emb1 = model.encode([text1])[0]
    emb2 = model.encode([text2])[0]
    sim = np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2))
    return float(sim) * 100

def analyze_resume_with_job(resume_text, job_description):
    """
    Analyze resume against job description.
    Returns dict with scores, matched/missing keywords, and ATS feedback.
    """
    if not resume_text or not job_description:
        return None

    # ---------- Keyword extraction ----------
    job_doc = nlp(job_description.lower())
    job_keywords = [token.lemma_ for token in job_doc
                    if token.is_alpha and not token.is_stop and len(token.text) > 2]
    job_keywords = list(set(job_keywords))  # unique

    resume_lower = resume_text.lower()
    matched = [kw for kw in job_keywords if kw in resume_lower]
    missing = [kw for kw in job_keywords if kw not in resume_lower]

    keyword_score = (len(matched) / len(job_keywords)) * 100 if job_keywords else 0

    # ---------- Semantic similarity ----------
    semantic_score = compute_semantic_similarity(resume_text, job_description)

    # ---------- ATS feedback & score ----------
    ats_feedback = []
    if len(resume_text) < 500:
        ats_feedback.append("Resume too short – add more details.")
    elif len(resume_text) > 3000:
        ats_feedback.append("Resume too long – consider being more concise.")

    # Contact info checks
    if not re.search(r'\S+@\S+', resume_text):
        ats_feedback.append("Email address not found.")
    if not re.search(r'\d{10}', resume_text):
        ats_feedback.append("Phone number (10‑digit) not found.")

    # Spelling? (optional, skip for performance)
    ats_score = 100 - (len(ats_feedback) * 5)
    ats_score = max(0, min(100, ats_score))

    # ---------- Overall score ----------
    final_score = (0.4 * semantic_score) + (0.3 * keyword_score) + (0.3 * ats_score)

    return {
        "final_score": round(final_score, 1),
        "semantic_score": round(semantic_score, 1),
        "keyword_score": round(keyword_score, 1),
        "ats_score": round(ats_score, 1),
        "matched_keywords": matched[:10],
        "missing_keywords": missing[:10],
        "ats_feedback": ats_feedback
    }

def rewrite_resume_section(section_text, section_type="summary", job_description=""):
    """
    Use OpenAI to rewrite a resume section.
    Returns improved text or original if no API key.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return f"AI rewrite not available. Original {section_type}:\n{section_text}"

    openai.api_key = api_key
    prompt = f"""
You are an expert resume writer. Improve the following {section_type} section of a resume to be more compelling, concise, and tailored for the job description below.

Job Description:
{job_description}

Original {section_type}:
{section_text}

Improved version:
"""
    try:
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=300,
            temperature=0.7
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"OpenAI error: {e}")
        return section_text  # fallback