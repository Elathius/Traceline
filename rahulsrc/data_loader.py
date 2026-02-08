"""
Data Loader Module for ILI Pipeline Inspection MVP

Loads ILI inspection data from Excel files and standardizes column names
across different inspection years (2007, 2015, 2022).
"""

import pandas as pd
from pathlib import Path
from typing import Dict, Optional


# Column mapping: maps year-specific column names to standardized names
COLUMN_MAPPINGS = {
    2007: {
        "J. no.": "joint_number",
        "J. len [ft]": "joint_length_ft",
        "t [in]": "wall_thickness_in",
        "to u/s w. [ft]": "dist_to_upstream_weld_ft",
        "log dist. [ft]": "log_distance_ft",
        "Height [ft]": "height_ft",
        "event": "feature_type",
        "o'clock": "clock_position",
        "depth [%]": "depth_pct",
        "length [in]": "length_in",
        "width [in]": "width_in",
        "P2 Burst / MOP": "burst_mop",
        "internal": "internal_external",
        "comment": "comments",
        "ID Reduction [%]": "id_reduction_pct",
    },
    2015: {
        "J. no.": "joint_number",
        "J. len [ft]": "joint_length_ft",
        "Wt [in]": "wall_thickness_in",
        "to u/s w. [ft]": "dist_to_upstream_weld_ft",
        "to d/s w. [ft]": "dist_to_downstream_weld_ft",
        "Log Dist. [ft]": "log_distance_ft",
        "Event Description": "feature_type",
        "O'clock": "clock_position",
        "Depth [%]": "depth_pct",
        "Depth [in]": "depth_in",
        "Length [in]": "length_in",
        "Width [in]": "width_in",
        "ID/OD": "internal_external",
        "Comments": "comments",
        "OD Reduction [%]": "od_reduction_pct",
        "OD Reduction [in]": "od_reduction_in",
        "Anomalies per Joint": "anomalies_per_joint",
        "Tool Velocity [ft/s]": "tool_velocity_ft_s",
        "Elevation [ft]": "elevation_ft",
    },
    2022: {
        "Joint Number": "joint_number",
        "Joint Length [ft]": "joint_length_ft",
        "WT [in]": "wall_thickness_in",
        "Distance to U/S GW \n[ft]": "dist_to_upstream_weld_ft",
        "Distance to D/S GW \n[ft]": "dist_to_downstream_weld_ft",
        "ILI Wheel Count \n[ft.]": "log_distance_ft",
        "Event Description": "feature_type",
        "O'clock\n[hh:mm]": "clock_position",
        "Depth\n[%]": "depth_pct",
        "Dent Depth\n [%]": "dent_depth_pct",
        "Length [in]": "length_in",
        "Width [in]": "width_in",
        "ID/OD": "internal_external",
        "Comments": "comments",
        "Effective Area Psafe [PSI]": "effective_area_psafe_psi",
        "Effective Area Pburst [PSI]": "effective_area_pburst_psi",
        "ERF": "erf",
        "RPR": "rpr",
        "Length Tolerance [in]": "length_tolerance_in",
        "Width Tolerance [in]": "width_tolerance_in",
        "Elevation [ft]": "elevation_ft",
    },
}


# Core columns we need for matching and analysis
CORE_COLUMNS = [
    "joint_number",
    "joint_length_ft",
    "wall_thickness_in",
    "dist_to_upstream_weld_ft",
    "log_distance_ft",
    "feature_type",
    "clock_position",
    "depth_pct",
    "length_in",
    "width_in",
    "internal_external",
    "comments",
]


def load_ili_data(
    file_path: str | Path, year: int, sheet_name: Optional[str] = None
) -> pd.DataFrame:
    """
    Load ILI data from an Excel file and standardize column names.

    Args:
        file_path: Path to the Excel file
        year: Inspection year (2007, 2015, or 2022)
        sheet_name: Specific sheet to load. If None, uses year as sheet name.

    Returns:
        DataFrame with standardized column names
    """
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    if year not in COLUMN_MAPPINGS:
        raise ValueError(f"Unsupported year: {year}. Must be 2007, 2015, or 2022")

    # Determine sheet name
    if sheet_name is None:
        sheet_name = str(year)

    # Load the data
    df = pd.read_excel(file_path, sheet_name=sheet_name)

    # Add year column
    df["inspection_year"] = year

    # Rename columns using mapping
    column_map = COLUMN_MAPPINGS[year]
    df = df.rename(columns=column_map)

    # Convert clock position to numeric if it's a time format
    if "clock_position" in df.columns:
        df["clock_position"] = df["clock_position"].apply(_parse_clock_position)

    return df


