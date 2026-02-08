"""
Unified Pipeline Inspection Data Cleaning Script
Cleans all three ILI datasets (2007, 2015, 2022) with standardized column names.

Usage:
    python clean_ili_data.py

Output:
    - data/2007_cleaned.csv
    - data/2015_cleaned.csv
    - data/2022_cleaned.csv
"""

import pandas as pd
import re
from pathlib import Path

# Paths
DATA_DIR = Path(__file__).parent.parent / "data"

# ============================================================================
# COLUMN MAPPING: Maps source columns to standardized names
# ============================================================================

# Standardized output columns
STANDARD_COLUMNS = [
    "joint_number",
    "joint_length_ft",
    "wall_thickness_in",
    "dist_to_upstream_weld_ft",
    "dist_to_downstream_weld_ft",
    "log_distance_ft",
    "event",
    "id_od",
    "depth_pct",
    "depth_in",
    "length_in",
    "width_in",
    "clock_position",
    "clock_position_decimal",
    "comments",
    "elevation_ft",
    "anomalies_per_joint",
    "mop_psi",
    "smys_psi",
    "pdesign_psi",
    "mod_b31g_psafe_psi",
    "mod_b31g_pburst_psi",
    "effective_area_psafe_psi",
    "effective_area_pburst_psi",
    "erf",
    "rpr",
    "is_internal",
    "is_anomaly",
    "event_category",
    "bend_radius_factor",
    "bend_angle_deg",
    "bend_direction",
    "source_year",
]

# Column mappings for each dataset year
COLUMN_MAPPINGS = {
    2007: {
        "J. no.": "joint_number",
        "J. len [ft]": "joint_length_ft",
        "t [in]": "wall_thickness_in",
        "to u/s w. [ft]": "dist_to_upstream_weld_ft",
        "log dist. [ft]": "log_distance_ft",
        "Height [ft]": "elevation_ft",
        "event": "event",
        "depth [%]": "depth_pct",
        "ID Reduction [%]": "id_reduction_pct",
        "length [in]": "length_in",
        "width [in]": "width_in",
        "P2 Burst / MOP": "p2_burst_mop",
        "o'clock": "clock_position",
        "internal": "internal_flag",
        "comment": "comments",
    },
    2015: {
        "J. no.": "joint_number",
        "J. len [ft]": "joint_length_ft",
        "Wt [in]": "wall_thickness_in",
        "to u/s w. [ft]": "dist_to_upstream_weld_ft",
        "to d/s w. [ft]": "dist_to_downstream_weld_ft",
        "Log Dist. [ft]": "log_distance_ft",
        "Event Description": "event",
        "ID/OD": "id_od",
        "Depth [%]": "depth_pct",
        "Depth [in]": "depth_in",
        "OD Reduction [%]": "od_reduction_pct",
        "OD Reduction [in]": "od_reduction_in",
        "Length [in]": "length_in",
        "Width [in]": "width_in",
        "O'clock": "clock_position",
        "Comments": "comments",
        "Anomalies per Joint": "anomalies_per_joint",
        "Tool Velocity [ft/s]": "tool_velocity_ft_s",
        "Elevation [ft]": "elevation_ft",
        "Seam Position (TFI)": "seam_position",
        "Tool   (TFI)": "tool",
        "Seam Anomaly  (TFI)": "seam_anomaly",
        "MOP [PSI]": "mop_psi",
        "SMYS [PSI]": "smys_psi",
        "Seam Type": "seam_type",
        "Pdesign [PSI]": "pdesign_psi",
        "B31G Psafe [PSI]": "b31g_psafe_psi",
        "B31G Pburst [PSI]": "b31g_pburst_psi",
        "Mod B31G Psafe [PSI]": "mod_b31g_psafe_psi",
        "Mod B31G Pburst [PSI]": "mod_b31g_pburst_psi",
        "Effective Area Psafe [PSI]": "effective_area_psafe_psi",
        "Effective Area Pburst [PSI]": "effective_area_pburst_psi",
        "ERF": "erf",
        "RPR": "rpr",
    },
    2022: {
        "Joint Number": "joint_number",
        "Joint Length [ft]": "joint_length_ft",
        "WT [in]": "wall_thickness_in",
        "Distance to U/S GW \n[ft]": "dist_to_upstream_weld_ft",
        "Distance to D/S GW \n[ft]": "dist_to_downstream_weld_ft",
        "ILI Wheel Count \n[ft.]": "log_distance_ft",
        "Event Description": "event",
        "ID/OD": "id_od",
        "Metal Loss Depth \n[%]": "depth_pct",
        "Metal Loss Depth \n[in]": "depth_in",
        "Metal Loss Depth + Tolerance\n[%]": "depth_with_tolerance_pct",
        "Dimension Classification": "dimension_classification",
        "Length [in]": "length_in",
        "Width [in]": "width_in",
        "O'clock\n[hh:mm]": "clock_position",
        "Comments": "comments",
        "Anomalies per Joint": "anomalies_per_joint",
        "Elevation [ft]": "elevation_ft",
        "Seam Position\n[hh:mm]": "seam_position",
        "Tool": "tool",
        "Evaluation Pressure [PSI]": "mop_psi",
        "SMYS [PSI]": "smys_psi",
        "Pipe Type": "pipe_type",
        "Pipe Diameter (O.D.) \n[in.]": "pipe_diameter_in",
        "Pdesign [PSI]": "pdesign_psi",
        "Mod B31G Psafe \n[PSI]": "mod_b31g_psafe_psi",
        "Mod B31G Pburst [PSI]": "mod_b31g_pburst_psi",
        "Effective Area Psafe [PSI]": "effective_area_psafe_psi",
        "Effective Area Pburst [PSI]": "effective_area_pburst_psi",
        "ERF": "erf",
        "RPR": "rpr",
    },
}

