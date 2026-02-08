"""
Anomaly Matching Module for ILI Pipeline Inspection MVP

Matches anomalies across inspection runs using:
- Distance (log distance) tolerance
- Clock position tolerance
- Feature type compatibility

Optimized with vectorized numpy operations for performance.
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass
from typing import List, Optional, Dict, Tuple
from enum import Enum


class MatchConfidence(Enum):
    """Confidence levels for anomaly matches."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NO_MATCH = "no_match"


@dataclass
class MatchResult:
    """Result of matching an anomaly from one run to another."""

    source_index: int
    target_index: Optional[int]
    confidence: MatchConfidence
    score: float
    distance_diff: Optional[float]
    clock_diff: Optional[float]
    feature_match: bool
    is_new_anomaly: bool = False
    is_missing_anomaly: bool = False


# Default tolerances for matching
DEFAULT_DISTANCE_TOLERANCE_FT = 10.0  # feet
DEFAULT_CLOCK_TOLERANCE_HOURS = 1.5  # hours on clock face


def calculate_clock_difference_vectorized(
    clock1: np.ndarray, clock2: np.ndarray
) -> np.ndarray:
    """
    Calculate the minimum angular difference between clock positions (vectorized).

    Args:
        clock1: Array of clock positions (0-12)
        clock2: Array of clock positions (0-12)

    Returns:
        Array of minimum differences in hours (0-6)
    """
    diff = np.abs(clock1 - clock2)
    return np.minimum(diff, 12 - diff)


