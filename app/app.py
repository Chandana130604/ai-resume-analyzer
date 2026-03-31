# app.py – AI Resume Analyzer (Clean Version)

import streamlit as st
from dotenv import load_dotenv
load_dotenv()
from datetime import datetime
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from streamlit_extras.colored_header import colored_header
from streamlit_extras.stylable_container import stylable_container
from streamlit_autorefresh import st_autorefresh
import time
import base64
import pywhatkit
import random

# MongoDB and custom modules
from database import get_db
from auth import login_user, register_user
from job_engine import create_job, get_jobs, delete_job
from notification import get_notifications, create_notification, mark_as_read
from application_engine import (
    get_user_applications,
    update_application_status,
    get_all_applications,
    delete_application,
    create_application
)
from ai_engine import analyze_resume_with_job, rewrite_resume_section
from resume_parser import parse_resume, extract_all_resume_fields
from resume_history import save_resume_history, get_user_resume_history
from pdf_generator import generate_optimized_pdf
from admin_helpers import *
from candidate_helpers import *
from safe_objectid import safe_objectid

# ========== PAGE CONFIG ==========
st.set_page_config(page_title="AI Resume Analyzer", layout="wide", initial_sidebar_state="expanded")

# ========== DARK MODE ==========
if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = False

def inject_dark_mode_html():
    dark_mode_html = """
    <div class="dark-mode-toggle" onclick="toggleDarkMode()">🌓 Dark Mode</div>
    <script>
    function toggleDarkMode() {
        const root = document.documentElement;
        const isDark = root.classList.contains('dark-mode');
        if (isDark) {
            root.classList.remove('dark-mode');
            localStorage.setItem('theme', 'light');
        } else {
            root.classList.add('dark-mode');
            localStorage.setItem('theme', 'dark');
        }
    }
    if (localStorage.getItem('theme') === 'dark') {
        document.documentElement.classList.add('dark-mode');
    }
    </script>
    <style>
    .dark-mode {
        --bg: #1e1e2f;
        --text: #f0f0f0;
        --card-bg: #2d2d44;
    }
    .dark-mode body {
        background: linear-gradient(135deg, #1a1a2e, #16213e);
    }
    .dark-mode .card {
        background: #2d2d44;
        color: #f0f0f0;
    }
    .dark-mode .stMetric {
        background: #2d2d44;
        color: #f0f0f0;
    }
    .dark-mode .streamlit-expanderHeader {
        background: #3a3a5a;
        color: #f0f0f0;
    }
    .dark-mode .stDataFrame {
        background: #2d2d44;
    }
    </style>
    """
    st.markdown(dark_mode_html, unsafe_allow_html=True)

try:
    with open('styles.css') as f:
        st.markdown(f'<style>{f.read()}</style>', unsafe_allow_html=True)
except FileNotFoundError:
    pass
inject_dark_mode_html()

# ========== SESSION STATE ==========
if "user" not in st.session_state:
    st.session_state.user = None
def logout():
    st.session_state.user = None

# ========== HELPER FUNCTIONS (Stubs / Implementations) ==========

def send_email(to_email, subject, body):
    """Stub – replace with actual SMTP."""
    st.info(f"📧 Email would be sent to {to_email}: {subject}")
    return True

def send_whatsapp_pywhatkit(phone, message):
    try:
        if not phone.startswith("+"):
            st.error("Phone must include country code (+91...)")
            return False
        if not message.strip():
            st.error("Message cannot be empty")
            return False
        st.info("Opening WhatsApp Web... Please wait ⏳")
        time.sleep(3)
        pywhatkit.sendwhatmsg_instantly(
            phone_no=phone,
            message=message,
            wait_time=15,
            tab_close=True
        )
        return True
    except Exception as e:
        st.error(f"Error: {e}")
        return False

def check_ats_formatting(resume_file):
    """Return list of ATS formatting issues."""
    import pdfplumber
    issues = []
    try:
        with pdfplumber.open(resume_file) as pdf:
            text = ""
            for page in pdf.pages:
                text += page.extract_text() or ""
            if len(text.strip()) < 100:
                issues.append("⚠️ PDF text extraction produced very little content. Resume may be image-based or scanned.")
            tables = pdf.pages[0].extract_tables()
            if tables and len(tables) > 0:
                issues.append("📊 Tables detected – some ATS may not parse tables correctly.")
    except Exception as e:
        issues.append(f"Error analyzing PDF: {e}")
    return issues

