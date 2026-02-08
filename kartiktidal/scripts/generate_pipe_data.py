"""
Generate Pipe Data JSON
Transforms 2007_master.csv into anomalies.json for 3D pipe visualization.

Usage:
    python scripts/generate_pipe_data.py

Output:
    - frontend/data/anomalies.json
"""

import pandas as pd
import json
from pathlib import Path

# Paths
DATA_DIR = Path(__file__).parent.parent / "data"
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
INPUT_FILE = DATA_DIR / "2007_master.csv"
OUTPUT_FILE = FRONTEND_DIR / "data" / "anomalies.json"


def clock_to_degrees(clock_pos):
    """Convert clock position (0-12) to degrees (0-360)."""
    if pd.isna(clock_pos):
        return 180  # Default to 6 o'clock position
    # 12:00 = 0°, 3:00 = 90°, 6:00 = 180°, 9:00 = 270°
    return (clock_pos % 12) * 30


def get_depth_category(depth):
    """Categorize depth for color coding."""
    if pd.isna(depth) or depth == 0:
        return "none"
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
    return {
        "id": f"a{int(row.name)}",
        "distance_ft": round(float(row["log_distance_ft"]), 2),
        "clock_deg": clock_to_degrees(row.get("clock_position_decimal")),
        "clock_pos": round(float(row["clock_position_decimal"]), 1)
        if pd.notna(row.get("clock_position_decimal"))
        else None,
        "depth_pct": round(float(row["depth_pct"]), 1)
        if pd.notna(row.get("depth_pct"))
        else 0,
        "depth_category": get_depth_category(row.get("depth_pct")),
        "length_in": round(float(row["length_in"]), 2)
        if pd.notna(row.get("length_in"))
        else 1,
        "width_in": round(float(row["width_in"]), 2)
        if pd.notna(row.get("width_in"))
        else 1,
        "event": row.get("event", "Unknown"),
        "joint_number": int(row["joint_number"])
        if pd.notna(row.get("joint_number"))
        else None,
        "is_internal": row.get("is_internal") == "TRUE"
        or row.get("is_internal") == True,
    }


def main():
    print("Generating 3D pipe visualization data...")

    # Load CSV
    df = pd.read_csv(INPUT_FILE)
    print(f"  Loaded {len(df):,} total records")

    # Filter anomalies only
    anomalies_df = df[df["is_anomaly"] == True].copy()
    print(f"  Found {len(anomalies_df):,} anomalies")

    # Transform to JSON
    anomalies = [transform_row(row) for _, row in anomalies_df.iterrows()]

    # Get distance range
    min_dist = anomalies_df["log_distance_ft"].min()
    max_dist = anomalies_df["log_distance_ft"].max()

    # Get depth distribution
    depth_counts = {
        "low": len([a for a in anomalies if a["depth_category"] == "low"]),
        "medium": len([a for a in anomalies if a["depth_category"] == "medium"]),
        "high": len([a for a in anomalies if a["depth_category"] == "high"]),
        "critical": len([a for a in anomalies if a["depth_category"] == "critical"]),
    }

    # Build output
    output = {
        "metadata": {
            "source": "2007_master.csv",
            "year": 2007,
            "total_anomalies": len(anomalies),
            "distance_range": {"min": round(min_dist, 2), "max": round(max_dist, 2)},
            "depth_distribution": depth_counts,
            "segment_size_ft": 100,  # Default view segment
        },
        "anomalies": anomalies,
    }

    # Ensure output directory exists
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Write JSON
    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2)

    print(f"  Wrote {len(anomalies):,} anomalies to {OUTPUT_FILE}")
    print(f"  Distance range: {min_dist:.0f} - {max_dist:.0f} ft")
    print(f"  Depth distribution: {depth_counts}")
    print("[OK] Pipe data generated!")


if __name__ == "__main__":
    main()