# ============================================================================
# EVENT STANDARDIZATION: Maps various event names to canonical names
# ============================================================================

EVENT_STANDARDIZATION = {
    # Girth welds
    "girth weld": "Girth Weld",
    "girthweld": "Girth Weld",
    "gw": "Girth Weld",
    # Metal loss / corrosion
    "metal loss": "Metal Loss",
    "metalloss": "Metal Loss",
    "corrosion": "Metal Loss",
    "cluster": "Cluster",
    "metal loss-manufacturing anomaly": "Metal Loss - Manufacturing",
    # Bends
    "bend": "Bend",
    "field bend": "Bend",
    # Valves and taps
    "valve": "Valve",
    "tap": "Tap",
    "tee": "Tee",
    # Support structures
    "support": "Support",
    # Launch/receive areas
    "area start launcher": "Launcher Start",
    "area end launcher": "Launcher End",
    "area start receiver": "Receiver Start",
    "area end receiver": "Receiver End",
    "area end launch trap": "Launcher End",
    "area start receive trap": "Receiver Start",
    # Markers
    "above ground marker": "Above Ground Marker",
    "agm": "Above Ground Marker",
    "magnet": "Magnet",
    # Flanges
    "flange": "Flange",
    # Dents
    "dent": "Dent",
}


def clean_numeric_string(value) -> str | None:
    """Clean numeric strings by removing commas and extra quotes."""
    if pd.isna(value) or str(value).strip() == "":
        return None

    cleaned = str(value).strip().strip('"').rstrip('"')
    cleaned = cleaned.replace(",", "")

    return cleaned if cleaned else None


def parse_clock_position(value) -> float | None:
    """Convert clock position (e.g., '9:00', '12:00') to decimal hours."""
    if pd.isna(value) or str(value).strip() == "":
        return None

    value = str(value).strip()
    match = re.match(r"^(\d{1,2}):(\d{2})$", value)
    if match:
        hours = int(match.group(1))
        minutes = int(match.group(2))
        return hours + minutes / 60.0
    return None


