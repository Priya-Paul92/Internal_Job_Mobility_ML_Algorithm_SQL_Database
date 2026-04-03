import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import mean_absolute_error, r2_score
import xgboost as xgb
import pickle
import os
from dotenv import load_dotenv
from db_connection import get_connection
from ml_engine import match_employee_to_jobs, save_match_results

load_dotenv()

# ============================================================
# 1. GENERATE TRAINING DATA
# ============================================================
def generate_training_data():
    """
    Fetch all eligible employees, run ML engine on each,
    and collect match results as training data.
    """
    print("📦 Generating training data...")

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # Get all eligible employees (2+ years)
    cursor.execute("""
        SELECT employee_id, name FROM employees
        WHERE is_eligible = TRUE AND is_hr = FALSE
    """)
    employees = cursor.fetchall()
    cursor.close()
    conn.close()

    print(f"✅ Found {len(employees)} eligible employees")

    all_matches = []

    for emp in employees:
        matches = match_employee_to_jobs(emp["employee_id"])
        save_match_results(emp["employee_id"], matches)

        for match in matches:
            all_matches.append({
                "employee_id":             emp["employee_id"],
                "job_id":                  match["job_id"],
                "skill_match_score":       match["skill_match_score"],
                "experience_match_score":  match["experience_match_score"],
                "performance_match_score": match["performance_match_score"],
                "growth_potential_score":  match["growth_potential_score"],
                "match_score":             match["match_score"],
            })

    df = pd.DataFrame(all_matches)
    print(f"✅ Training data generated: {len(df)} records")
    return df


# ============================================================
# 2. TRAIN XGBOOST MODEL
# ============================================================
def train_model(df):
    """Train XGBoost model to predict match scores."""
    print("\n🤖 Training XGBoost model...")

    # Features and target
    feature_cols = [
        "skill_match_score",
        "experience_match_score",
        "performance_match_score",
        "growth_potential_score"
    ]

    X = df[feature_cols]
    y = df["match_score"]

    # Train/test split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    # Scale features
    scaler = MinMaxScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled  = scaler.transform(X_test)

    # Train XGBoost
    model = xgb.XGBRegressor(
        n_estimators=100,
        max_depth=4,
        learning_rate=0.1,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
        verbosity=0
    )
    model.fit(X_train_scaled, y_train)

    # Evaluate
    y_pred = model.predict(X_test_scaled)
    mae = mean_absolute_error(y_test, y_pred)
    r2  = r2_score(y_test, y_pred)

    print(f"✅ Model trained successfully!")
    print(f"   MAE (Mean Absolute Error): {mae:.4f}")
    print(f"   R² Score:                  {r2:.4f}")

    return model, scaler


# ============================================================
# 3. SAVE MODEL AND SCALER
# ============================================================
def save_model(model, scaler):
    """Save trained model and scaler to disk."""
    print("\n💾 Saving model...")

    with open("model.pkl", "wb") as f:
        pickle.dump(model, f)

    with open("scaler.pkl", "wb") as f:
        pickle.dump(scaler, f)

    print("✅ model.pkl saved!")
    print("✅ scaler.pkl saved!")


# ============================================================
# 4. LOAD MODEL
# ============================================================
def load_model():
    """Load trained model and scaler from disk."""
    if not os.path.exists("model.pkl") or not os.path.exists("scaler.pkl"):
        print("⚠️  No trained model found. Please run train_model.py first.")
        return None, None

    with open("model.pkl", "rb") as f:
        model = pickle.load(f)

    with open("scaler.pkl", "rb") as f:
        scaler = pickle.load(f)

    return model, scaler


# ============================================================
# 5. PREDICT MATCH SCORE USING TRAINED MODEL
# ============================================================
def predict_match_score(skill_score, experience_score, performance_score, growth_score):
    """
    Use trained model to predict match score.
    Falls back to weighted average if model not found.
    """
    model, scaler = load_model()

    if model is None:
        # Fallback to weighted average
        return round(
            skill_score * 0.40 +
            experience_score * 0.25 +
            performance_score * 0.20 +
            growth_score * 0.15, 2
        )

    features = np.array([[skill_score, experience_score, performance_score, growth_score]])
    features_scaled = scaler.transform(features)
    prediction = model.predict(features_scaled)[0]
    return round(float(prediction), 2)


# ============================================================
# MAIN — RUN TRAINING PIPELINE
# ============================================================
if __name__ == "__main__":
    print("="*55)
    print("🚀 INTERNAL MOBILITY MATCHER — MODEL TRAINING")
    print("="*55)

    # Step 1: Generate training data
    df = generate_training_data()

    if df.empty:
        print("❌ No training data found. Make sure employees and jobs exist.")
    else:
        # Step 2: Train model
        model, scaler = train_model(df)

        # Step 3: Save model
        save_model(model, scaler)

        print("\n" + "="*55)
        print("🎉 TRAINING COMPLETE!")
        print("="*55)
        print("Files saved:")
        print("  ✅ model.pkl   — trained XGBoost model")
        print("  ✅ scaler.pkl  — feature scaler")
        print("\nYou can now run the app:")
        print("  streamlit run app.py")
