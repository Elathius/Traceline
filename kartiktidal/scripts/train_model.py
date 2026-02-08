"""
Train Corrosion Risk Model

This script trains a Machine Learning model to predict new corrosion growth
based on historical data from multiple ILI runs.

Data Flow:
1. Loads 2007, 2015, and 2022 datasets.
2. Creates training pairs:
   - Pair A: Input=2007, Target=2015 (Learns how 2007 features led to 2015 new anomalies)
   - Pair B: Input=2015, Target=2022 (Learns how 2015 features led to 2022 new anomalies)
3. Combines data and trains a Random Forest Regressor.
4. Saves the trained model to 'data/models/corrosion_risk_model.pkl'.
"""

import sys
import pandas as pd
from pathlib import Path
import joblib
from sklearn.ensemble import RandomForestRegressor
from datetime import datetime

# Add project root to path
current_dir = Path(__file__).resolve().parent
project_root = current_dir.parent
sys.path.append(str(project_root))

from api.matching_api import (
    match_girth_welds,
    build_correction_function,
    match_anomalies,
    prepare_segment_features,
)


def load_and_prep_data(filepath):
    """Load and perform basic cleanup on CSV, handling encoding issues."""
    try:
        df = pd.read_csv(filepath, encoding="utf-8")
    except UnicodeDecodeError:
        print(f"  UTF-8 decode failed for {filepath.name}, trying latin1...")
        df = pd.read_csv(filepath, encoding="latin1")

    # Ensure is_anomaly is boolean
    if "is_anomaly" in df.columns:
        df["is_anomaly"] = df["is_anomaly"].fillna(False).astype(bool)

    # Standardize column names
    if "dist_to_upstream_weld_ft" in df.columns:
        df = df.rename(
            columns={"dist_to_upstream_weld_ft": "distance_to_upstream_weld_ft"}
        )

    return df


def generate_training_data(run_a, run_b, date_a_str, date_b_str, segment_len=100):
    """
    Generate X (features from Run A) and y (new count from Run B) for a pair of runs.
    """
    print(f"Processing pair: {date_a_str} -> {date_b_str}")

    # 1. Alignment & Matching
    # Calculate years elapsed
    date_a = datetime.strptime(date_a_str, "%Y-%m-%d")
    date_b = datetime.strptime(date_b_str, "%Y-%m-%d")
    years_elapsed = (date_b - date_a).days / 365.25

    # Match Girth Welds
    calibration = match_girth_welds(run_a, run_b)
    correct_fn = build_correction_function(calibration)
    run_a = run_a.copy()
    run_a["corrected_log_distance_ft"] = run_a["log_distance_ft"].apply(correct_fn)

    # Match Anomalies
    matches = match_anomalies(run_a, run_b, years_elapsed)

    # 2. Extract Features (X) from Run A
    X_df = prepare_segment_features(run_a, segment_len)

    # 3. Extract Target (y) from Run B (New Anomalies)
    new_anomalies = [m["run2_data"] for m in matches if m["match_status"] == "NEW"]
    new_df = pd.DataFrame(new_anomalies)

    if new_df.empty:
        print("  No new anomalies found in this pair.")
        # Create empty target with segments matching X
        y_df = pd.DataFrame({"segment_id": X_df["segment_id"], "new_count": 0})
    else:
        new_df["segment_id"] = (new_df["log_distance_ft"] // segment_len).astype(int)
        y_counts = new_df.groupby("segment_id").size().rename("new_count").reset_index()
        # Merge to ensure alignment with X segments
        y_df = (
            X_df[["segment_id"]].merge(y_counts, on="segment_id", how="left").fillna(0)
        )

    # Merge X and y for this pair
    combined = X_df.merge(y_df, on="segment_id")

    # Drop ID and Count for return
    X = combined.drop(columns=["segment_id", "new_count"])
    y = combined["new_count"]

    return X, y


def train_model():
    data_dir = project_root / "data"

    # Define file paths
    # Using 'cleaned' files which have standardized columns (mostly)
    path_2007 = data_dir / "2007_cleaned.csv"
    path_2015 = data_dir / "2015_cleaned.csv"
    path_2022 = data_dir / "2022_cleaned.csv"

    # Dates
    date_2007 = "2007-06-19"
    date_2015 = "2015-05-06"
    date_2022 = "2022-02-23"

    print("Loading datasets...")
    df_2007 = load_and_prep_data(path_2007)
    df_2015 = load_and_prep_data(path_2015)
    df_2022 = load_and_prep_data(path_2022)

    all_X = []
    all_y = []

    # --- Pair 1: 2007 -> 2015 ---
    X1, y1 = generate_training_data(df_2007, df_2015, date_2007, date_2015)
    all_X.append(X1)
    all_y.append(y1)

    # --- Pair 2: 2015 -> 2022 ---
    X2, y2 = generate_training_data(df_2015, df_2022, date_2015, date_2022)
    all_X.append(X2)
    all_y.append(y2)

    # Combine Data
    X_train = pd.concat(all_X, ignore_index=True)
    y_train = pd.concat(all_y, ignore_index=True)

    print(f"Training on {len(X_train)} segments from 2 run pairs...")

    # Train Model
    model = RandomForestRegressor(n_estimators=200, random_state=42, max_depth=10)
    model.fit(X_train, y_train)

    # Save Model
    models_dir = data_dir / "models"
    models_dir.mkdir(exist_ok=True)
    model_path = models_dir / "corrosion_risk_model.pkl"
    joblib.dump(model, model_path)

    print(f"Model saved to {model_path}")
    print("Top Feature Importances:")
    importances = model.feature_importances_
    features = X_train.columns
    for f, i in sorted(zip(features, importances), key=lambda x: x[1], reverse=True):
        print(f"  {f}: {i:.4f}")


if __name__ == "__main__":
    train_model()
