"""
Growth Analysis Module for ILI Pipeline Inspection MVP

Calculates corrosion growth rates between matched anomalies
across multiple inspection runs.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class GrowthMetrics:
    """Growth metrics for a matched anomaly."""

    source_index: int
    target_index: int
    source_year: int
    target_year: int
    depth_change: float  # percentage points
    annual_growth_rate: float  # percentage points per year
    is_growing: bool
    is_high_growth: bool
    years_between: int


# Thresholds
HIGH_GROWTH_RATE_THRESHOLD = 2.0  # % per year considered high growth
CRITICAL_DEPTH_THRESHOLD = 80.0  # % wall loss considered critical


def calculate_growth_metrics(
    source_df: pd.DataFrame,
    target_df: pd.DataFrame,
    match_df: pd.DataFrame,
    source_year: int,
    target_year: int,
) -> pd.DataFrame:
    """
    Calculate growth metrics for all matched anomalies.

    Args:
        source_df: DataFrame from newer inspection
        target_df: DataFrame from older inspection
        match_df: DataFrame with match results
        source_year: Year of source (newer) inspection
        target_year: Year of target (older) inspection

    Returns:
        DataFrame with growth metrics
    """
    years_between = source_year - target_year
    if years_between <= 0:
        raise ValueError("Source year must be greater than target year")

    # Filter to only matched anomalies
    matched = match_df[match_df["target_index"].notna()].copy()

    results = []

    for _, row in matched.iterrows():
        source_idx = row["source_index"]
        target_idx = row["target_index"]

        source_row = source_df.loc[source_idx]
        target_row = target_df.loc[target_idx]

        source_depth = source_row.get("depth_pct")
        target_depth = target_row.get("depth_pct")

        # Calculate growth
        if pd.notna(source_depth) and pd.notna(target_depth):
            depth_change = source_depth - target_depth
            annual_growth_rate = depth_change / years_between
            is_growing = depth_change > 0
            is_high_growth = annual_growth_rate > HIGH_GROWTH_RATE_THRESHOLD
        else:
            depth_change = np.nan
            annual_growth_rate = np.nan
            is_growing = False
            is_high_growth = False

        results.append(
            {
                "source_index": source_idx,
                "target_index": target_idx,
                "source_year": source_year,
                "target_year": target_year,
                "source_depth_pct": source_depth,
                "target_depth_pct": target_depth,
                "depth_change_pct": depth_change,
                "annual_growth_rate": annual_growth_rate,
                "years_between": years_between,
                "is_growing": is_growing,
                "is_high_growth": is_high_growth,
                "log_distance_ft": source_row.get("log_distance_ft"),
                "joint_number": source_row.get("joint_number"),
                "feature_type": source_row.get("feature_type"),
                "match_confidence": row["confidence"],
                "match_score": row["match_score"],
            }
        )

    return pd.DataFrame(results)


def get_growth_summary(growth_df: pd.DataFrame) -> dict:
    """Get summary statistics for growth analysis."""
    valid = growth_df[growth_df["annual_growth_rate"].notna()]

    if len(valid) == 0:
        return {
            "total_matched": 0,
            "with_depth_data": 0,
            "growing": 0,
            "high_growth": 0,
            "shrinking": 0,
            "avg_growth_rate": None,
            "max_growth_rate": None,
            "min_growth_rate": None,
        }

    return {
        "total_matched": len(growth_df),
        "with_depth_data": len(valid),
        "growing": valid["is_growing"].sum(),
        "high_growth": valid["is_high_growth"].sum(),
        "shrinking": (~valid["is_growing"]).sum(),
        "avg_growth_rate": valid["annual_growth_rate"].mean(),
        "max_growth_rate": valid["annual_growth_rate"].max(),
        "min_growth_rate": valid["annual_growth_rate"].min(),
        "std_growth_rate": valid["annual_growth_rate"].std(),
    }


def chain_matches(
    inspections: Dict[int, pd.DataFrame],
    match_2022_2015: pd.DataFrame,
    match_2015_2007: pd.DataFrame,
) -> pd.DataFrame:
    """
    Chain matches across all three inspections to track anomalies through time.

    Args:
        inspections: Dictionary of DataFrames by year
        match_2022_2015: Match results from 2022 to 2015
        match_2015_2007: Match results from 2015 to 2007

    Returns:
        DataFrame with anomalies tracked across all available years
    """
    # Start with 2022 anomalies matched to 2015
    base = match_2022_2015[match_2022_2015["target_index"].notna()].copy()
    base = base.rename(
        columns={
            "source_index": "index_2022",
            "target_index": "index_2015",
        }
    )

    # Join with 2015→2007 matches
    match_2015_2007_renamed = match_2015_2007[["source_index", "target_index"]].copy()
    match_2015_2007_renamed = match_2015_2007_renamed.rename(
        columns={
            "source_index": "index_2015",
            "target_index": "index_2007",
        }
    )

    # Merge
    chained = base.merge(match_2015_2007_renamed, on="index_2015", how="left")

    # Add data from each year
    df_2022 = inspections[2022]
    df_2015 = inspections[2015]
    df_2007 = inspections[2007]

    results = []
    for _, row in chained.iterrows():
        idx_2022 = row["index_2022"]
        idx_2015 = row["index_2015"]
        idx_2007 = row.get("index_2007")

        data = {
            "index_2022": idx_2022,
            "index_2015": idx_2015,
            "index_2007": idx_2007 if pd.notna(idx_2007) else None,
            "log_distance_ft": df_2022.loc[idx_2022].get("log_distance_ft"),
            "joint_number": df_2022.loc[idx_2022].get("joint_number"),
            "feature_type": df_2022.loc[idx_2022].get("feature_type"),
            "depth_2022": df_2022.loc[idx_2022].get("depth_pct"),
            "depth_2015": df_2015.loc[idx_2015].get("depth_pct"),
            "tracked_through": 2,  # At minimum tracked through 2 inspections
        }

        if pd.notna(idx_2007):
            data["depth_2007"] = df_2007.loc[idx_2007].get("depth_pct")
            data["tracked_through"] = 3
        else:
            data["depth_2007"] = None

        # Calculate growth rates
        if pd.notna(data["depth_2022"]) and pd.notna(data["depth_2015"]):
            data["growth_2015_2022"] = (
                data["depth_2022"] - data["depth_2015"]
            ) / 7  # 7 years
        else:
            data["growth_2015_2022"] = None

        if pd.notna(data["depth_2015"]) and pd.notna(data.get("depth_2007")):
            data["growth_2007_2015"] = (
                data["depth_2015"] - data["depth_2007"]
            ) / 8  # 8 years
        else:
            data["growth_2007_2015"] = None

        results.append(data)

    return pd.DataFrame(results)


def predict_future_depth(
    current_depth: float,
    growth_rate: float,
    years_ahead: int = 5,
) -> Tuple[float, Optional[int]]:
    """
    Predict future depth using linear extrapolation.

    Args:
        current_depth: Current depth percentage
        growth_rate: Annual growth rate (% per year)
        years_ahead: Number of years to predict ahead

    Returns:
        Tuple of (predicted_depth, years_to_critical)
    """
    predicted_depth = current_depth + (growth_rate * years_ahead)
    predicted_depth = min(predicted_depth, 100.0)  # Cap at 100%

    # Calculate years to critical threshold
    if growth_rate > 0 and current_depth < CRITICAL_DEPTH_THRESHOLD:
        years_to_critical = (CRITICAL_DEPTH_THRESHOLD - current_depth) / growth_rate
        years_to_critical = int(np.ceil(years_to_critical))
    else:
        years_to_critical = None

    return predicted_depth, years_to_critical


def add_predictions(growth_df: pd.DataFrame, years_ahead: int = 5) -> pd.DataFrame:
    """
    Add future predictions to growth DataFrame.

    Args:
        growth_df: DataFrame with growth metrics
        years_ahead: Years to predict ahead

    Returns:
        DataFrame with prediction columns added
    """
    df = growth_df.copy()

    predicted_depths = []
    years_to_critical = []

    for _, row in df.iterrows():
        current_depth = row["source_depth_pct"]
        growth_rate = row["annual_growth_rate"]

        if pd.notna(current_depth) and pd.notna(growth_rate):
            pred_depth, ytc = predict_future_depth(
                current_depth, growth_rate, years_ahead
            )
            predicted_depths.append(pred_depth)
            years_to_critical.append(ytc)
        else:
            predicted_depths.append(None)
            years_to_critical.append(None)

    df["predicted_depth_pct"] = predicted_depths
    df["years_to_critical"] = years_to_critical
    df["prediction_year"] = df["source_year"] + years_ahead

    return df


# Quick test
if __name__ == "__main__":
    from data_loader import load_all_inspections
    from matching import match_anomalies_fast, get_match_summary
    from pathlib import Path

    data_file = Path(__file__).parent.parent / "ILIDataV2_2022.xlsx"

    print("=" * 60)
    print("Loading Data...")
    print("=" * 60)

    inspections = load_all_inspections(data_file)

    print("\n" + "=" * 60)
    print("Running Matching...")
    print("=" * 60)

    match_2022_2015 = match_anomalies_fast(inspections[2022], inspections[2015])
    match_2015_2007 = match_anomalies_fast(inspections[2015], inspections[2007])

    print(f"2022→2015: {get_match_summary(match_2022_2015)['matched']} matches")
    print(f"2015→2007: {get_match_summary(match_2015_2007)['matched']} matches")

    print("\n" + "=" * 60)
    print("Growth Analysis: 2022 vs 2015")
    print("=" * 60)

    growth_2022_2015 = calculate_growth_metrics(
        inspections[2022], inspections[2015], match_2022_2015, 2022, 2015
    )

    summary = get_growth_summary(growth_2022_2015)
    print(f"Matched anomalies: {summary['total_matched']}")
    print(f"With depth data: {summary['with_depth_data']}")
    print(f"Growing: {summary['growing']}")
    print(f"High growth (>{HIGH_GROWTH_RATE_THRESHOLD}%/yr): {summary['high_growth']}")
    if summary["avg_growth_rate"]:
        print(f"Avg growth rate: {summary['avg_growth_rate']:.2f}%/yr")
        print(f"Max growth rate: {summary['max_growth_rate']:.2f}%/yr")

    print("\n" + "=" * 60)
    print("Adding Predictions")
    print("=" * 60)

    with_predictions = add_predictions(growth_2022_2015, years_ahead=5)

    critical_soon = with_predictions[
        with_predictions["years_to_critical"].notna()
        & (with_predictions["years_to_critical"] <= 10)
    ]
    print(f"Anomalies reaching critical within 10 years: {len(critical_soon)}")

    if len(critical_soon) > 0:
        print("\nTop 5 fastest to critical:")
        top5 = critical_soon.nsmallest(5, "years_to_critical")[
            [
                "log_distance_ft",
                "source_depth_pct",
                "annual_growth_rate",
                "years_to_critical",
            ]
        ]
        print(top5.to_string())

    print("\n" + "=" * 60)
    print("Chaining Matches Across All Years")
    print("=" * 60)

    chained = chain_matches(inspections, match_2022_2015, match_2015_2007)
    tracked_all_3 = chained[chained["tracked_through"] == 3]
    print(f"Anomalies tracked through all 3 inspections: {len(tracked_all_3)}")

    if len(tracked_all_3) > 0:
        print("\nSample tracked anomalies with growth history:")
        sample = tracked_all_3[
            [
                "log_distance_ft",
                "depth_2007",
                "depth_2015",
                "depth_2022",
                "growth_2007_2015",
                "growth_2015_2022",
            ]
        ].head(5)
        print(sample.to_string())
