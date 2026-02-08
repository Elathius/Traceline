"""
Generate Matching JSON from Feature Matching Results

Converts feature matching CSV output to the mockData.json format
compatible with the frontend visualization.

Usage:
    python scripts/generate_matching_json.py

Input:
    - data/matched_anomalies_growth_2007_2015.csv (from feature_matching.py)
    - data/2007_master.csv (for baseline anomalies)
    - data/2015_master.csv (for comparison anomalies)

Output:
    - data/matchingData.json
"""

import pandas as pd
import numpy as np
import json
from pathlib import Path
from datetime import datetime

# Configuration
SCRIPT_DIR = Path(__file__).parent
DATA_DIR = SCRIPT_DIR.parent / "data"
# MATCHING_CSV = DATA_DIR / "matched_anomalies_growth_2007_2015.csv"
MATCHING_CSV = (
    SCRIPT_DIR / "../data/testingdata/test_matched_anomalies_growth_2007_2015.csv"
)
RUN1_CSV = SCRIPT_DIR / "../data/testingdata/test2007.csv"
RUN2_CSV = SCRIPT_DIR / "../data/testingdata/test2015.csv"
OUTPUT_JSON = SCRIPT_DIR / "../data/testingdata/matchingData_test.json"

# Pipeline info
PIPELINE_LENGTH_FT = 57267

# Run metadata
RUN1_YEAR = 2007
RUN1_DATE = "2007-06-19"
RUN1_COLOR = "#60A5FA"  # Blue

RUN2_YEAR = 2015
RUN2_DATE = "2015-05-06"
RUN2_COLOR = "#34D399"  # Green


def calculate_severity(depth_pct):
    """Calculate severity score and level from depth percentage."""
    if pd.isna(depth_pct) or depth_pct <= 0:
        return 0, "unknown"

    if depth_pct < 20:
        return 1, "low"
    elif depth_pct < 40:
        return 2, "low"
    elif depth_pct < 60:
        return 3, "medium"
    elif depth_pct < 80:
        return 4, "high"
    else:
        return 5, "critical"


def get_marker_color(severity_level):
    """Get marker color based on severity level."""
    colors = {
        "low": "#FB923C",  # Orange
        "medium": "#FBBF24",  # Yellow
        "high": "#F87171",  # Red
        "critical": "#DC2626",  # Dark red
        "unknown": "#9CA3AF",  # Gray
    }
    return colors.get(severity_level, "#9CA3AF")


def normalize_event_type(event):
    """Normalize event type to a standard format."""
    if pd.isna(event):
        return "unknown"

    event_lower = str(event).lower()

    if "cluster" in event_lower:
        return "cluster"
    elif "metal loss" in event_lower and "manufacturing" in event_lower:
        return "manufacturing"
    elif "metal loss" in event_lower and "external" in event_lower:
        return "external_metal_loss"
    elif "metal loss" in event_lower and "internal" in event_lower:
        return "internal_metal_loss"
    elif "metal loss" in event_lower:
        return "metal_loss"
    elif "dent" in event_lower:
        return "dent"
    else:
        return event_lower.replace(" ", "_")


def clock_to_string(clock_decimal):
    """Convert decimal clock position to string format (e.g., 3.5 -> '3:30')."""
    if pd.isna(clock_decimal):
        return "12:00"

    hours = int(clock_decimal)
    minutes = int((clock_decimal - hours) * 60)

    if hours == 0:
        hours = 12

    return f"{hours}:{minutes:02d}"


def safe_float(value, default=0.0):
    """Safely convert value to float."""
    try:
        if pd.isna(value):
            return default
        return float(value)
    except (ValueError, TypeError):
        return default


def safe_int(value, default=0):
    """Safely convert value to int."""
    try:
        if pd.isna(value):
            return default
        return int(value)
    except (ValueError, TypeError):
        return default


def load_master_data():
    """Load master datasets for additional anomaly details."""
    run1 = pd.read_csv(RUN1_CSV)
    run2 = pd.read_csv(RUN2_CSV)
    return run1, run2


