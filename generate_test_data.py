import mysql.connector
import random
from faker import Faker
from datetime import datetime, timedelta
import hashlib
import os
from dotenv import load_dotenv

load_dotenv()

fake = Faker()

# ============================================================
# DB CONNECTION
# ============================================================
conn = mysql.connector.connect(
    host=os.getenv("DB_HOST", "localhost"),
    user=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    database=os.getenv("DB_NAME", "internal_mobility_db")
)
cursor = conn.cursor()

print("✅ Connected to database!")

# ============================================================
# MASTER DATA
# ============================================================
skills = [
    "Python", "SQL", "Machine Learning", "Deep Learning", "Excel", "Power BI",
    "Project Management", "Communication", "Leadership", "AWS", "Azure",
    "Docker", "Kubernetes", "Java", "C++", "Data Analysis", "Tableau",
    "Agile", "Scrum", "Cloud Computing", "React", "Node.js", "TensorFlow",
    "NLP", "Data Engineering", "Statistics", "R", "Spark", "Hadoop", "Git"
]

departments = ["IT", "Engineering", "Finance", "Sales", "HR", "Operations", "Marketing"]

locations = ["New York", "San Francisco", "Chicago", "London", "Hyderabad",
             "Delhi", "Bangalore", "Dubai", "Singapore", "Toronto"]

job_levels = ["Junior", "Mid-Level", "Senior", "Lead", "L3", "L4", "L5"]

# ============================================================
# 1. INSERT SKILLS MASTER
# ============================================================
print("\n📌 Inserting skills...")
for skill in skills:
    try:
        cursor.execute("""
            INSERT IGNORE INTO skills (skill_name, skill_category)
            VALUES (%s, %s)
        """, (skill, "Technical" if skill in ["Python","SQL","Machine Learning","Deep Learning","AWS","Azure","Docker","Kubernetes","Java","C++","TensorFlow","NLP","Spark","Hadoop","Git","React","Node.js","R"] else "Soft/Business"))
    except:
        pass

conn.commit()
print(f"✅ {len(skills)} skills inserted!")

# Fetch skill IDs
cursor.execute("SELECT skill_id, skill_name FROM skills")
skill_map = {row[1]: row[0] for row in cursor.fetchall()}

# ============================================================
# 2. INSERT HR ADMIN USER
# ============================================================
print("\n📌 Inserting HR admin user...")
hr_password = hashlib.sha256("admin123".encode()).hexdigest()
try:
    cursor.execute("""
        INSERT IGNORE INTO employees
        (name, email, password_hash, department, current_role, job_level,
         location, date_joined, years_at_company, performance_score, growth_score,
         is_eligible, is_hr)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        "Admin HR", "hr@company.com", hr_password,
        "HR", "HR Manager", "Senior",
        "New York", "2020-01-01", 5.0,
        90.0, 88.0, True, True
    ))
    conn.commit()
    print("✅ HR admin inserted! Email: hr@company.com | Password: admin123")
except Exception as e:
    print(f"HR admin may already exist: {e}")

# ============================================================
# 3. INSERT EMPLOYEES
# ============================================================
print("\n📌 Inserting employees...")

roles_by_dept = {
    "IT": ["Software Engineer", "ML Engineer", "Data Scientist", "DevOps Engineer", "Backend Developer"],
    "Engineering": ["ML Engineer", "Data Engineer", "Database Admin", "Cloud Engineer", "System Architect"],
    "Finance": ["Finance Analyst", "Finance Manager", "Accountant", "Risk Analyst", "Investment Analyst"],
    "Sales": ["Sales Executive", "Sales Manager", "Business Development", "Account Manager"],
    "HR": ["HR Executive", "Recruiter", "HR Business Partner", "Talent Acquisition"],
    "Operations": ["Operations Manager", "Process Analyst", "Supply Chain Analyst"],
    "Marketing": ["Marketing Manager", "Digital Marketer", "Content Strategist", "SEO Analyst"]
}

employee_ids = []
employees_data = []

for i in range(50):
    dept = random.choice(departments)
    role = random.choice(roles_by_dept[dept])
    level = random.choice(job_levels)
    location = random.choice(locations)
    years = round(random.uniform(0.5, 8.0), 1)
    join_date = datetime.now() - timedelta(days=int(years * 365))
    performance = round(random.uniform(50, 100), 1)
    growth = round(random.uniform(40, 100), 1)
    is_eligible = years >= 2.0
    name = fake.name()
    email = fake.unique.email()
    password = hashlib.sha256("password123".encode()).hexdigest()

    cursor.execute("""
        INSERT INTO employees
        (name, email, password_hash, department, current_role, job_level,
         location, date_joined, years_at_company, performance_score,
         growth_score, is_eligible, is_hr)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        name, email, password, dept, role, level,
        location, join_date.strftime('%Y-%m-%d'), years,
        performance, growth, is_eligible, False
    ))
    emp_id = cursor.lastrowid
    employee_ids.append(emp_id)
    employees_data.append({
        "id": emp_id, "dept": dept, "role": role,
        "level": level, "years": years
    })

conn.commit()
print(f"✅ 50 employees inserted!")