def match_anomalies_fast(
    source_df: pd.DataFrame,
    target_df: pd.DataFrame,
    distance_tolerance: float = DEFAULT_DISTANCE_TOLERANCE_FT,
    clock_tolerance: float = DEFAULT_CLOCK_TOLERANCE_HOURS,
) -> pd.DataFrame:
    """
    Match anomalies using vectorized operations for speed.

    Args:
        source_df: DataFrame from newer inspection
        target_df: DataFrame from older inspection
        distance_tolerance: Maximum distance difference in feet
        clock_tolerance: Maximum clock difference in hours

    Returns:
        DataFrame with match results
    """
    # Extract key columns
    source_dist = source_df["log_distance_ft"].values.astype(float)
    target_dist = target_df["log_distance_ft"].values.astype(float)

    source_clock = (
        source_df["clock_position"].values.astype(float)
        if "clock_position" in source_df.columns
        else np.full(len(source_df), np.nan)
    )
    target_clock = (
        target_df["clock_position"].values.astype(float)
        if "clock_position" in target_df.columns
        else np.full(len(target_df), np.nan)
    )

    source_feature = (
        source_df["feature_type"].values
        if "feature_type" in source_df.columns
        else np.full(len(source_df), "")
    )
    target_feature = (
        target_df["feature_type"].values
        if "feature_type" in target_df.columns
        else np.full(len(target_df), "")
    )

    n_source = len(source_df)
    n_target = len(target_df)

    # Results arrays
    best_match_idx = np.full(n_source, -1, dtype=int)
    best_scores = np.zeros(n_source)
    match_distance_diff = np.full(n_source, np.nan)
    match_clock_diff = np.full(n_source, np.nan)
    match_feature = np.zeros(n_source, dtype=bool)

    # Track which targets have been matched (greedy matching)
    matched_targets = set()

    # Process in chunks for memory efficiency
    chunk_size = 500

    for i in range(0, n_source, chunk_size):
        end_i = min(i + chunk_size, n_source)
        chunk_source_dist = source_dist[i:end_i]
        chunk_source_clock = source_clock[i:end_i]
        chunk_source_feature = source_feature[i:end_i]

        # Calculate distance differences (broadcasting: chunk_size x n_target)
        dist_diff = np.abs(
            chunk_source_dist[:, np.newaxis] - target_dist[np.newaxis, :]
        )

        # Filter by distance tolerance
        within_dist = dist_diff <= distance_tolerance

        # Calculate clock differences
        clock_diff = np.abs(
            chunk_source_clock[:, np.newaxis] - target_clock[np.newaxis, :]
        )
        clock_diff = np.minimum(clock_diff, 12 - clock_diff)
        clock_diff = np.where(
            np.isnan(clock_diff), 0, clock_diff
        )  # NaN clocks = no penalty

        # Filter by clock tolerance
        within_clock = clock_diff <= clock_tolerance

        # Combined filter
        valid_pairs = within_dist & within_clock

        # Calculate scores
        dist_score = 1.0 - (dist_diff / distance_tolerance)
        clock_score = 1.0 - (clock_diff / clock_tolerance)
        clock_score = np.where(
            np.isnan(chunk_source_clock[:, np.newaxis])
            | np.isnan(target_clock[np.newaxis, :]),
            0.5,
            clock_score,
        )

        # Feature matching (simple string comparison)
        feature_match = np.zeros((end_i - i, n_target), dtype=bool)
        for j, sf in enumerate(chunk_source_feature):
            if pd.isna(sf) or sf == "":
                feature_match[j, :] = True
            else:
                sf_lower = str(sf).lower()
                for k, tf in enumerate(target_feature):
                    if pd.isna(tf) or tf == "":
                        feature_match[j, k] = True
                    else:
                        tf_lower = str(tf).lower()
                        feature_match[j, k] = (
                            sf_lower == tf_lower
                        ) or _are_features_compatible(sf_lower, tf_lower)

        feature_score = np.where(feature_match, 1.0, 0.3)

        # Weighted score
        scores = 0.5 * dist_score + 0.3 * clock_score + 0.2 * feature_score
        scores = np.where(valid_pairs, scores, -1)  # Invalid pairs get -1

        # Mark already matched targets as invalid
        for target_idx in matched_targets:
            scores[:, target_idx] = -1

        # Find best match for each source in chunk
        for j in range(end_i - i):
            row_scores = scores[j, :]
            if np.max(row_scores) > 0:
                best_idx = np.argmax(row_scores)
                if best_idx not in matched_targets:
                    best_match_idx[i + j] = best_idx
                    best_scores[i + j] = row_scores[best_idx]
                    match_distance_diff[i + j] = dist_diff[j, best_idx]
                    match_clock_diff[i + j] = clock_diff[j, best_idx]
                    match_feature[i + j] = feature_match[j, best_idx]
                    matched_targets.add(best_idx)

    # Build results DataFrame
    source_indices = source_df.index.tolist()
    target_indices = target_df.index.tolist()

    results = []
    for i in range(n_source):
        source_idx = source_indices[i]

        if best_match_idx[i] >= 0:
            target_idx = target_indices[best_match_idx[i]]
            score = best_scores[i]

            if score > 0.7:
                confidence = "high"
            elif score > 0.4:
                confidence = "medium"
            else:
                confidence = "low"

            results.append(
                {
                    "source_index": source_idx,
                    "target_index": target_idx,
                    "match_score": score,
                    "confidence": confidence,
                    "distance_diff_ft": match_distance_diff[i],
                    "clock_diff_hours": match_clock_diff[i],
                    "feature_match": match_feature[i],
                    "is_new": False,
                }
            )
        else:
            results.append(
                {
                    "source_index": source_idx,
                    "target_index": None,
                    "match_score": 0.0,
                    "confidence": "no_match",
                    "distance_diff_ft": None,
                    "clock_diff_hours": None,
                    "feature_match": False,
                    "is_new": True,
                }
            )

    return pd.DataFrame(results)


def _are_features_compatible(f1: str, f2: str) -> bool:
    """Check if two feature types are compatible."""
    metal_loss_types = {
        "metal loss",
        "corrosion",
        "external metal loss",
        "internal metal loss",
        "general",
        "pitting",
        "pit",
        "gouge",
        "area",
    }
    weld_types = {"weld", "girth weld", "seam weld", "weld anomaly"}

    if f1 in metal_loss_types and f2 in metal_loss_types:
        return True
    if f1 in weld_types and f2 in weld_types:
        return True

    return False


