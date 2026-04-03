import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import hashlib
from datetime import datetime, date
from db_connection import get_connection
from ml_engine import match_employee_to_jobs, save_match_results, get_match_category
from train_model import predict_match_score

# ============================================================
# PAGE CONFIG
# ============================================================
st.set_page_config(
    page_title="Internal Mobility Matcher",
    page_icon="🎯",
    layout="wide"
)

# ============================================================
# CUSTOM CSS
# ============================================================
st.markdown("""
<style>
    .main { background-color: #f0f2f6; }
    .metric-card {
        background: white;
        padding: 20px;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        text-align: center;
    }
    .match-card {
        background: white;
        padding: 20px;
        border-radius: 10px;
        border-left: 5px solid #1f77b4;
        margin-bottom: 15px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .score-badge {
        font-size: 2em;
        font-weight: bold;
        color: #1f77b4;
    }
    footer { text-align: center; color: #888; padding: 20px; }
</style>
""", unsafe_allow_html=True)

# ============================================================
# HELPER FUNCTIONS
# ============================================================
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def get_employee_by_email(email):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM employees WHERE email = %s", (email,))
    emp = cursor.fetchone()
    cursor.close()
    conn.close()
    return emp

def verify_login(email, password):
    emp = get_employee_by_email(email)
    if emp and emp["password_hash"] == hash_password(password):
        return emp
    return None

def get_all_employees():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM employees ORDER BY name")
    employees = cursor.fetchall()
    cursor.close()
    conn.close()
    return employees

def get_all_jobs():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM job_postings WHERE is_active = TRUE ORDER BY created_at DESC")
    jobs = cursor.fetchall()
    cursor.close()
    conn.close()
    return jobs

def get_match_results():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT mr.*, e.name as employee_name, e.current_role,
               j.job_title as matched_position, j.department
        FROM match_results mr
        JOIN employees e ON mr.employee_id = e.employee_id
        JOIN job_postings j ON mr.job_id = j.job_id
        ORDER BY mr.match_score DESC
    """)
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return results

def get_skills_for_employee(employee_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT s.skill_name, es.proficiency_level, es.years_experience
        FROM employee_skills es
        JOIN skills s ON es.skill_id = s.skill_id
        WHERE es.employee_id = %s
        ORDER BY es.proficiency_level DESC
    """, (employee_id,))
    skills = cursor.fetchall()
    cursor.close()
    conn.close()
    return skills

def get_all_skills():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM skills ORDER BY skill_name")
    skills = cursor.fetchall()
    cursor.close()
    conn.close()
    return skills

# ============================================================
# SESSION STATE INIT
# ============================================================
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "employee" not in st.session_state:
    st.session_state.employee = None
if "page" not in st.session_state:
    st.session_state.page = "Dashboard"

# ============================================================
# LOGIN PAGE
# ============================================================
def login_page():
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("<h1 style='text-align:center'>🎯 Internal Mobility Matcher</h1>", unsafe_allow_html=True)
        st.markdown("<h4 style='text-align:center; color:#666'>Powered by AI</h4>", unsafe_allow_html=True)
        st.markdown("---")

        with st.form("login_form"):
            st.subheader("Login")
            email    = st.text_input("📧 Email", placeholder="Enter your company email")
            password = st.text_input("🔒 Password", type="password", placeholder="Enter your password")
            submit   = st.form_submit_button("Login", use_container_width=True)

            if submit:
                if email and password:
                    emp = verify_login(email, password)
                    if emp:
                        st.session_state.logged_in = True
                        st.session_state.employee  = emp
                        st.success(f"Welcome, {emp['name']}!")
                        st.rerun()
                    else:
                        st.error("❌ Invalid email or password.")
                else:
                    st.warning("Please enter email and password.")

        st.markdown("---")
        st.markdown("<p style='text-align:center; color:#888'>© 2024 Internal Mobility Matcher | Powered by AI</p>", unsafe_allow_html=True)