def get_job_recommendations(user_id):
    """Get top 3 job recommendations based on user's latest resume skills."""
    db = get_db()
    user = db.users.find_one({"_id": safe_objectid(user_id)})
    if not user:
        return []
    latest = db.resume_history.find_one({"user_id": safe_objectid(user_id)}, sort=[("created_at", -1)])
    if not latest:
        return []
    skills = latest.get("structured_data", {}).get("skills", [])
    jobs = db.jobs.find()
    scores = []
    for job in jobs:
        job_skills = job.get("required_skills", "").lower().split(",")
        match_count = sum(1 for skill in skills if skill.lower() in job_skills)
        if match_count > 0:
            score = (match_count / len(job_skills)) * 100 if job_skills else 0
            scores.append((job, score))
    scores.sort(key=lambda x: x[1], reverse=True)
    return scores[:3]

def schedule_interview(candidate_email, candidate_name, job_title, date, time_slot):
    db = get_db()
    interview = {
        "candidate_email": candidate_email,
        "candidate_name": candidate_name,
        "job_title": job_title,
        "date": date,
        "time": time_slot,
        "created_at": datetime.utcnow(),
        "status": "scheduled"
    }
    db.interviews.insert_one(interview)
    subject = f"Interview Scheduled for {job_title}"
    body = f"Dear {candidate_name},\n\nYour interview for {job_title} is scheduled on {date} at {time_slot}.\n\nBest regards,\nRecruitment Team"
    send_email(candidate_email, subject, body)
    return True

def build_resume_form():
    """Step‑by‑step resume builder."""
    st.subheader("📝 Build Your Resume")
    with st.form("resume_builder"):
        name = st.text_input("Full Name")
        email = st.text_input("Email")
        phone = st.text_input("Phone")
        summary = st.text_area("Professional Summary")
        education = st.text_area("Education (each line: Degree, Institution, Year)")
        experience = st.text_area("Work Experience (each line: Title, Company, Duration, Achievements)")
        skills = st.text_input("Skills (comma separated)")
        submitted = st.form_submit_button("Generate Resume")
        if submitted:
            st.session_state.built_resume = {
                "name": name, "email": email, "phone": phone,
                "summary": summary,
                "education": education.split("\n"),
                "experience": experience.split("\n"),
                "skills": [s.strip() for s in skills.split(",")]
            }
            st.success("Resume built! Download as PDF below.")
    return st.session_state.get("built_resume")

def show_skill_gap_chart(matched, missing):
    fig = go.Figure(go.Bar(
        x=['Matched Skills', 'Missing Skills'],
        y=[len(matched), len(missing)],
        marker_color=['#2ecc71', '#e74c3c'],
        text=[len(matched), len(missing)],
        textposition='auto'
    ))
    fig.update_layout(title="Skill Gap Analysis", yaxis_title="Count")
    st.plotly_chart(fig, use_container_width=True)

def show_job_recommendations(recommendations):
    if not recommendations:
        st.info("No job recommendations available.")
        return
    st.subheader("🎯 Recommended Jobs for You")
    cols = st.columns(min(len(recommendations), 3))
    for i, (job, score) in enumerate(recommendations[:3]):
        with cols[i % 3]:
            with stylable_container(
                key=f"job_{i}",
                css_styles="""
                    {
                        background: white;
                        border-radius: 15px;
                        padding: 15px;
                        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                        margin: 10px;
                    }
                """
            ):
                st.markdown(f"### {job['title']}")
                st.write(f"**Match Score:** {score:.0f}%")
                st.progress(score/100)
                st.write(f"**Required Skills:** {job.get('required_skills', 'N/A')}")
                if st.button(f"Apply for {job['title']}", key=f"apply_{i}"):
                    create_application(
                        user_id=st.session_state.user["_id"],
                        job_id=job["_id"],
                        resume_path="",
                        scores={"score": score}
                    )
                    st.success("Application submitted!")