def get_match_summary(match_df: pd.DataFrame) -> dict:
    """Get summary statistics for match results."""
    total = len(match_df)
    matched = match_df["target_index"].notna().sum()
    new_anomalies = match_df["is_new"].sum()

    high_conf = (match_df["confidence"] == "high").sum()
    med_conf = (match_df["confidence"] == "medium").sum()
    low_conf = (match_df["confidence"] == "low").sum()

    return {
        "total_source_anomalies": total,
        "matched": matched,
        "new_anomalies": new_anomalies,
        "high_confidence": high_conf,
        "medium_confidence": med_conf,
        "low_confidence": low_conf,
        "match_rate": matched / total if total > 0 else 0,
    }


def create_matched_data(
    source_df: pd.DataFrame,
    target_df: pd.DataFrame,
    match_df: pd.DataFrame,
    source_year: int,
    target_year: int,
) -> pd.DataFrame:
    """
    Create a DataFrame with matched anomaly data from both years.

    Args:
        source_df: DataFrame from newer inspection
        target_df: DataFrame from older inspection
        match_df: DataFrame with match results
        source_year: Year of source inspection
        target_year: Year of target inspection

    Returns:
        DataFrame with combined matched data
    """
    matched_data = []

    for _, match_row in match_df.iterrows():
        source_idx = match_row["source_index"]
        target_idx = match_row["target_index"]

        source_row = source_df.loc[source_idx]

        row = {
            f"log_distance_{source_year}": source_row.get("log_distance_ft"),
            f"depth_{source_year}": source_row.get("depth_pct"),
            f"joint_{source_year}": source_row.get("joint_number"),
            f"clock_{source_year}": source_row.get("clock_position"),
            f"feature_type_{source_year}": source_row.get("feature_type"),
            "match_score": match_row["match_score"],
            "confidence": match_row["confidence"],
            "is_new": match_row["is_new"],
        }

        if pd.notna(target_idx):
            target_row = target_df.loc[target_idx]
            row[f"log_distance_{target_year}"] = target_row.get("log_distance_ft")
            row[f"depth_{target_year}"] = target_row.get("depth_pct")
            row[f"joint_{target_year}"] = target_row.get("joint_number")
            row[f"clock_{target_year}"] = target_row.get("clock_position")
            row[f"feature_type_{target_year}"] = target_row.get("feature_type")

        matched_data.append(row)

    return pd.DataFrame(matched_data)


# Quick test
if __name__ == "__main__":
    from data_loader import load_all_inspections
    from pathlib import Path
    import time

    data_file = Path(__file__).parent.parent / "ILIDataV2_2022.xlsx"

    print("=" * 60)
    print("Loading Data...")
    print("=" * 60)

    inspections = load_all_inspections(data_file)

    print("\n" + "=" * 60)
    print("Matching 2022 → 2015 (Optimized)")
    print("=" * 60)

    start = time.time()
    match_df_2022_2015 = match_anomalies_fast(inspections[2022], inspections[2015])
    elapsed = time.time() - start

    summary = get_match_summary(match_df_2022_2015)
    print(f"Time: {elapsed:.2f}s")
    print(f"Total anomalies in 2022: {summary['total_source_anomalies']}")
    print(f"Matched to 2015: {summary['matched']} ({summary['match_rate']:.1%})")
    print(f"New in 2022: {summary['new_anomalies']}")
    print(
        f"Confidence: High={summary['high_confidence']}, Med={summary['medium_confidence']}, Low={summary['low_confidence']}"
    )

    print("\n" + "=" * 60)
    print("Matching 2015 → 2007 (Optimized)")
    print("=" * 60)

    start = time.time()
    match_df_2015_2007 = match_anomalies_fast(inspections[2015], inspections[2007])
    elapsed = time.time() - start

    summary = get_match_summary(match_df_2015_2007)
    print(f"Time: {elapsed:.2f}s")
    print(f"Total anomalies in 2015: {summary['total_source_anomalies']}")
    print(f"Matched to 2007: {summary['matched']} ({summary['match_rate']:.1%})")
    print(f"New in 2015: {summary['new_anomalies']}")
    print(
        f"Confidence: High={summary['high_confidence']}, Med={summary['medium_confidence']}, Low={summary['low_confidence']}"
    )

    # Show sample matches
    print("\n" + "=" * 60)
    print("Sample Matched Anomalies (2022 → 2015)")
    print("=" * 60)

    matched = match_df_2022_2015[match_df_2022_2015["target_index"].notna()].head(5)
    print(matched.to_string())