# ============================================================
# SIDEBAR
# ============================================================
def sidebar():
    with st.sidebar:
        st.markdown("## 🎯 Internal Mobility Matcher")
        emp = st.session_state.employee

        st.success(f"Welcome, {emp['name']}!")

        # Navigation options based on role
        if emp["is_hr"]:
            pages = ["Dashboard", "Find Opportunities", "Post Job", "My Matches", "Skills Profile", "Analytics", "Admin Panel"]
        else:
            pages = ["Dashboard", "Find Opportunities", "Post Job", "My Matches", "Skills Profile", "Analytics"]

        st.markdown("**Navigate to:**")
        selected = st.selectbox("", pages, index=pages.index(st.session_state.page) if st.session_state.page in pages else 0)
        st.session_state.page = selected

        if st.button("Logout", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.employee  = None
            st.session_state.page      = "Dashboard"
            st.rerun()

# ============================================================
# PAGE: DASHBOARD
# ============================================================
def dashboard_page():
    st.markdown("## 📊 Dashboard")

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # Metrics
    cursor.execute("SELECT COUNT(*) as cnt FROM job_postings WHERE is_active = TRUE")
    open_positions = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(DISTINCT job_id) as cnt FROM match_results WHERE match_score >= 70")
    quality_matches = cursor.fetchone()["cnt"]

    cursor.execute("SELECT AVG(match_score) as avg FROM match_results")
    avg_score_row = cursor.fetchone()
    avg_score = round(avg_score_row["avg"], 1) if avg_score_row["avg"] else 0

    cursor.execute("SELECT COUNT(*) as cnt FROM match_results WHERE employee_applied = TRUE")
    successful = cursor.fetchone()["cnt"]

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Open Positions", open_positions, "+3 this week")
    with col2:
        st.metric("Quality Matches", quality_matches, "+12%")
    with col3:
        st.metric("Avg Match Score", f"{avg_score}%", "+5.2%")
    with col4:
        st.metric("Successful Placements", successful, "+2 this month")

    st.markdown("---")

    # Charts
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### 📈 Match Score Distribution")
        cursor.execute("""
            SELECT
                CASE
                    WHEN match_score >= 85 THEN '85-100%'
                    WHEN match_score >= 80 THEN '80-90%'
                    WHEN match_score >= 70 THEN '70-80%'
                    WHEN match_score >= 60 THEN '60-70%'
                    ELSE 'Below 60%'
                END as score_range,
                COUNT(*) as count
            FROM match_results
            GROUP BY score_range
            ORDER BY score_range DESC
        """)
        dist_data = cursor.fetchall()
        if dist_data:
            df_dist = pd.DataFrame(dist_data)
            fig = px.bar(df_dist, x="score_range", y="count",
                        color="count", color_continuous_scale="Viridis")
            fig.update_layout(showlegend=False, height=300)
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown("### 🏢 Jobs by Department")
        cursor.execute("""
            SELECT department, COUNT(*) as count
            FROM job_postings WHERE is_active = TRUE
            GROUP BY department
        """)
        dept_data = cursor.fetchall()
        if dept_data:
            df_dept = pd.DataFrame(dept_data)
            fig = px.pie(df_dept, values="count", names="department",
                        color_discrete_sequence=px.colors.qualitative.Set1)
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)

    # Recent Top Matches
    st.markdown("### 🎯 Recent Top Matches")
    results = get_match_results()
    if results:
        df_results = pd.DataFrame(results[:10])
        display_cols = ["employee_name", "current_role", "matched_position", "department", "match_score", "match_date"]
        available = [c for c in display_cols if c in df_results.columns]
        st.dataframe(df_results[available], use_container_width=True, hide_index=True)
    else:
        st.info("No match results yet.")

    cursor.close()
    conn.close()

    st.markdown("<p style='text-align:center; color:#888'>© 2024 Internal Mobility Matcher | Powered by AI</p>", unsafe_allow_html=True)