def parse_internal_flag(value) -> bool | None:
    """Convert internal flag to boolean."""
    if pd.isna(value) or str(value).strip() == "":
        return None

    val = str(value).strip().upper()
    if val in ("YES", "Y", "TRUE", "1", "ID", "INTERNAL"):
        return True
    elif val in ("NO", "N", "FALSE", "0", "OD", "EXTERNAL"):
        return False
    return None


def standardize_event(event: str) -> str:
    """Standardize event names to canonical form."""
    if pd.isna(event) or not event:
        return None

    event_lower = str(event).strip().lower()

    # Check direct mapping
    if event_lower in EVENT_STANDARDIZATION:
        return EVENT_STANDARDIZATION[event_lower]

    # Check partial matches
    for pattern, canonical in EVENT_STANDARDIZATION.items():
        if pattern in event_lower:
            return canonical

    # Return cleaned original if no match
    return str(event).strip()


def parse_bend_info(comment):
    """Extract bend angle and direction from comment."""
    if pd.isna(comment) or not isinstance(comment, str):
        return None, None, None

    match = re.search(r"([\d.]+)D\s*-\s*(\d+)[°�]\s*-\s*(\w+)", comment)
    if match:
        return float(match.group(1)), int(match.group(2)), match.group(3)
    return None, None, None