def build_anomaly_record(row, year, pipe_color, is_run1=True, match_info=None):
    """Build a single anomaly record in the mockData format."""
    prefix = "run1_" if is_run1 else "run2_"

    # Get values with appropriate prefix
    distance = safe_float(
        row.get(f"{prefix}log_distance_ft")
        if isinstance(row, dict)
        else row.get("log_distance_ft")
    )
    event = row.get(f"{prefix}event") if isinstance(row, dict) else row.get("event")
    depth_pct = safe_float(
        row.get(f"{prefix}depth_pct") if isinstance(row, dict) else row.get("depth_pct")
    )
    length_in = safe_float(
        row.get(f"{prefix}length_in") if isinstance(row, dict) else row.get("length_in")
    )
    width_in = safe_float(
        row.get(f"{prefix}width_in") if isinstance(row, dict) else row.get("width_in")
    )
    clock_decimal = safe_float(
        row.get(f"{prefix}clock_position")
        if isinstance(row, dict)
        else row.get("clock_position_decimal")
    )
    joint_number = safe_int(
        row.get(f"{prefix}joint_number")
        if isinstance(row, dict)
        else row.get("joint_number")
    )

    # Calculate severity
    severity_score, severity_level = calculate_severity(depth_pct)

    # Get wall thickness if available
    wall_thickness = safe_float(
        row.get("wall_thickness_in")
        if isinstance(row, dict)
        else row.get("wall_thickness_in"),
        0.34,
    )

    # Get additional location info
    joint_length = safe_float(
        row.get("joint_length_ft")
        if isinstance(row, dict)
        else row.get("joint_length_ft")
    )
    dist_to_weld = safe_float(
        row.get("distance_to_upstream_weld_ft")
        if isinstance(row, dict)
        else row.get("distance_to_upstream_weld_ft")
    )
    elevation = safe_float(
        row.get("elevation_ft") if isinstance(row, dict) else row.get("elevation_ft")
    )

    # Determine status
    if match_info:
        status = match_info.get("status", "baseline")
    else:
        status = "baseline"

    # Build matched_to list
    matched_to = []
    if match_info and match_info.get("matched_id"):
        matched_to.append(match_info["matched_id"])

    record = {
        "id": f"{year}_ANO_{safe_int(row.get('match_id', 0)):03d}"
        if isinstance(row, dict)
        else f"{year}_ANO_{row.name:03d}",
        "year": year,
        "distance_ft": round(distance, 2),
        "type": normalize_event_type(event),
        "event_raw": str(event) if pd.notna(event) else "Unknown",
        "pipe_color": pipe_color,
        "severity_score": severity_score,
        "severity_level": severity_level,
        "marker_color": get_marker_color(severity_level),
        "status": status,
        "matched_to": matched_to,
        "metrics": {
            "depth_percent": round(depth_pct, 1) if depth_pct else None,
            "length_inches": round(length_in, 2) if length_in else None,
            "width_inches": round(width_in, 2) if width_in else None,
            "wall_thickness_inches": round(wall_thickness, 2),
            "clock_position": clock_to_string(clock_decimal),
            "clock_decimal": round(clock_decimal, 1) if clock_decimal else 12,
        },
        "location": {
            "joint_number": joint_number,
            "joint_length_ft": round(joint_length, 2) if joint_length else None,
            "distance_to_upstream_weld_ft": round(dist_to_weld, 2)
            if dist_to_weld
            else None,
            "elevation_ft": round(elevation, 2) if elevation else None,
        },
    }

    # Add growth info if available
    if match_info and match_info.get("growth"):
        record["growth"] = match_info["growth"]

    return record