# ============================================================
# PAGE: FIND OPPORTUNITIES
# ============================================================
def find_opportunities_page():
    st.markdown("## 🔍 Find Your Next Opportunity")

    emp = st.session_state.employee

    # Filters
    col1, col2, col3 = st.columns(3)
    with col1:
        dept_filter = st.selectbox("Department", ["All", "IT", "Engineering", "Finance", "Sales", "HR", "Operations", "Marketing"])
    with col2:
        loc_filter = st.selectbox("Location", ["All", "New York", "San Francisco", "Chicago", "London", "Hyderabad", "Delhi", "Bangalore"])
    with col3:
        min_score = st.slider("Minimum Match Score", 0, 100, 60)

    # Get matches
    with st.spinner("Finding your best matches..."):
        matches = match_employee_to_jobs(emp["employee_id"])
        save_match_results(emp["employee_id"], matches)

    # Apply filters
    filtered = [m for m in matches if m["match_score"] >= min_score]
    if dept_filter != "All":
        filtered = [m for m in filtered if m["department"] == dept_filter]
    if loc_filter != "All":
        filtered = [m for m in filtered if m["location"] == loc_filter]

    st.markdown(f"**{len(filtered)} opportunities found**")
    st.markdown("---")

    if not filtered:
        st.info("No opportunities match your filters. Try adjusting the filters.")
        return

    for match in filtered:
        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown(f"### {match['job_title']}")
            st.markdown(f"**Department:** {match['department']} | **Location:** {match['location']}")
            desc = match.get("job_description", "") or ""
            st.write(desc[:200] + "..." if len(desc) > 200 else desc)

        with col2:
            st.markdown(f"**Match Score**")
            score = match["match_score"]
            color = "#28a745" if score >= 85 else "#ffc107" if score >= 70 else "#17a2b8"
            st.markdown(f"<div style='font-size:2.5em; font-weight:bold; color:{color}'>{score}%</div>", unsafe_allow_html=True)

            if st.button("View Details", key=f"view_{match['job_id']}"):
                st.session_state[f"show_details_{match['job_id']}"] = not st.session_state.get(f"show_details_{match['job_id']}", False)

            with st.expander("Match Breakdown"):
                st.write(f"**Skills:** {match['skill_match_score']}%")
                st.write(f"**Experience:** {match['experience_match_score']}%")
                st.write(f"**Performance:** {match['performance_match_score']}%")
                st.write(f"**Growth:** {match['growth_potential_score']}%")

        # Job details popup
        if st.session_state.get(f"show_details_{match['job_id']}", False):
            with st.expander("📋 Full Job Details", expanded=True):
                col_a, col_b = st.columns(2)
                with col_a:
                    st.write(f"**Job Level:** {match['job_level']}")
                    st.write(f"**Min Experience:** {match['min_experience']} years")
                    st.write(f"**Max Experience:** {match['max_experience']} years")
                with col_b:
                    st.write(f"**Deadline:** {match['application_deadline']}")
                    st.write(f"**Location:** {match['location']}")
                st.write("**Description:**")
                st.write(match.get("job_description", "N/A"))

        st.markdown("---")

    st.markdown("<p style='text-align:center; color:#888'>© 2024 Internal Mobility Matcher | Powered by AI</p>", unsafe_allow_html=True)


# ============================================================
# PAGE: MY MATCHES
# ============================================================
def my_matches_page():
    st.markdown("## 🎯 Your Matched Opportunities")

    emp = st.session_state.employee

    with st.spinner("Loading your matches..."):
        matches = match_employee_to_jobs(emp["employee_id"])

    excellent  = [m for m in matches if m["match_score"] >= 85]
    good       = [m for m in matches if 70 <= m["match_score"] < 85]
    potential  = [m for m in matches if 60 <= m["match_score"] < 70]

    tab1, tab2, tab3 = st.tabs([
        f"🌟 Excellent Matches (85%+) [{len(excellent)}]",
        f"✨ Good Matches (70-85%) [{len(good)}]",
        f"🔆 Potential Matches (60-70%) [{len(potential)}]"
    ])

    def render_matches(match_list):
        if not match_list:
            st.info("No matches in this category at the moment.")
            return
        for m in match_list:
            with st.container():
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"**{emp['name']}**")
                    st.write(f"**Role:** {m['job_title']}")
                    st.write(f"**Department:** {m['department']}")
                with col2:
                    st.markdown(f"**Match Score:** {m['match_score']}%")
                st.markdown("---")

    with tab1:
        render_matches(excellent)
    with tab2:
        render_matches(good)
    with tab3:
        render_matches(potential)

    st.markdown("<p style='text-align:center; color:#888'>© 2024 Internal Mobility Matcher | Powered by AI</p>", unsafe_allow_html=True)


