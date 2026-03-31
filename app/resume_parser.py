import re
import spacy
from PyPDF2 import PdfReader
from docx import Document
import pdfplumber

# Load spaCy model
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    import subprocess
    subprocess.run(["python", "-m", "spacy", "download", "en_core_web_sm"])
    nlp = spacy.load("en_core_web_sm")

def parse_resume(file):
    """Extract plain text from PDF or DOCX."""
    text = ""
    if file.type == "application/pdf":
        reader = PdfReader(file)
        for page in reader.pages:
            text += page.extract_text() or ""
    elif file.type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        doc = Document(file)
        for para in doc.paragraphs:
            text += para.text + "\n"
    else:
        raise ValueError("Unsupported file type")
    return text

def extract_name(text):
    """Extract name from first line or capitalized words."""
    lines = text.strip().split("\n")
    for line in lines[:3]:
        name_match = re.match(r'^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)', line.strip())
        if name_match:
            return name_match.group(1)
    return "Not found"

def extract_email(text):
    match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', text)
    return match.group(0) if match else "Not found"

def extract_phone(text):
    match = re.search(r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', text)
    return match.group(0) if match else "Not found"

def extract_skills(text, skill_list=None):
    if skill_list is None:
        skill_list = ["python", "java", "sql", "javascript", "html", "css", "react",
                      "node", "mongodb", "mysql", "aws", "docker", "git", "django",
                      "flask", "c++", "c#", "php", "typescript", "angular", "vue",
                      "spring", "kotlin", "swift", "ruby", "go", "rust"]
    found = [skill for skill in skill_list if skill.lower() in text.lower()]
    return found

def extract_education(text):
    degrees = ["bachelor", "master", "phd", "b.sc", "m.sc", "b.tech", "m.tech",
               "ba", "ma", "b.e", "m.e", "b.com", "m.com", "bca", "mca"]
    found = [deg for deg in degrees if deg.lower() in text.lower()]
    return found

def extract_experience(text):
    exp_match = re.search(r'(\d+)\+?\s*(?:years?|yrs?)', text, re.IGNORECASE)
    return exp_match.group(1) if exp_match else "0"

def extract_all_resume_fields(text):
    """Return a dict with all extracted fields."""
    return {
        "name": extract_name(text),
        "email": extract_email(text),
        "phone": extract_phone(text),
        "skills": extract_skills(text),
        "education": extract_education(text),
        "experience_years": extract_experience(text)
    }

def check_ats_formatting(pdf_file):
    """
    Analyze PDF for ATS compatibility.
    Returns a list of issues.
    """
    issues = []
    try:
        with pdfplumber.open(pdf_file) as pdf:
            text = ""
            for page in pdf.pages:
                text += page.extract_text() or ""
            if len(text.strip()) < 100:
                issues.append("⚠️ PDF text extraction produced very little content. Resume may be image-based or scanned.")
            # Check for tables
            tables = pdf.pages[0].extract_tables()
            if tables and any(tables):
                issues.append("📊 Tables detected – some ATS may not parse tables correctly.")
    except Exception as e:
        issues.append(f"Error analyzing PDF: {e}")
    return issues