# ----- Bonus feature stubs (implement as needed) -----
def compare_multiple_jobs(resume_text, job_objs):
    """Return list of dicts with comparison scores."""
    results = []
    for job in job_objs:
        # Dummy scoring – replace with real logic
        results.append({
            "Job Title": job["title"],
            "Match Score": round(random.uniform(50, 100), 1)
        })
    return results

def career_suggestions(skills):
    """Return career path suggestions based on skills."""
    suggestions = []
    if "python" in [s.lower() for s in skills]:
        suggestions.append("Data Scientist / ML Engineer")
    if "java" in [s.lower() for s in skills]:
        suggestions.append("Backend Developer")
    if not suggestions:
        suggestions.append("General Software Developer")
    return suggestions

def generate_interview_questions(job_desc):
    """Generate sample interview questions from job description."""
    return [
        "Tell me about your experience with the required skills.",
        "Describe a challenging project you worked on.",
        "How do you stay updated with industry trends?"
    ]

def analyze_linkedin_profile(url):
    """Stub for LinkedIn profile analysis."""
    return {"name": "John Doe", "skills": ["Python", "Data Analysis"]}

def text_to_speech(text):
    """Stub for TTS – returns a BytesIO object."""
    from io import BytesIO
    buffer = BytesIO()
    buffer.write(b"fake audio data")
    buffer.seek(0)
    return buffer

# ========== SIDEBAR ==========
def render_sidebar():
    with st.sidebar:
        st.image("https://img.icons8.com/color/96/000000/resume.png", width=80)
        st.title("🚀 AI Resume Analyzer")
        st.markdown("---")
        if st.session_state.user is None:
            menu = st.radio("Navigation", ["👤 Admin Login", "👨‍💻 Candidate Login", "📝 Candidate Signup"])
            return menu
        st.markdown(f"**👋 Welcome, {st.session_state.user['name']}**")
        st.markdown(f"📧 {st.session_state.user['email']}")
        st.markdown(f"🔑 Role: **{st.session_state.user['role'].capitalize()}**")
        st.markdown("---")
        st.button("🚪 Logout", on_click=logout)
        return None

menu = render_sidebar()