# ============================================================
# PAGE: POST JOB
# ============================================================
def post_job_page():
    st.markdown("## 📝 Post a New Job")

    all_skills = get_all_skills()
    skill_names = [s["skill_name"] for s in all_skills]
    skill_map   = {s["skill_name"]: s["skill_id"] for s in all_skills}

    with st.form("post_job_form"):
        col1, col2 = st.columns(2)
        with col1:
            job_title  = st.text_input("Job Title*")
            department = st.selectbox("Department*", ["IT", "Engineering", "Finance", "Sales", "HR", "Operations", "Marketing"])
            location   = st.selectbox("Location*", ["New York", "San Francisco", "Chicago", "London", "Hyderabad", "Delhi", "Bangalore", "Dubai", "Singapore", "Toronto"])
            job_level  = st.selectbox("Job Level*", ["Junior", "Mid-Level", "Senior", "Lead", "L3", "L4", "L5"])

        with col2:
            min_exp  = st.number_input("Minimum Experience (years)", min_value=0, max_value=20, value=2)
            max_exp  = st.number_input("Maximum Experience (years)", min_value=0, max_value=30, value=5)
            deadline = st.date_input("Application Deadline", value=date.today())

        job_desc      = st.text_area("Job Description*", height=150)
        key_resp      = st.text_area("Key Responsibilities", height=100)

        st.markdown("### Required Skills")
        col_a, col_b, col_c, col_d = st.columns([3, 1, 1, 1])
        with col_a:
            selected_skill = st.selectbox("Skill Name", skill_names)
        with col_b:
            importance = st.selectbox("Importance", [1, 2, 3, 4, 5], index=2)
        with col_c:
            min_prof = st.selectbox("Min Proficiency", [1, 2, 3, 4, 5], index=2)
        with col_d:
            add_skill = st.form_submit_button("Add Skill")

        if "job_skills" not in st.session_state:
            st.session_state.job_skills = []

        if add_skill and selected_skill:
            st.session_state.job_skills.append({
                "skill_name":      selected_skill,
                "skill_id":        skill_map[selected_skill],
                "importance":      importance,
                "min_proficiency": min_prof
            })

        if st.session_state.job_skills:
            st.write("**Added Skills:**")
            for sk in st.session_state.job_skills:
                st.write(f"• {sk['skill_name']} — Importance: {sk['importance']}, Min Proficiency: {sk['min_proficiency']}")

        submit = st.form_submit_button("🚀 Post Job & Find Matches", use_container_width=True)

        if submit:
            if not job_title or not job_desc:
                st.error("Please fill in all required fields marked with *")
            else:
                conn = get_connection()
                cursor = conn.cursor()

                # Insert job posting
                cursor.execute("""
                    INSERT INTO job_postings
                    (job_title, department, location, job_level, min_experience,
                     max_experience, job_description, key_responsibilities,
                     application_deadline, posted_by, is_active)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    job_title, department, location, job_level,
                    min_exp, max_exp, job_desc, key_resp,
                    deadline.strftime('%Y-%m-%d'),
                    st.session_state.employee["employee_id"], True
                ))
                job_id = cursor.lastrowid

                # Insert required skills
                for sk in st.session_state.job_skills:
                    cursor.execute("""
                        INSERT INTO job_required_skills
                        (job_id, skill_id, importance, min_proficiency)
                        VALUES (%s, %s, %s, %s)
                    """, (job_id, sk["skill_id"], sk["importance"], sk["min_proficiency"]))

                conn.commit()
                cursor.close()
                conn.close()

                st.session_state.job_skills = []
                st.success(f"✅ Job '{job_title}' posted successfully! Finding matches...")
                st.balloons()

    st.markdown("<p style='text-align:center; color:#888'>© 2024 Internal Mobility Matcher | Powered by AI</p>", unsafe_allow_html=True)


# ============================================================
# PAGE: SKILLS PROFILE
# ============================================================
def skills_profile_page():
    st.markdown("## 👤 Skills Profile")

    emp    = st.session_state.employee
    skills = get_skills_for_employee(emp["employee_id"])

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### Employee Info")
        st.write(f"**Name:** {emp['name']}")
        st.write(f"**Email:** {emp['email']}")
        st.write(f"**Department:** {emp['department']}")
        st.write(f"**Current Role:** {emp['current_role']}")
        st.write(f"**Job Level:** {emp['job_level']}")
        st.write(f"**Location:** {emp['location']}")
        st.write(f"**Years at Company:** {emp['years_at_company']}")
        eligible = "✅ Eligible" if emp['is_eligible'] else "❌ Not Eligible (< 2 years)"
        st.write(f"**Mobility Eligibility:** {eligible}")

    with col2:
        st.markdown("### Performance")
        fig = go.Figure(go.Indicator(
            mode="gauge+number",
            value=float(emp["performance_score"]),
            title={"text": "Performance Score"},
            gauge={"axis": {"range": [0, 100]},
                   "bar": {"color": "#1f77b4"},
                   "steps": [
                       {"range": [0, 50],   "color": "#ffcccc"},
                       {"range": [50, 75],  "color": "#fff3cd"},
                       {"range": [75, 100], "color": "#d4edda"}
                   ]}
        ))
        fig.update_layout(height=250)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### 🛠 My Skills")
    if skills:
        df_skills = pd.DataFrame(skills)
        fig = px.bar(df_skills, x="skill_name", y="proficiency_level",
                    color="proficiency_level", color_continuous_scale="Blues",
                    labels={"skill_name": "Skill", "proficiency_level": "Proficiency (1-5)"})
        fig.update_layout(height=300, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(df_skills, use_container_width=True, hide_index=True)
    else:
        st.info("No skills found in your profile.")

    st.markdown("<p style='text-align:center; color:#888'>© 2024 Internal Mobility Matcher | Powered by AI</p>", unsafe_allow_html=True)


# ============================================================
# PAGE: ANALYTICS
# ============================================================
def analytics_page():
    st.markdown("## 📊 Analytics")

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### 👥 Employees by Department")
        cursor.execute("SELECT department, COUNT(*) as count FROM employees GROUP BY department")
        data = cursor.fetchall()
        if data:
            df = pd.DataFrame(data)
            fig = px.bar(df, x="department", y="count", color="department",
                        color_discrete_sequence=px.colors.qualitative.Set2)
            fig.update_layout(height=300, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown("### 🎯 Eligibility Status")
        cursor.execute("""
            SELECT
                CASE WHEN is_eligible = 1 THEN 'Eligible (2+ years)'
                     ELSE 'Not Eligible' END as status,
                COUNT(*) as count
            FROM employees GROUP BY is_eligible
        """)
        data = cursor.fetchall()
        if data:
            df = pd.DataFrame(data)
            fig = px.pie(df, values="count", names="status",
                        color_discrete_sequence=["#28a745", "#dc3545"])
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)

    col3, col4 = st.columns(2)

    with col3:
        st.markdown("### 📈 Average Match Score by Department")
        cursor.execute("""
            SELECT j.department, ROUND(AVG(mr.match_score), 1) as avg_score
            FROM match_results mr
            JOIN job_postings j ON mr.job_id = j.job_id
            GROUP BY j.department
            ORDER BY avg_score DESC
        """)
        data = cursor.fetchall()
        if data:
            df = pd.DataFrame(data)
            fig = px.bar(df, x="department", y="avg_score", color="avg_score",
                        color_continuous_scale="RdYlGn", range_color=[0, 100])
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)

    with col4:
        st.markdown("### 🛠 Top Skills in Demand")
        cursor.execute("""
            SELECT s.skill_name, COUNT(*) as demand
            FROM job_required_skills jrs
            JOIN skills s ON jrs.skill_id = s.skill_id
            GROUP BY s.skill_name
            ORDER BY demand DESC
            LIMIT 10
        """)
        data = cursor.fetchall()
        if data:
            df = pd.DataFrame(data)
            fig = px.bar(df, x="demand", y="skill_name", orientation="h",
                        color="demand", color_continuous_scale="Blues")
            fig.update_layout(height=350, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)

    cursor.close()
    conn.close()

    st.markdown("<p style='text-align:center; color:#888'>© 2024 Internal Mobility Matcher | Powered by AI</p>", unsafe_allow_html=True)


# ============================================================
# PAGE: ADMIN PANEL
# ============================================================
def admin_panel_page():
    st.markdown("## ⚙️ Admin Panel")

    if not st.session_state.employee["is_hr"]:
        st.error("❌ Access Denied. HR Admin only.")
        return

    tab1, tab2, tab3 = st.tabs(["👥 Employees", "💼 Job Postings", "📊 Match Results"])

    with tab1:
        st.markdown("### All Employees")
        employees = get_all_employees()
        if employees:
            df = pd.DataFrame(employees)
            display_cols = ["employee_id", "name", "email", "department", "current_role", "years_at_company", "is_eligible", "performance_score"]
            available = [c for c in display_cols if c in df.columns]
            st.dataframe(df[available], use_container_width=True, hide_index=True)

        st.markdown("### Run Matching for All Eligible Employees")
        if st.button("🔄 Run ML Matching for All Employees", use_container_width=True):
            conn = get_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT employee_id, name FROM employees WHERE is_eligible = TRUE AND is_hr = FALSE")
            eligible = cursor.fetchall()
            cursor.close()
            conn.close()

            progress = st.progress(0)
            for i, emp in enumerate(eligible):
                matches = match_employee_to_jobs(emp["employee_id"])
                save_match_results(emp["employee_id"], matches)
                progress.progress((i + 1) / len(eligible))

            st.success(f"✅ Matching complete for {len(eligible)} employees!")

    with tab2:
        st.markdown("### All Job Postings")
        jobs = get_all_jobs()
        if jobs:
            df = pd.DataFrame(jobs)
            display_cols = ["job_id", "job_title", "department", "location", "job_level", "min_experience", "max_experience", "application_deadline", "is_active"]
            available = [c for c in display_cols if c in df.columns]
            st.dataframe(df[available], use_container_width=True, hide_index=True)

            # Deactivate job
            st.markdown("### Deactivate a Job")
            job_ids = [j["job_id"] for j in jobs]
            selected_job = st.selectbox("Select Job ID to deactivate", job_ids)
            if st.button("Deactivate Selected Job"):
                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute("UPDATE job_postings SET is_active = FALSE WHERE job_id = %s", (selected_job,))
                conn.commit()
                cursor.close()
                conn.close()
                st.success(f"✅ Job {selected_job} deactivated!")
                st.rerun()

    with tab3:
        st.markdown("### All Match Results")
        results = get_match_results()
        if results:
            df = pd.DataFrame(results)
            display_cols = ["match_id", "employee_name", "current_role", "matched_position", "department", "match_score", "skill_match_score", "experience_match_score", "match_date"]
            available = [c for c in display_cols if c in df.columns]
            st.dataframe(df[available], use_container_width=True, hide_index=True)
        else:
            st.info("No match results yet.")

    st.markdown("<p style='text-align:center; color:#888'>© 2024 Internal Mobility Matcher | Powered by AI</p>", unsafe_allow_html=True)


# ============================================================
# MAIN APP ROUTER
# ============================================================
def main():
    if not st.session_state.logged_in:
        login_page()
    else:
        sidebar()
        page = st.session_state.page

        if page == "Dashboard":
            dashboard_page()
        elif page == "Find Opportunities":
            find_opportunities_page()
        elif page == "My Matches":
            my_matches_page()
        elif page == "Post Job":
            post_job_page()
        elif page == "Skills Profile":
            skills_profile_page()
        elif page == "Analytics":
            analytics_page()
        elif page == "Admin Panel":
            admin_panel_page()


if __name__ == "__main__":
    main()
