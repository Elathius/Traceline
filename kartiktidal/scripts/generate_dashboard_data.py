"""
Generate Dashboard JSON Data
Transforms matched_anomalies_growth.csv into anomalies.json for frontend visualization.

Usage:
    python scripts/generate_dashboard_data.py

Output:
    - frontend/data/anomalies.json
"""

import pandas as pd
import json
from pathlib import Path
from datetime import datetime

# Paths
DATA_DIR = Path(__file__).parent.parent / "data"
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
INPUT_FILE = DATA_DIR / "matched_anomalies_growth.csv"
OUTPUT_FILE = FRONTEND_DIR / "data" / "anomalies.json"

# Inspection dates
RUN1_DATE = "2015-05-06"
RUN2_DATE = "2022-02-23"
YEARS_ELAPSED = 6.8


def clock_to_degrees(clock_pos):
    """Convert clock position (0-12) to degrees (0-360)."""
    if pd.isna(clock_pos):
        return None
    # 12:00 = 0°, 3:00 = 90°, 6:00 = 180°, 9:00 = 270°
    return (clock_pos % 12) * 30


def get_depth_category(depth):
    """Categorize depth for color coding."""
    if pd.isna(depth):
        return "unknown"
    if depth < 20:
        return "low"
    elif depth < 40:
        return "medium"
    elif depth < 60:
        return "high"
    else:
        return "critical"


def transform_row(row):
    """Transform a CSV row into JSON anomaly object."""

    # Determine primary location (use Run2 if available, else Run1)
    if pd.notna(row.get("run2_log_distance_ft")):
        distance = row["run2_log_distance_ft"]
        clock = row.get("run2_clock_position")
        joint = row.get("run2_joint_number")
    else:
        distance = row.get("run1_corrected_distance_ft") or row.get(
            "run1_log_distance_ft"
        )
        clock = row.get("run1_clock_position")
        joint = row.get("run1_joint_number")

    # Build anomaly object
    anomaly = {
        "id": f"match_{int(row['match_id'])}",
        "status": row["match_status"],
        "confidence": round(row["match_confidence"], 3)
        if pd.notna(row.get("match_confidence"))
        else None,
        "exceptions": row["exceptions"].split(",")
        if pd.notna(row.get("exceptions"))
        else [],
        "location": {
            "distance_ft": round(distance, 2) if pd.notna(distance) else None,
            "clock_deg": clock_to_degrees(clock),
            "clock_pos": round(clock, 1) if pd.notna(clock) else None,
            "joint_number": int(joint) if pd.notna(joint) else None,
        },
    }

    # Run 1 (2015) data
    if pd.notna(row.get("run1_log_distance_ft")):
        anomaly["run1"] = {
            "exists": True,
            "distance_ft": round(row["run1_log_distance_ft"], 2),
            "corrected_distance_ft": round(row["run1_corrected_distance_ft"], 2)
            if pd.notna(row.get("run1_corrected_distance_ft"))
            else None,
            "depth_pct": round(row["run1_depth_pct"], 1)
            if pd.notna(row.get("run1_depth_pct"))
            else None,
            "length_in": round(row["run1_length_in"], 2)
            if pd.notna(row.get("run1_length_in"))
            else None,
            "width_in": round(row["run1_width_in"], 2)
            if pd.notna(row.get("run1_width_in"))
            else None,
            "event": row.get("run1_event"),
            "clock_deg": clock_to_degrees(row.get("run1_clock_position")),
        }
    else:
        anomaly["run1"] = {"exists": False}

    # Run 2 (2022) data
    if pd.notna(row.get("run2_log_distance_ft")):
        depth = row.get("run2_depth_pct")
        anomaly["run2"] = {
            "exists": True,
            "distance_ft": round(row["run2_log_distance_ft"], 2),
            "depth_pct": round(depth, 1) if pd.notna(depth) else None,
            "depth_category": get_depth_category(depth),
            "length_in": round(row["run2_length_in"], 2)
            if pd.notna(row.get("run2_length_in"))
            else None,
            "width_in": round(row["run2_width_in"], 2)
            if pd.notna(row.get("run2_width_in"))
            else None,
            "event": row.get("run2_event"),
            "clock_deg": clock_to_degrees(row.get("run2_clock_position")),
        }
    else:
        anomaly["run2"] = {"exists": False}

    # Growth rates
    if pd.notna(row.get("depth_growth_pct_per_year")):
        anomaly["growth"] = {
            "depth_per_year": round(row["depth_growth_pct_per_year"], 3),
            "length_per_year": round(row["length_growth_in_per_year"], 3)
            if pd.notna(row.get("length_growth_in_per_year"))
            else None,
            "width_per_year": round(row["width_growth_in_per_year"], 3)
            if pd.notna(row.get("width_growth_in_per_year"))
            else None,
        }
    else:
        anomaly["growth"] = None

    return anomaly


def main():
    print("Generating dashboard JSON data...")

    # Load CSV
    df = pd.read_csv(INPUT_FILE)
    print(f"  Loaded {len(df):,} records from CSV")

    # Transform to JSON
    anomalies = [transform_row(row) for _, row in df.iterrows()]

    # Calculate statistics
    status_counts = df["match_status"].value_counts().to_dict()

    matched_df = df[df["match_status"].isin(["MATCHED", "UNCERTAIN"])]
    avg_growth = (
        matched_df["depth_growth_pct_per_year"].mean() if len(matched_df) > 0 else 0
    )

    # Get distance range
    all_distances = pd.concat(
        [df["run1_log_distance_ft"].dropna(), df["run2_log_distance_ft"].dropna()]
    )

    # Build output
    output = {
        "metadata": {
            "run1_date": RUN1_DATE,
            "run2_date": RUN2_DATE,
            "years_elapsed": YEARS_ELAPSED,
            "total_anomalies": len(anomalies),
            "status_counts": status_counts,
            "distance_range": {
                "min": round(all_distances.min(), 2),
                "max": round(all_distances.max(), 2),
            },
            "avg_depth_growth_per_year": round(avg_growth, 3),
        },
        "anomalies": anomalies,
    }

    # Ensure output directory exists
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Write JSON
    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2)

    print(f"  Wrote {len(anomalies):,} anomalies to {OUTPUT_FILE}")
    print(f"  Status breakdown: {status_counts}")
    print("[OK] Dashboard data generated!")


if __name__ == "__main__":
    main()