# ========== ADMIN DASHBOARD ==========
def recruiter_dashboard():
    st_autorefresh(interval=5000, key="admin_refresh")
    st.title("📊 Admin Dashboard")

    tabs = st.tabs(["📈 Overview", "👥 User Management", "📄 Resume Data", "📋 Job Templates", "⚙️ AI Controls", "📊 Reports", "💬 Feedback", "📝 Content"])

    # Tab 1: Overview
    with tabs[0]:
        total_users, total_resumes, active_users, top_skills = get_dashboard_stats()
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("👥 Total Users", total_users)
        col2.metric("📄 Resumes Analyzed", total_resumes)
        col3.metric("🟢 Active Users (30d)", active_users)
        col4.metric("🏆 Top Skill", top_skills[0][0] if top_skills else "N/A")
        if top_skills:
            st.markdown("### 🔥 Top 5 Skills")
            df_skills = pd.DataFrame(top_skills, columns=["Skill", "Count"])
            st.bar_chart(df_skills.set_index("Skill"))

    # Tab 2: User Management
    with tabs[1]:
        st.subheader("👥 User Management")
        users = get_all_users()
        if users:
            df_users = pd.DataFrame(users)
            st.dataframe(df_users[["email", "name", "role", "blocked"]])
            selected_user = st.selectbox("Select user to manage", df_users["email"])
            user = df_users[df_users["email"] == selected_user].iloc[0]
            col1, col2, col3 = st.columns(3)
            if col1.button("🔒 Block", key=f"block_{user['_id']}"):
                block_user(user["_id"])
                st.success("User blocked")
                st.rerun()
            if col2.button("🔓 Unblock", key=f"unblock_{user['_id']}"):
                unblock_user(user["_id"])
                st.success("User unblocked")
                st.rerun()
            if col3.button("🗑 Delete", key=f"delete_user_{user['_id']}"):
                delete_user(user["_id"])
                st.success("User deleted")
                st.rerun()
        else:
            st.info("No users found.")

    # Tab 3: Resume Data
    with tabs[2]:
        st.subheader("📄 Resume Data Monitoring")
        apps = get_all_applications_data()
        if apps:
            df_apps = pd.DataFrame(apps)
            st.dataframe(df_apps[["user_id", "job_id", "score", "status", "created_at"]])
            app_id = st.selectbox("Select application to view", [a["_id"] for a in apps], format_func=lambda x: f"App {x}")
            selected = next(a for a in apps if a["_id"] == app_id)
            with st.expander("🔍 Analysis Details"):
                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**Score:** {selected.get('score')}%")
                    st.write(f"**Semantic:** {selected.get('semantic_score')}%")
                    st.write(f"**Keyword:** {selected.get('keyword_score')}%")
                    st.write(f"**ATS:** {selected.get('ats_score')}%")
                with col2:
                    st.write(f"**Matched:** {selected.get('matched_keywords')}")
                    st.write(f"**Missing:** {selected.get('missing_keywords')}")
                    st.write(f"**Feedback:** {selected.get('feedback')}")
        else:
            st.info("No applications yet.")

    # Tab 4: Job Templates
    with tabs[3]:
        st.subheader("📋 Job Description Templates")
        action = st.radio("Action", ["➕ Add New", "✏️ Edit/Delete"])
        if action == "➕ Add New":
            title = st.text_input("Title")
            desc = st.text_area("Description")
            skills = st.text_input("Required Skills")
            exp = st.text_input("Experience Required")
            if st.button("➕ Add Template"):
                save_job_template(title, desc, skills, exp)
                st.success("Template added")
        else:
            templates = get_job_templates()
            if templates:
                selected = st.selectbox("Select template", templates, format_func=lambda x: x["title"])
                title = st.text_input("Title", value=selected["title"])
                desc = st.text_area("Description", value=selected["description"])
                skills = st.text_input("Required Skills", value=selected["required_skills"])
                exp = st.text_input("Experience Required", value=selected["experience_required"])
                col1, col2 = st.columns(2)
                if col1.button("💾 Update", key=f"update_{selected['_id']}"):
                    update_job_template(selected["_id"], title, desc, skills, exp)
                    st.success("Updated")
                if col2.button("🗑 Delete", key=f"delete_{selected['_id']}"):
                    delete_job_template(selected["_id"])
                    st.success("Deleted")
                    st.rerun()
            else:
                st.info("No templates available.")

    # Tab 5: AI Controls
    with tabs[4]:
        st.subheader("⚙️ AI Model Controls")
        settings = get_settings()
        weights = settings.get("scoring_weights", {"semantic": 0.4, "keyword": 0.3, "ats": 0.3})
        w1 = st.slider("Semantic weight", 0.0, 1.0, weights["semantic"], 0.01)
        w2 = st.slider("Keyword weight", 0.0, 1.0, weights["keyword"], 0.01)
        w3 = st.slider("ATS weight", 0.0, 1.0, weights["ats"], 0.01)
        new_weights = {"semantic": w1, "keyword": w2, "ats": w3}
        kw_str = ", ".join(settings.get("keyword_list", []))
        new_kw = st.text_area("Custom Keyword List (comma separated)", kw_str)
        if st.button("💾 Save Settings"):
            keyword_list = [k.strip() for k in new_kw.split(",") if k.strip()]
            update_settings(new_weights, keyword_list)
            st.success("Settings saved")

    # Tab 6: Reports
    with tabs[5]:
        st.subheader("📊 Reports & Analytics")
        pivot = skill_demand_trends()
        if not pivot.empty:
            st.write("**Skill Demand Trends**")
            st.line_chart(pivot)
        missing = most_missing_skills()
        if missing:
            st.write("**Top Missing Skills**")
            df_missing = pd.DataFrame(missing)
            st.bar_chart(df_missing.set_index("_id"))
        if st.button("📥 Export All Applications"):
            apps = get_all_applications_data()
            df = pd.DataFrame(apps)
            csv = df.to_csv(index=False)
            st.download_button("Download CSV", csv, "applications.csv")

    # Tab 7: Feedback
    with tabs[6]:
        st.subheader("💬 User Feedback")
        feedback = get_feedback()
        if feedback:
            df_fb = pd.DataFrame(feedback)
            st.dataframe(df_fb)
        else:
            st.info("No feedback yet.")

    # Tab 8: Content Management
    with tabs[7]:
        st.subheader("📝 Manage Tips")
        category = st.selectbox("Category", ["resume", "interview"])
        tips = get_tips(category)
        st.write("Existing Tips")
        for tip in tips:
            with st.expander(f"💡 {tip['title']}"):
                st.write(tip["content"])
                col1, col2 = st.columns(2)
                if col1.button("✏️ Edit", key=f"edit_{tip['_id']}"):
                    new_title = st.text_input("Title", value=tip["title"], key=f"title_{tip['_id']}")
                    new_content = st.text_area("Content", value=tip["content"], key=f"content_{tip['_id']}")
                    if st.button("💾 Update", key=f"upd_{tip['_id']}"):
                        update_tip(tip["_id"], new_title, new_content)
                        st.success("Updated")
                        st.rerun()
                if col2.button("🗑 Delete", key=f"del_{tip['_id']}"):
                    delete_tip(tip["_id"])
                    st.success("Deleted")
                    st.rerun()
        with st.expander("➕ Add New Tip"):
            new_title = st.text_input("Title", key="new_tip_title")
            new_content = st.text_area("Content", key="new_tip_content")
            if st.button("➕ Add Tip"):
                add_tip(category, new_title, new_content)
                st.success("Added")
                st.rerun()