def load_and_map_columns(filepath: Path, year: int) -> pd.DataFrame:
    """Load CSV and map columns to standard names."""
    print(f"\n  Loading {filepath.name}...")
    df = pd.read_csv(filepath, dtype=str, encoding="latin-1")
    print(f"    Raw: {len(df)} rows, {len(df.columns)} columns")

    # Get the column mapping for this year
    mapping = COLUMN_MAPPINGS[year]

    # Rename columns that exist in the mapping
    rename_dict = {}
    for old_col in df.columns:
        # Clean column name (remove newlines, extra spaces)
        clean_col = old_col.replace("\n", " ").replace("\r", "").strip()
        # Also check original
        if old_col in mapping:
            rename_dict[old_col] = mapping[old_col]
        elif clean_col in mapping:
            rename_dict[old_col] = mapping[clean_col]

    df = df.rename(columns=rename_dict)

    # Add source year
    df["source_year"] = year

    return df


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Apply all cleaning transformations."""
    df = df.copy()

    # 1. Clean numeric columns
    numeric_columns = [
        "joint_number",
        "joint_length_ft",
        "wall_thickness_in",
        "dist_to_upstream_weld_ft",
        "dist_to_downstream_weld_ft",
        "log_distance_ft",
        "elevation_ft",
        "depth_pct",
        "depth_in",
        "length_in",
        "width_in",
        "anomalies_per_joint",
        "mop_psi",
        "smys_psi",
        "pdesign_psi",
        "mod_b31g_psafe_psi",
        "mod_b31g_pburst_psi",
        "effective_area_psafe_psi",
        "effective_area_pburst_psi",
        "erf",
        "rpr",
    ]

    for col in numeric_columns:
        if col in df.columns:
            df[col] = df[col].apply(clean_numeric_string)
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # 2. Forward fill joint-related columns (fill empty rows with previous values)
    # This handles cases where rows belong to the same joint but only first row has the joint number
    ffill_columns = ["joint_number", "joint_length_ft", "wall_thickness_in"]
    for col in ffill_columns:
        if col in df.columns:
            df[col] = df[col].ffill()
    print(
        "    Applied forward fill to joint_number, joint_length_ft, wall_thickness_in"
    )

    # 3. Drop rows with negative log distance
    if "log_distance_ft" in df.columns:
        before_count = len(df)
        df = df[df["log_distance_ft"].isna() | (df["log_distance_ft"] >= 0)]
        dropped = before_count - len(df)
        if dropped > 0:
            print(f"    Dropped {dropped} rows with negative log distance")

    # 3. Standardize event names
    if "event" in df.columns:
        df["event"] = df["event"].apply(standardize_event)

    # 4. Parse clock position and drop original
    if "clock_position" in df.columns:
        df["clock_position_decimal"] = df["clock_position"].apply(parse_clock_position)
        df = df.drop(columns=["clock_position"])

    # 5. Parse internal flag and drop original
    if "internal_flag" in df.columns:
        df["is_internal"] = df["internal_flag"].apply(parse_internal_flag)
        df = df.drop(columns=["internal_flag"])
    elif "id_od" in df.columns:
        df["is_internal"] = df["id_od"].apply(parse_internal_flag)
        df = df.drop(columns=["id_od"])

    # 6. Create derived columns
    if "depth_pct" in df.columns:
        df["is_anomaly"] = df["depth_pct"].notna()
    else:
        df["is_anomaly"] = False

    if "event" in df.columns:
        df["event_category"] = df["event"].apply(
            lambda x: x.split()[0] if pd.notna(x) and x else None
        )

    # 7. Parse bend info from comments and drop original
    if "comments" in df.columns:
        bend_info = df["comments"].apply(parse_bend_info)
        df["bend_radius_factor"] = bend_info.apply(lambda x: x[0] if x else None)
        df["bend_angle_deg"] = bend_info.apply(lambda x: x[1] if x else None)
        df["bend_direction"] = bend_info.apply(lambda x: x[2] if x else None)
        df = df.drop(columns=["comments"])

    return df


def get_summary_stats(df: pd.DataFrame, label: str) -> dict:
    """Generate summary statistics."""
    stats = {
        "label": label,
        "total_rows": len(df),
        "total_columns": len(df.columns),
    }

    if "event" in df.columns:
        stats["unique_events"] = df["event"].nunique()
        stats["event_counts"] = df["event"].value_counts().head(5).to_dict()

    if "is_anomaly" in df.columns:
        stats["anomaly_count"] = df["is_anomaly"].sum()

    return stats


def print_summary(stats: dict):
    """Print summary statistics."""
    print(f"\n  {stats['label']}")
    print(f"    Rows: {stats['total_rows']}, Columns: {stats['total_columns']}")

    if "anomaly_count" in stats:
        print(f"    Anomalies: {stats['anomaly_count']}")

    if "event_counts" in stats:
        top_events = ", ".join(
            [f"{k}: {v}" for k, v in list(stats["event_counts"].items())[:3]]
        )
        print(f"    Top events: {top_events}")


def process_dataset(year: int) -> pd.DataFrame:
    """Process a single dataset."""
    input_file = DATA_DIR / f"{year}.csv"
    output_file = DATA_DIR / f"{year}_cleaned.csv"

    if not input_file.exists():
        print(f"  WARNING: {input_file} not found, skipping.")
        return None

    # Load and map columns
    df = load_and_map_columns(input_file, year)

    # Clean the data
    df = clean_dataframe(df)

    # Print summary
    stats = get_summary_stats(df, f"Cleaned {year}")
    print_summary(stats)

    # Save cleaned data
    df.to_csv(output_file, index=False)
    print(f"    Saved to: {output_file.name}")

    return df


def main():
    """Main cleaning pipeline for all datasets."""
    print("=" * 60)
    print(" ILI Pipeline Data Cleaner - All Datasets")
    print("=" * 60)
    print("\nCleaning Options Applied:")
    print("  - Standardized column names")
    print("  - Standardized event names")
    print("  - Dropped negative log distances")
    print("  - Parsed clock positions to decimal")
    print("  - Extracted bend information from comments")
    print("  - Added anomaly flags")

    years = [2007, 2015, 2022]
    results = {}

    for year in years:
        print(f"\n{'=' * 60}")
        print(f" Processing {year} Dataset")
        print("=" * 60)
        results[year] = process_dataset(year)

    # Final summary
    print(f"\n{'=' * 60}")
    print(" Summary")
    print("=" * 60)
    for year, df in results.items():
        if df is not None:
            anomalies = df["is_anomaly"].sum() if "is_anomaly" in df.columns else 0
            print(f"  {year}: {len(df)} rows, {anomalies} anomalies")

    print("\nDone! All datasets cleaned.")


if __name__ == "__main__":
    main()