# ============================================================
# 4. INSERT EMPLOYEE SKILLS
# ============================================================
print("\n📌 Inserting employee skills...")

skill_list = list(skill_map.keys())

for emp in employees_data:
    num_skills = random.randint(4, 10)
    chosen_skills = random.sample(skill_list, num_skills)
    for skill_name in chosen_skills:
        skill_id = skill_map[skill_name]
        proficiency = random.randint(1, 5)
        years_exp = round(random.uniform(0.5, emp["years"]), 1)
        try:
            cursor.execute("""
                INSERT IGNORE INTO employee_skills
                (employee_id, skill_id, proficiency_level, years_experience)
                VALUES (%s, %s, %s, %s)
            """, (emp["id"], skill_id, proficiency, years_exp))
        except:
            pass

conn.commit()
print("✅ Employee skills inserted!")

# ============================================================
# 5. INSERT JOB POSTINGS
# ============================================================
print("\n📌 Inserting job postings...")

job_titles = [
    "Senior Data Scientist", "ML Engineer", "Finance Manager",
    "ML Engineer", "Database Admin", "ML DevOps", "Java Developer",
    "Senior Data Analyst", "Data Engineer", "Cloud Architect",
    "Python Developer", "NLP Engineer", "Business Analyst",
    "HR Business Partner", "Marketing Manager", "Sales Lead",
    "Operations Analyst", "React Developer", "DevOps Engineer",
    "AI Research Scientist"
]

# Get HR admin ID
cursor.execute("SELECT employee_id FROM employees WHERE is_hr = TRUE LIMIT 1")
hr_row = cursor.fetchone()
hr_id = hr_row[0] if hr_row else employee_ids[0]

job_ids = []
for title in job_titles:
    dept = random.choice(departments)
    location = random.choice(locations)
    level = random.choice(job_levels)
    min_exp = random.randint(1, 4)
    max_exp = min_exp + random.randint(2, 6)
    deadline = (datetime.now() + timedelta(days=random.randint(30, 90))).strftime('%Y-%m-%d')

    cursor.execute("""
        INSERT INTO job_postings
        (job_title, department, location, job_level, min_experience,
         max_experience, job_description, key_responsibilities,
         application_deadline, posted_by, is_active)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        title, dept, location, level, min_exp, max_exp,
        fake.paragraph(nb_sentences=4),
        fake.paragraph(nb_sentences=3),
        deadline, hr_id, True
    ))
    job_ids.append(cursor.lastrowid)

conn.commit()
print(f"✅ {len(job_titles)} job postings inserted!")

# ============================================================
# 6. INSERT JOB REQUIRED SKILLS
# ============================================================
print("\n📌 Inserting job required skills...")

for job_id in job_ids:
    num_skills = random.randint(3, 6)
    chosen_skills = random.sample(skill_list, num_skills)
    for skill_name in chosen_skills:
        skill_id = skill_map[skill_name]
        importance = random.randint(2, 5)
        min_prof = random.randint(2, 4)
        try:
            cursor.execute("""
                INSERT INTO job_required_skills
                (job_id, skill_id, importance, min_proficiency)
                VALUES (%s, %s, %s, %s)
            """, (job_id, skill_id, importance, min_prof))
        except:
            pass

conn.commit()
print("✅ Job required skills inserted!")

# ============================================================
# 7. INSERT CAREER INTERESTS
# ============================================================
print("\n📌 Inserting career interests...")

for emp in employees_data:
    if random.random() < 0.6:  # 60% of employees have career interests
        cursor.execute("""
            INSERT INTO career_interests
            (employee_id, interested_department, interested_role,
             target_timeline, willing_to_relocate)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            emp["id"],
            random.choice(departments),
            random.choice(["Manager", "Senior Analyst", "Lead", "Engineer"]),
            random.choice(["6 months", "1 year", "2 years"]),
            random.choice([True, False])
        ))

conn.commit()
print("✅ Career interests inserted!")

# ============================================================
# SUMMARY
# ============================================================
print("\n" + "="*50)
print("🎉 TEST DATA GENERATION COMPLETE!")
print("="*50)

cursor.execute("SELECT COUNT(*) FROM employees")
print(f"👥 Employees:        {cursor.fetchone()[0]}")

cursor.execute("SELECT COUNT(*) FROM skills")
print(f"🛠  Skills:           {cursor.fetchone()[0]}")

cursor.execute("SELECT COUNT(*) FROM employee_skills")
print(f"📊 Employee Skills:  {cursor.fetchone()[0]}")

cursor.execute("SELECT COUNT(*) FROM job_postings")
print(f"💼 Job Postings:     {cursor.fetchone()[0]}")

cursor.execute("SELECT COUNT(*) FROM job_required_skills")
print(f"📋 Job Skills:       {cursor.fetchone()[0]}")

cursor.execute("SELECT COUNT(*) FROM career_interests")
print(f"🎯 Career Interests: {cursor.fetchone()[0]}")

print("\n✅ Login credentials for testing:")
print("   HR Admin  → hr@company.com     | password: admin123")
print("   Employees → (any employee email from DB) | password: password123")

cursor.close()
conn.close()