# ========== CANDIDATE DASHBOARD ==========
def candidate_dashboard():
    st_autorefresh(interval=7000, key="candidate_refresh")
    st.markdown('<h1 style="text-align: center;"><span class="gradient-text">📄 AI Resume Analyzer</span></h1>', unsafe_allow_html=True)

    # Notifications
    st.subheader("🔔 Notifications")
    notifications = get_notifications(st.session_state.user["_id"])
    for n in notifications:
        if not n["is_read"]:
            st.warning(f"🆕 {n['message']}")
            mark_as_read(n["_id"])
        else:
            st.info(n["message"])

    main_tabs = st.tabs(["📂 Resume Analysis", "📝 Resume Builder", "🎯 Job Recommendations", "📅 Interview Scheduler", "📜 History", "✨ Bonus Features"])

    # --- Tab 0: Resume Analysis ---
    with main_tabs[0]:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.subheader("📂 1. Upload Your Resume")
        uploaded_file = st.file_uploader("Choose PDF or DOCX", type=["pdf", "docx"])

        resume_text = None
        fields = None
        result = None

        if uploaded_file is not None:
            if uploaded_file.type == "application/pdf":
                ats_issues = check_ats_formatting(uploaded_file)
                if ats_issues:
                    with st.expander("⚠️ ATS Compatibility Issues", expanded=True):
                        for issue in ats_issues:
                            st.warning(issue)
                else:
                    st.success("✅ PDF appears ATS-friendly!")

            resume_text = parse_resume(uploaded_file)
            fields = extract_all_resume_fields(resume_text)

            st.subheader("🔍 Extracted Information")
            col1, col2 = st.columns(2)
            with col1:
                st.write(f"**📛 Name:** {fields['name']}")
                st.write(f"**📧 Email:** {fields['email']}")
                st.write(f"**📞 Phone:** {fields['phone']}")
            with col2:
                st.write(f"**💼 Experience:** {fields['experience_years']} years")
                st.write(f"**🛠️ Skills:** {', '.join(fields['skills'])}")
                st.write(f"**🎓 Education:** {', '.join(fields['education'])}")

            st.subheader("💼 2. Job Description")
            job_desc = st.text_area("Paste job description here", height=200)

            jobs = get_jobs()
            if jobs:
                selected_job = st.selectbox("Or choose from available jobs", [""] + [j["title"] for j in jobs])
                if selected_job:
                    job = next(j for j in jobs if j["title"] == selected_job)
                    job_desc = job["description"] + " " + job.get("required_skills", "")
                    st.info("✅ Job description filled from selected job.")

            if st.button("🔍 Analyze Resume vs Job"):
                with st.spinner("Analyzing..."):
                    result = analyze_resume_with_job(resume_text, job_desc)
                    if result:
                        save_resume_history(
                            st.session_state.user["_id"],
                            resume_text,
                            fields,
                            result
                        )
                        st.subheader("📊 3. Analysis Results")
                        col1, col2, col3 = st.columns(3)
                        col1.metric("Overall Score", f"{result.get('final_score', 0)}%")
                        col2.metric("Semantic Score", f"{result.get('semantic_score', 0)}%")
                        col3.metric("Keyword Score", f"{result.get('keyword_score', 0)}%")

                        score = result.get('final_score', 0)
                        st.markdown(f"<div class='custom-progress'><div class='custom-progress-fill' style='width: {score}%;'></div></div>", unsafe_allow_html=True)

                        matched = result.get('matched_keywords', [])
                        missing = result.get('missing_keywords', [])
                        show_skill_gap_chart(matched, missing)

                        st.subheader("📝 ATS Feedback")
                        for fb in result.get('ats_feedback', []):
                            st.write(f"- {fb}")

                        st.subheader("✨ 4. AI Suggestions")
                        if st.button("Get AI Suggestions"):
                            with st.spinner("Generating suggestions..."):
                                summary_text = resume_text[:500] + "..." if len(resume_text) > 500 else resume_text
                                improved = rewrite_resume_section(summary_text, "summary", job_desc)
                                st.write("**Improved Summary:**")
                                st.write(improved)
                                st.session_state.improved_summary = improved

                        st.subheader("📥 5. Download Optimized Resume")
                        if st.button("Generate PDF with Optimized Content"):
                            improved = st.session_state.get("improved_summary", "No improvements generated yet.")
                            pdf_bytes = generate_optimized_pdf(resume_text, improved, fields)
                            st.download_button(
                                label="Click to download",
                                data=pdf_bytes,
                                file_name="optimized_resume.pdf",
                                mime="application/pdf"
                            )
                    else:
                        st.error("Analysis failed. Please check your inputs.")
        st.markdown('</div>', unsafe_allow_html=True)

    # --- Tab 1: Resume Builder ---
    with main_tabs[1]:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        build_resume_form()
        st.markdown('</div>', unsafe_allow_html=True)

    # --- Tab 2: Job Recommendations ---
    with main_tabs[2]:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        recommendations = get_job_recommendations(st.session_state.user["_id"])
        show_job_recommendations(recommendations)
        st.markdown('</div>', unsafe_allow_html=True)

    # --- Tab 3: Interview Scheduler ---
    with main_tabs[3]:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.subheader("📅 Schedule an Interview")
        with st.form("interview_scheduler"):
            candidate_email = st.text_input("Candidate Email")
            candidate_name = st.text_input("Candidate Name")
            job_title = st.text_input("Job Title")
            date = st.date_input("Date")
            time_slot = st.time_input("Time")
            if st.form_submit_button("Schedule"):
                schedule_interview(candidate_email, candidate_name, job_title, date, time_slot)
                st.success("Interview scheduled! Notification sent.")
        st.markdown('</div>', unsafe_allow_html=True)

    # --- Tab 4: Resume History ---
    with main_tabs[4]:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        history = get_user_resume_history(st.session_state.user["_id"])
        if history:
            for idx, item in enumerate(history):
                with st.expander(f"📄 Version {idx+1} - {item['created_at']}"):
                    st.write(f"**Score:** {item['analysis_result'].get('final_score', 'N/A')}%")
                    st.write(f"**Skills:** {', '.join(item['structured_data'].get('skills', []))}")
                    feedback_list = item['analysis_result'].get('ats_feedback', [])
                    feedback_text = feedback_list[0] if feedback_list else "No feedback available."
                    if st.button(f"Re-analyze & Download PDF for version {idx+1}", key=f"hist_{item['_id']}"):
                        pdf_bytes = generate_optimized_pdf(
                            item['resume_text'],
                            feedback_text,
                            item['structured_data']
                        )
                        st.download_button(
                            "Click to download",
                            data=pdf_bytes,
                            file_name=f"resume_v{idx+1}.pdf",
                            mime="application/pdf",
                            key=f"download_hist_{item['_id']}"
                        )
        else:
            st.info("No previous resumes found.")
        st.markdown('</div>', unsafe_allow_html=True)

    # --- Tab 5: Bonus Features ---
    with main_tabs[5]:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.subheader("✨ Bonus Features")
        bonus_tabs = st.tabs(["📊 Compare with Multiple Jobs", "💼 Career Suggestions", "❓ Interview Questions", "🔗 LinkedIn Profile", "🎧 Voice Feedback"])

        # Bonus 1
        with bonus_tabs[0]:
            jobs = get_jobs()
            if jobs:
                selected_jobs = st.multiselect("Select jobs to compare", [j["title"] for j in jobs])
                if selected_jobs and 'resume_text' in locals() and resume_text:
                    selected_job_objs = [j for j in jobs if j["title"] in selected_jobs]
                    comparison = compare_multiple_jobs(resume_text, selected_job_objs)
                    st.dataframe(pd.DataFrame(comparison))
                else:
                    st.info("Upload and analyze a resume first in the Analysis tab.")
            else:
                st.info("No jobs available to compare.")

        # Bonus 2
        with bonus_tabs[1]:
            if 'fields' in locals() and fields:
                suggestions = career_suggestions(fields["skills"])
                st.write("Based on your skills, consider these career paths:")
                for s in suggestions:
                    st.write(f"- {s}")
            else:
                st.info("Upload a resume first to get career suggestions.")

        # Bonus 3
        with bonus_tabs[2]:
            if 'job_desc' in locals() and job_desc:
                if st.button("Generate Interview Questions"):
                    questions = generate_interview_questions(job_desc)
                    for q in questions:
                        st.write(f"- {q}")
            else:
                st.info("Enter a job description in the Analysis tab first.")

        # Bonus 4
        with bonus_tabs[3]:
            linkedin_url = st.text_input("Enter your LinkedIn profile URL")
            if st.button("Analyze LinkedIn"):
                profile = analyze_linkedin_profile(linkedin_url)
                if profile:
                    st.write(f"**Name:** {profile['name']}")
                    st.write(f"**Skills:** {', '.join(profile['skills'])}")
                else:
                    st.warning("Could not fetch profile. (Simulation)")

        # Bonus 5
        with bonus_tabs[4]:
            if st.button("Read Feedback Aloud"):
                feedback_text = " ".join(result.get('ats_feedback', [])) if 'result' in locals() and result else "No feedback available."
                audio = text_to_speech(feedback_text)
                st.audio(audio.read(), format="audio/mp3")
                st.success("Voice feedback ready. Press play above.")

        st.markdown('</div>', unsafe_allow_html=True)

    # Feedback form
    st.subheader("📝 Your Feedback")
    feedback_text = st.text_area("Help us improve the system")
    if st.button("Submit Feedback"):
        add_feedback(st.session_state.user["_id"], feedback_text)
        st.success("Thank you for your feedback!")

# ========== AUTHENTICATION UI ==========
if st.session_state.user is None:
    if menu == "👤 Admin Login":
        st.title("Admin Login")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        if st.button("Login Admin"):
            success, user = login_user(email, password)
            if success and user["role"] == "admin":
                st.session_state.user = user
                st.success("Login success")
                st.rerun()
            else:
                st.error(user if isinstance(user, str) else "Invalid credentials")

    elif menu == "👨‍💻 Candidate Login":
        st.title("Candidate Login")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        if st.button("Login Candidate"):
            success, user = login_user(email, password)
            if success and user["role"] == "candidate":
                st.session_state.user = user
                st.success("Login success")
                create_notification(user["_id"], "Welcome back! Check your latest updates.")
                st.rerun()
            else:
                st.error(user if isinstance(user, str) else "Invalid credentials")

    elif menu == "📝 Candidate Signup":
        st.title("Candidate Signup")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        name = st.text_input("Name")
        if st.button("Signup"):
            success, msg = register_user(name, email, password, "candidate")
            if success:
                st.success(msg)
            else:
                st.error(msg)
else:
    if st.session_state.user["role"] == "admin":
        recruiter_dashboard()
    else:
        candidate_dashboard()