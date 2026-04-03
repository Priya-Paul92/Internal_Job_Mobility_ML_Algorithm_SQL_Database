import pandas as pd
import numpy as np
from sklearn.preprocessing import MinMaxScaler
from db_connection import get_connection
import os
from dotenv import load_dotenv

load_dotenv()

# ============================================================
# WEIGHTS FOR MATCH SCORE CALCULATION
# ============================================================
WEIGHTS = {
    "skill_match":       0.40,   # 40% — most important
    "experience_match":  0.25,   # 25%
    "performance_match": 0.20,   # 20%
    "growth_potential":  0.15,   # 15%
}


# ============================================================
# 1. FETCH EMPLOYEE DATA
# ============================================================
def get_employee_data(employee_id):
    """Fetch full employee profile including skills."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # Get employee profile
    cursor.execute("""
        SELECT e.*, 
               GROUP_CONCAT(s.skill_name) as skill_names,
               GROUP_CONCAT(es.proficiency_level) as proficiency_levels,
               GROUP_CONCAT(es.years_experience) as years_experiences
        FROM employees e
        LEFT JOIN employee_skills es ON e.employee_id = es.employee_id
        LEFT JOIN skills s ON es.skill_id = s.skill_id
        WHERE e.employee_id = %s
        GROUP BY e.employee_id
    """, (employee_id,))

    employee = cursor.fetchone()
    cursor.close()
    conn.close()

    if not employee:
        return None

    # Parse skills into a dictionary {skill_name: proficiency_level}
    employee["skills"] = {}
    if employee["skill_names"]:
        skill_names = employee["skill_names"].split(",")
        proficiencies = list(map(int, employee["proficiency_levels"].split(",")))
        for skill, prof in zip(skill_names, proficiencies):
            employee["skills"][skill.strip()] = prof

    return employee


# ============================================================
# 2. FETCH ALL ACTIVE JOB POSTINGS
# ============================================================
def get_all_jobs():
    """Fetch all active job postings with required skills."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT j.*,
               GROUP_CONCAT(s.skill_name) as required_skill_names,
               GROUP_CONCAT(jrs.importance) as importances,
               GROUP_CONCAT(jrs.min_proficiency) as min_proficiencies
        FROM job_postings j
        LEFT JOIN job_required_skills jrs ON j.job_id = jrs.job_id
        LEFT JOIN skills s ON jrs.skill_id = s.skill_id
        WHERE j.is_active = TRUE
        GROUP BY j.job_id
    """)

    jobs = cursor.fetchall()
    cursor.close()
    conn.close()

    # Parse required skills
    for job in jobs:
        job["required_skills"] = {}
        if job["required_skill_names"]:
            skill_names = job["required_skill_names"].split(",")
            importances = list(map(int, job["importances"].split(",")))
            min_profs = list(map(int, job["min_proficiencies"].split(",")))
            for skill, imp, min_prof in zip(skill_names, importances, min_profs):
                job["required_skills"][skill.strip()] = {
                    "importance": imp,
                    "min_proficiency": min_prof
                }

    return jobs


# ============================================================
# 3. CALCULATE SKILL MATCH SCORE
# ============================================================
def calculate_skill_match(employee_skills, required_skills):
    """
    Calculate skill match score between employee and job.
    Takes into account skill importance and proficiency level.
    Returns a score between 0 and 100.
    """
    if not required_skills:
        return 100.0

    total_importance = 0
    matched_score = 0

    for skill, details in required_skills.items():
        importance = details["importance"]
        min_prof = details["min_proficiency"]
        total_importance += importance

        if skill in employee_skills:
            emp_prof = employee_skills[skill]
            # Full match if proficiency meets minimum, partial if below
            if emp_prof >= min_prof:
                matched_score += importance
            else:
                # Partial credit based on proficiency ratio
                matched_score += importance * (emp_prof / min_prof)

    if total_importance == 0:
        return 0.0

    return round((matched_score / total_importance) * 100, 2)


# ============================================================
# 4. CALCULATE EXPERIENCE MATCH SCORE
# ============================================================
def calculate_experience_match(employee_years, min_exp, max_exp):
    """
    Calculate experience match score.
    Returns 100 if within range, partial score if outside range.
    """
    if employee_years is None:
        return 0.0

    if min_exp <= employee_years <= max_exp:
        return 100.0
    elif employee_years < min_exp:
        # Below minimum — partial score
        return round((employee_years / min_exp) * 100, 2)
    else:
        # Above maximum — still good but slightly penalized
        return round(max(0, 100 - ((employee_years - max_exp) * 5)), 2)


# ============================================================
# 5. CALCULATE PERFORMANCE MATCH SCORE
# ============================================================
def calculate_performance_match(performance_score):
    """Normalize performance score to 0-100."""
    if performance_score is None:
        return 0.0
    return round(min(float(performance_score), 100.0), 2)


# ============================================================
# 6. CALCULATE GROWTH POTENTIAL SCORE
# ============================================================
def calculate_growth_potential(growth_score):
    """Normalize growth score to 0-100."""
    if growth_score is None:
        return 0.0
    return round(min(float(growth_score), 100.0), 2)


# ============================================================
# 7. CALCULATE OVERALL MATCH SCORE
# ============================================================
def calculate_overall_match(skill_score, experience_score, performance_score, growth_score):
    """
    Weighted average of all 4 scores.
    Returns overall match score between 0 and 100.
    """
    overall = (
        skill_score       * WEIGHTS["skill_match"] +
        experience_score  * WEIGHTS["experience_match"] +
        performance_score * WEIGHTS["performance_match"] +
        growth_score      * WEIGHTS["growth_potential"]
    )
    return round(overall, 2)


# ============================================================
# 8. MATCH EMPLOYEE TO ALL JOBS
# ============================================================
def match_employee_to_jobs(employee_id):
    """
    Main function — matches an employee to all active jobs.
    Returns a sorted list of matches with scores.
    """
    employee = get_employee_data(employee_id)
    if not employee:
        return []

    jobs = get_all_jobs()
    matches = []

    for job in jobs:
        # Calculate individual scores
        skill_score = calculate_skill_match(
            employee["skills"],
            job["required_skills"]
        )

        experience_score = calculate_experience_match(
            float(employee["years_at_company"]),
            int(job["min_experience"]),
            int(job["max_experience"])
        )

        performance_score = calculate_performance_match(
            employee["performance_score"]
        )

        growth_score = calculate_growth_potential(
            employee["growth_score"]
        )

        overall_score = calculate_overall_match(
            skill_score, experience_score,
            performance_score, growth_score
        )

        matches.append({
            "job_id":                job["job_id"],
            "job_title":             job["job_title"],
            "department":            job["department"],
            "location":              job["location"],
            "job_level":             job["job_level"],
            "job_description":       job["job_description"],
            "min_experience":        job["min_experience"],
            "max_experience":        job["max_experience"],
            "application_deadline":  job["application_deadline"],
            "match_score":           overall_score,
            "skill_match_score":     skill_score,
            "experience_match_score": experience_score,
            "performance_match_score": performance_score,
            "growth_potential_score": growth_score,
        })

    # Sort by match score descending
    matches.sort(key=lambda x: x["match_score"], reverse=True)
    return matches


# ============================================================
# 9. SAVE MATCH RESULTS TO DATABASE
# ============================================================
def save_match_results(employee_id, matches):
    """Save top match results to the match_results table."""
    conn = get_connection()
    cursor = conn.cursor()

    # Clear old matches for this employee
    cursor.execute("DELETE FROM match_results WHERE employee_id = %s", (employee_id,))

    # Save top 10 matches
    for match in matches[:10]:
        cursor.execute("""
            INSERT INTO match_results
            (job_id, employee_id, match_score, skill_match_score,
             experience_match_score, performance_match_score,
             growth_potential_score, notification_sent)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            match["job_id"],
            employee_id,
            match["match_score"],
            match["skill_match_score"],
            match["experience_match_score"],
            match["performance_match_score"],
            match["growth_potential_score"],
            False
        ))

    conn.commit()
    cursor.close()
    conn.close()