def _parse_clock_position(value) -> Optional[float]:
    """
    Parse clock position from various formats to a numeric value (0-12).

    Handles:
    - Numeric values (already in hours)
    - Time strings like "06:00:00" or "6:00"
    - None/NaN values
    """
    if pd.isna(value):
        return None

    if isinstance(value, (int, float)):
        return float(value)

    if isinstance(value, str):
        # Handle time format like "06:00:00" or "6:00"
        try:
            parts = value.split(":")
            hours = int(parts[0])
            minutes = int(parts[1]) if len(parts) > 1 else 0
            return hours + minutes / 60
        except (ValueError, IndexError):
            return None

    # Handle datetime.time objects
    if hasattr(value, "hour"):
        return value.hour + value.minute / 60

    return None


def load_all_inspections(data_file: str | Path) -> Dict[int, pd.DataFrame]:
    """
    Load all inspection years from a single Excel file with multiple sheets.

    Args:
        data_file: Path to the Excel file containing all inspection data

    Returns:
        Dictionary mapping year to DataFrame
    """
    data_file = Path(data_file)
    years = [2007, 2015, 2022]

    inspections = {}
    for year in years:
        try:
            df = load_ili_data(data_file, year, sheet_name=str(year))
            inspections[year] = df
            print(f"✓ Loaded {year}: {len(df)} anomalies")
        except Exception as e:
            print(f"✗ Failed to load {year}: {e}")

    return inspections


def get_unified_dataframe(inspections: Dict[int, pd.DataFrame]) -> pd.DataFrame:
    """
    Combine all inspections into a single DataFrame with common columns.

    Args:
        inspections: Dictionary mapping year to DataFrame

    Returns:
        Combined DataFrame with only core columns
    """
    dfs = []

    for year, df in inspections.items():
        # Select only columns that exist in this dataset
        available_cols = [c for c in CORE_COLUMNS if c in df.columns]
        available_cols.append("inspection_year")

        subset = df[available_cols].copy()
        dfs.append(subset)

    if not dfs:
        return pd.DataFrame()

    combined = pd.concat(dfs, ignore_index=True)
    return combined


def get_summary_stats(df: pd.DataFrame) -> dict:
    """
    Get summary statistics for an ILI dataset.

    Args:
        df: DataFrame with ILI data

    Returns:
        Dictionary with summary statistics
    """
    stats = {
        "total_anomalies": len(df),
        "years": sorted(df["inspection_year"].unique().tolist())
        if "inspection_year" in df.columns
        else [],
        "feature_types": df["feature_type"].value_counts().to_dict()
        if "feature_type" in df.columns
        else {},
        "depth_stats": {
            "mean": df["depth_pct"].mean() if "depth_pct" in df.columns else None,
            "max": df["depth_pct"].max() if "depth_pct" in df.columns else None,
            "min": df["depth_pct"].min() if "depth_pct" in df.columns else None,
        },
        "joint_range": {
            "min": df["joint_number"].min() if "joint_number" in df.columns else None,
            "max": df["joint_number"].max() if "joint_number" in df.columns else None,
        },
    }
    return stats


# Quick test function
if __name__ == "__main__":
    # Test loading data
    data_file = Path(__file__).parent.parent / "ILIDataV2_2022.xlsx"

    print("=" * 60)
    print("Loading ILI Inspection Data")
    print("=" * 60)

    inspections = load_all_inspections(data_file)

    print("\n" + "=" * 60)
    print("Summary Statistics per Year")
    print("=" * 60)

    for year, df in inspections.items():
        stats = get_summary_stats(df)
        print(f"\n--- {year} ---")
        print(f"Total anomalies: {stats['total_anomalies']}")
        depth = stats["depth_stats"]
        if depth["min"] is not None:
            print(
                f"Depth: min={depth['min']:.1f}%, max={depth['max']:.1f}%, avg={depth['mean']:.1f}%"
            )
        else:
            print("Depth: N/A")
        print(
            f"Joint range: {stats['joint_range']['min']} - {stats['joint_range']['max']}"
        )
        print(f"Top feature types: {list(stats['feature_types'].keys())[:5]}")

    print("\n" + "=" * 60)
    print("Unified DataFrame")
    print("=" * 60)

    unified = get_unified_dataframe(inspections)
    print(f"Combined shape: {unified.shape}")
    print(f"Columns: {unified.columns.tolist()}")