def process_matching_results():
    """Process the feature matching CSV and build JSON output."""
    print("Loading matching results...")

    # Load matching CSV
    matches_df = pd.read_csv(MATCHING_CSV)
    print(f"  Loaded {len(matches_df)} matching records")

    # Load master data for additional fields
    run1_master, run2_master = load_master_data()

    # Build anomalies list
    anomalies = []
    run1_count = 0
    run2_count = 0
    id_counter = 1

    # Track IDs for matched_to references
    run1_id_map = {}  # match_id -> anomaly_id
    run2_id_map = {}  # match_id -> anomaly_id

    # First pass: Process all anomalies from matching results
    for _, match_row in matches_df.iterrows():
        match_status = match_row.get("match_status", "")
        match_confidence = safe_float(match_row.get("match_confidence"))
        match_id = safe_int(match_row.get("match_id", id_counter))

        # Determine status mapping
        status_map = {
            "MATCHED": "matched",
            "UNCERTAIN": "uncertain",
            "NEW": "new",
            "MISSING": "missing",
        }
        status = status_map.get(match_status, "baseline")

        # Build growth info
        growth_info = None
        if match_status in ("MATCHED", "UNCERTAIN"):
            depth_growth = safe_float(match_row.get("depth_growth_pct_per_year"))
            length_growth = safe_float(match_row.get("length_growth_in_per_year"))
            width_growth = safe_float(match_row.get("width_growth_in_per_year"))

            growth_info = {
                "depth_pct_per_year": round(depth_growth, 3) if depth_growth else None,
                "length_in_per_year": round(length_growth, 3)
                if length_growth
                else None,
                "width_in_per_year": round(width_growth, 3) if width_growth else None,
                "years_elapsed": safe_float(match_row.get("years_elapsed", 7.76)),
                "match_confidence": round(match_confidence, 2)
                if match_confidence
                else None,
            }

        # Process Run 1 anomaly (if present)
        if pd.notna(match_row.get("run1_log_distance_ft")):
            run1_ano_id = f"{RUN1_YEAR}_ANO_{match_id:03d}"
            run1_id_map[match_id] = run1_ano_id

            run2_ano_id = None
            if match_status in ("MATCHED", "UNCERTAIN") and pd.notna(
                match_row.get("run2_log_distance_ft")
            ):
                run2_ano_id = f"{RUN2_YEAR}_ANO_{match_id:03d}"

            match_info = {
                "status": status if status != "new" else "baseline",
                "matched_id": run2_ano_id,
                "growth": growth_info,
            }

            # Build row dict for run1
            run1_row = {
                "match_id": match_id,
                "run1_log_distance_ft": match_row.get("run1_log_distance_ft"),
                "run1_event": match_row.get("run1_event"),
                "run1_depth_pct": match_row.get("run1_depth_pct"),
                "run1_length_in": match_row.get("run1_length_in"),
                "run1_width_in": match_row.get("run1_width_in"),
                "run1_clock_position": match_row.get("run1_clock_position"),
                "run1_joint_number": match_row.get("run1_joint_number"),
            }

            anomaly = build_anomaly_record(
                run1_row, RUN1_YEAR, RUN1_COLOR, is_run1=True, match_info=match_info
            )
            anomaly["id"] = run1_ano_id
            anomalies.append(anomaly)
            run1_count += 1

        # Process Run 2 anomaly (if present)
        if pd.notna(match_row.get("run2_log_distance_ft")):
            run2_ano_id = f"{RUN2_YEAR}_ANO_{match_id:03d}"
            run2_id_map[match_id] = run2_ano_id

            run1_ano_id = None
            if match_status in ("MATCHED", "UNCERTAIN") and pd.notna(
                match_row.get("run1_log_distance_ft")
            ):
                run1_ano_id = f"{RUN1_YEAR}_ANO_{match_id:03d}"

            match_info = {
                "status": status,
                "matched_id": run1_ano_id,
                "growth": growth_info,
            }

            # Build row dict for run2
            run2_row = {
                "match_id": match_id,
                "run2_log_distance_ft": match_row.get("run2_log_distance_ft"),
                "run2_event": match_row.get("run2_event"),
                "run2_depth_pct": match_row.get("run2_depth_pct"),
                "run2_length_in": match_row.get("run2_length_in"),
                "run2_width_in": match_row.get("run2_width_in"),
                "run2_clock_position": match_row.get("run2_clock_position"),
                "run2_joint_number": match_row.get("run2_joint_number"),
            }

            anomaly = build_anomaly_record(
                run2_row, RUN2_YEAR, RUN2_COLOR, is_run1=False, match_info=match_info
            )
            anomaly["id"] = run2_ano_id
            anomalies.append(anomaly)
            run2_count += 1

        id_counter += 1

    # Sort anomalies by distance
    anomalies.sort(key=lambda x: x["distance_ft"])

    print(f"  Run 1 ({RUN1_YEAR}) anomalies: {run1_count}")
    print(f"  Run 2 ({RUN2_YEAR}) anomalies: {run2_count}")

    return anomalies, run1_count, run2_count


def build_output_json(anomalies, run1_count, run2_count):
    """Build the final JSON output structure."""
    # Count welds (approximate from master data)
    run1_master = pd.read_csv(RUN1_CSV)
    run2_master = pd.read_csv(RUN2_CSV)

    run1_welds = len(run1_master[run1_master["event"].str.lower() == "girth weld"])
    run2_welds = len(run2_master[run2_master["event"].str.lower() == "girth weld"])

    output = {
        "project": {
            "id": "proj_traceline_001",
            "pipeline_length_ft": PIPELINE_LENGTH_FT,
        },
        "reference": {
            "id": "ref_001",
            "filename": "2007_master.csv",
            "year": RUN1_YEAR,
            "run_date": RUN1_DATE,
            "pipe_color": RUN1_COLOR,
            "pipe_style": "solid",
            "anomaly_count": run1_count,
            "weld_count": run1_welds,
        },
        "comparisons": [
            {
                "id": "comp_001",
                "filename": "2015_master.csv",
                "year": RUN2_YEAR,
                "run_date": RUN2_DATE,
                "pipe_color": RUN2_COLOR,
                "pipe_style": "dashed",
                "anomaly_count": run2_count,
                "weld_count": run2_welds,
            }
        ],
        "anomalies": anomalies,
    }

    return output


def main():
    """Main execution function."""
    print("=" * 60)
    print("GENERATING MATCHING JSON")
    print("=" * 60)

    # Check if matching CSV exists
    if not MATCHING_CSV.exists():
        print(f"\nError: Matching CSV not found: {MATCHING_CSV}")
        print("Run feature_matching.py first to generate the matching results.")
        return

    # Process matching results
    anomalies, run1_count, run2_count = process_matching_results()

    # Build output JSON
    print("\nBuilding output JSON...")
    output = build_output_json(anomalies, run1_count, run2_count)

    # Write output
    print(f"\nWriting to: {OUTPUT_JSON}")
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=4, ensure_ascii=False)

    print(f"\n[OK] Generated {len(anomalies)} anomaly records")
    print(f"  - Reference ({RUN1_YEAR}): {run1_count} anomalies")
    print(f"  - Comparison ({RUN2_YEAR}): {run2_count} anomalies")

    # Print status breakdown
    status_counts = {}
    for ano in anomalies:
        status = ano.get("status", "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1

    print("\nStatus breakdown:")
    for status, count in sorted(status_counts.items()):
        print(f"  {status}: {count}")


if __name__ == "__main__":
    main()