# ============================================================
# 10. GET MATCH CATEGORY
# ============================================================
def get_match_category(score):
    """Categorize match score into Excellent, Good, or Potential."""
    if score >= 85:
        return "🌟 Excellent Match"
    elif score >= 70:
        return "✨ Good Match"
    elif score >= 60:
        return "🔆 Potential Match"
    else:
        return "Below Threshold"


# ============================================================
# TEST THE ENGINE
# ============================================================
if __name__ == "__main__":
    print("🔍 Testing ML Engine...\n")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT employee_id, name FROM employees WHERE is_hr = FALSE LIMIT 1")
    emp = cursor.fetchone()
    cursor.close()
    conn.close()

    if emp:
        emp_id, emp_name = emp
        print(f"Testing with employee: {emp_name} (ID: {emp_id})\n")

        matches = match_employee_to_jobs(emp_id)
        save_match_results(emp_id, matches)

        print(f"{'Job Title':<30} {'Dept':<15} {'Match':>8} {'Skills':>8} {'Exp':>8}")
        print("-" * 75)
        for m in matches[:5]:
            print(f"{m['job_title']:<30} {m['department']:<15} {m['match_score']:>7}% {m['skill_match_score']:>7}% {m['experience_match_score']:>7}%")

        print(f"\n✅ Top match: {matches[0]['job_title']} — {matches[0]['match_score']}%")
    else:
        print("❌ No employees found in database.")
