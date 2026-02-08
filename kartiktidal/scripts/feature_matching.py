"""
ILI Anomaly Matching - Feature Matching Script
Matches anomalies between two ILI runs and calculates growth rates.

Pipeline Steps:
  1. Load data from master CSV files
  2. Align reference points (match girth welds between runs)
  3. Apply distance correction (piecewise linear interpolation)
  4. Match anomalies by corrected distance, clock position, feature type
  5. Calculate growth rates (depth, length, width per year)
  6. Flag exceptions (new, missing, uncertain, negative/rapid growth)
  7. Output results to CSV

Usage:
    python scripts/feature_matching.py

Output:
    - data/matched_anomalies_growth.csv
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

# Configuration
SCRIPT_DIR = Path(__file__).parent
DATA_DIR = SCRIPT_DIR.parent / "data"
# RUN1_FILE = DATA_DIR / "/data/testingdata/2007.csv"
# RUN2_FILE = DATA_DIR / "/data/testingdata/2015.csv"
# OUTPUT_FILE = DATA_DIR / "/data/testingdata/matched_anomalies_growth_2007_2015.csv"

RUN1_FILE = SCRIPT_DIR / "../data/testingdata/test2007.csv"
RUN2_FILE = SCRIPT_DIR / "../data/testingdata/test2015.csv"
OUTPUT_FILE = (
    SCRIPT_DIR / "../data/testingdata/test_matched_anomalies_growth_2007_2015.csv"
)

# Matching tolerances
DISTANCE_TOLERANCE_FT = 2.0
CLOCK_TOLERANCE_HRS = 1.5

# Inspection dates
RUN1_DATE = datetime(2007, 5, 6)
RUN2_DATE = datetime(2015, 2, 23)
YEARS_ELAPSED = (RUN2_DATE - RUN1_DATE).days / 365.25


# =============================================================================
# Step 1: Data Ingestion
# =============================================================================


def load_data():
    """Load cleaned ILI datasets."""
    print("Loading data...")
    run1 = pd.read_csv(RUN1_FILE)
    run2 = pd.read_csv(RUN2_FILE)

    print(f"  Run 1 (2015): {len(run1):,} records")
    print(f"  Run 2 (2022): {len(run2):,} records")

    return run1, run2


# =============================================================================
# Step 2: Reference Point Alignment (Girth Weld Matching)
# =============================================================================


def extract_girth_welds(df):
    """Extract girth welds from dataset."""
    mask = df["event"].str.lower() == "girth weld"
    # mask = df["event_description"].str.lower() == "girth weld"
    welds = df[mask].copy()
    return welds


def match_girth_welds(run1, run2):
    """Match girth welds between runs using joint_number."""
    print("\nMatching girth welds...")

    run1_welds = extract_girth_welds(run1)
    run2_welds = extract_girth_welds(run2)

    print(f"  Run 1 girth welds: {len(run1_welds):,}")
    print(f"  Run 2 girth welds: {len(run2_welds):,}")

    # Match by joint_number
    calibration = []
    matched_count = 0

    for _, weld1 in run1_welds.iterrows():
        joint = weld1["joint_number"]
        weld2_match = run2_welds[run2_welds["joint_number"] == joint]

        if len(weld2_match) >= 1:
            weld2 = weld2_match.iloc[0]
            offset = weld2["log_distance_ft"] - weld1["log_distance_ft"]
            calibration.append(
                {
                    "joint_number": joint,
                    "run1_distance": weld1["log_distance_ft"],
                    "run2_distance": weld2["log_distance_ft"],
                    "offset": offset,
                }
            )
            matched_count += 1

    calibration_df = pd.DataFrame(calibration).sort_values("run1_distance")
    print(f"  Matched girth welds: {matched_count:,}")

    return calibration_df


# =============================================================================
# Step 3: Distance Correction (Piecewise Linear Interpolation)
# =============================================================================


def build_correction_function(calibration_df):
    """Build piecewise linear correction function from calibration table."""
    distances = calibration_df["run1_distance"].values
    offsets = calibration_df["offset"].values

    def correct_distance(run1_dist):
        """Correct Run1 distance to Run2 reference frame."""
        if len(distances) == 0:
            return run1_dist

        # Handle edge cases
        if run1_dist <= distances[0]:
            return run1_dist + offsets[0]
        if run1_dist >= distances[-1]:
            return run1_dist + offsets[-1]

        # Find bracketing calibration points
        idx = np.searchsorted(distances, run1_dist)
        lower_dist = distances[idx - 1]
        upper_dist = distances[idx]
        lower_offset = offsets[idx - 1]
        upper_offset = offsets[idx]

        # Linear interpolation
        t = (run1_dist - lower_dist) / (upper_dist - lower_dist)
        interpolated_offset = lower_offset + t * (upper_offset - lower_offset)

        return run1_dist + interpolated_offset

    return correct_distance


def apply_distance_correction(run1, correct_fn):
    """Apply distance correction to all Run1 records."""
    print("\nApplying distance correction...")

    run1["corrected_log_distance_ft"] = run1["log_distance_ft"].apply(correct_fn)

    # Show sample corrections
    sample = run1[run1["is_anomaly"] == True].head(5)
    if len(sample) > 0:
        print("  Sample corrections:")
        for _, row in sample.iterrows():
            orig = row["log_distance_ft"]
            corrected = row["corrected_log_distance_ft"]
            print(
                f"    {orig:.2f} ft -> {corrected:.2f} ft (offset: {corrected - orig:+.2f})"
            )

    return run1


# =============================================================================
# Step 4: Anomaly Matching
# =============================================================================


def clock_difference(pos1, pos2):
    """Calculate clock position difference with wraparound handling."""
    if pd.isna(pos1) or pd.isna(pos2):
        return 12  # Max difference if missing
    diff = abs(pos1 - pos2)
    return min(diff, 12 - diff)


def feature_types_compatible(type1, type2):
    """Check if two feature types can be matched."""
    # Normalize to lowercase
    t1 = str(type1).lower() if pd.notna(type1) else ""
    t2 = str(type2).lower() if pd.notna(type2) else ""

    # Compatible groups
    metal_loss = {"metal loss", "external metal loss", "internal metal loss", "cluster"}
    dents = {"dent", "plain dent", "dent with metal loss"}

    if any(m in t1 for m in metal_loss) and any(m in t2 for m in metal_loss):
        return True
    if any(d in t1 for d in dents) and any(d in t2 for d in dents):
        return True
    if t1 == t2:
        return True

    return False


def calculate_similarity(anomaly_run2, anomaly_run1, corrected_dist_run1):
    """Calculate match similarity score (0-1)."""
    # Distance score
    dist_diff = abs(anomaly_run2["log_distance_ft"] - corrected_dist_run1)
    dist_score = max(0, 1 - dist_diff / DISTANCE_TOLERANCE_FT)

    # Clock position score
    clock_diff = clock_difference(
        anomaly_run2.get("clock_position_decimal"),
        anomaly_run1.get("clock_position_decimal"),
    )
    clock_score = max(0, 1 - clock_diff / CLOCK_TOLERANCE_HRS)

    # Dimension score (length and width similarity)
    len1 = anomaly_run1.get("length_in", 0) or 0
    len2 = anomaly_run2.get("length_in", 0) or 0
    wid1 = anomaly_run1.get("width_in", 0) or 0
    wid2 = anomaly_run2.get("width_in", 0) or 0

    if len1 > 0 and len2 > 0:
        len_diff = abs(len2 - len1) / max(len1, len2)
    else:
        len_diff = 0.5

    if wid1 > 0 and wid2 > 0:
        wid_diff = abs(wid2 - wid1) / max(wid1, wid2)
    else:
        wid_diff = 0.5

    dim_score = max(0, 1 - (len_diff + wid_diff) / 2)

    # Weighted combination
    total_score = 0.4 * dist_score + 0.3 * clock_score + 0.3 * dim_score

    return total_score


def match_anomalies(run1, run2):
    """Match anomalies from Run1 to Run2."""
    print("\nMatching anomalies...")

    # Filter to anomalies only
    run1_anomalies = run1[run1["is_anomaly"] == True].copy()
    run2_anomalies = run2[run2["is_anomaly"] == True].copy()

    print(f"  Run 1 anomalies: {len(run1_anomalies):,}")
    print(f"  Run 2 anomalies: {len(run2_anomalies):,}")

    matches = []
    matched_run1_indices = set()
    matched_run2_indices = set()

    # For each Run2 anomaly, find candidates in Run1
    for idx2, anomaly2 in run2_anomalies.iterrows():
        candidates = []

        for idx1, anomaly1 in run1_anomalies.iterrows():
            if idx1 in matched_run1_indices:
                continue

            corrected_dist = anomaly1["corrected_log_distance_ft"]
            dist_diff = abs(anomaly2["log_distance_ft"] - corrected_dist)

            # Check distance tolerance
            if dist_diff > DISTANCE_TOLERANCE_FT:
                continue

            # Check clock position tolerance
            clock_diff = clock_difference(
                anomaly2.get("clock_position_decimal"),
                anomaly1.get("clock_position_decimal"),
            )
            if clock_diff > CLOCK_TOLERANCE_HRS:
                continue

            # Check feature type compatibility
            if not feature_types_compatible(
                anomaly2.get("event"),
                anomaly1.get("event"),
                # anomaly2.get("event_description"),
                # anomaly1.get("event_description"),
            ):
                continue

            # Calculate similarity score
            score = calculate_similarity(anomaly2, anomaly1, corrected_dist)
            candidates.append((idx1, score, anomaly1))

        # Determine match status
        if len(candidates) == 0:
            # New anomaly (no match in Run1)
            matches.append(
                {
                    "match_status": "NEW",
                    "match_confidence": None,
                    "run1_idx": None,
                    "run2_idx": idx2,
                    "run2_data": anomaly2,
                }
            )
            matched_run2_indices.add(idx2)

        elif len(candidates) == 1:
            # Single match
            best_idx, best_score, best_anomaly = candidates[0]
            matches.append(
                {
                    "match_status": "MATCHED",
                    "match_confidence": best_score,
                    "run1_idx": best_idx,
                    "run1_data": best_anomaly,
                    "run2_idx": idx2,
                    "run2_data": anomaly2,
                }
            )
            matched_run1_indices.add(best_idx)
            matched_run2_indices.add(idx2)

        else:
            # Multiple candidates - pick best, flag as uncertain
            candidates.sort(key=lambda x: x[1], reverse=True)
            best_idx, best_score, best_anomaly = candidates[0]

            status = "MATCHED" if best_score > 0.7 else "UNCERTAIN"
            matches.append(
                {
                    "match_status": status,
                    "match_confidence": best_score,
                    "run1_idx": best_idx,
                    "run1_data": best_anomaly,
                    "run2_idx": idx2,
                    "run2_data": anomaly2,
                }
            )
            matched_run1_indices.add(best_idx)
            matched_run2_indices.add(idx2)

    # Find missing anomalies (in Run1 but not matched)
    for idx1, anomaly1 in run1_anomalies.iterrows():
        if idx1 not in matched_run1_indices:
            matches.append(
                {
                    "match_status": "MISSING",
                    "match_confidence": None,
                    "run1_idx": idx1,
                    "run1_data": anomaly1,
                    "run2_idx": None,
                }
            )

    # Count statistics
    status_counts = {}
    for m in matches:
        status = m["match_status"]
        status_counts[status] = status_counts.get(status, 0) + 1

    print(f"\n  Match results:")
    for status, count in sorted(status_counts.items()):
        print(f"    {status}: {count:,}")

    return matches


# =============================================================================
# Step 5: Growth Rate Calculation
# =============================================================================


def calculate_growth_rates(matches):
    """Calculate growth rates for matched pairs."""
    print("\nCalculating growth rates...")

    for match in matches:
        if match["match_status"] not in ("MATCHED", "UNCERTAIN"):
            match["depth_growth_pct_per_year"] = None
            match["length_growth_in_per_year"] = None
            match["width_growth_in_per_year"] = None
            continue

        run1 = match["run1_data"]
        run2 = match["run2_data"]

        # Depth growth
        depth1 = run1.get("depth_pct") or 0
        depth2 = run2.get("depth_pct") or 0
        match["depth_growth_pct_per_year"] = (depth2 - depth1) / YEARS_ELAPSED

        # Length growth
        len1 = run1.get("length_in") or 0
        len2 = run2.get("length_in") or 0
        match["length_growth_in_per_year"] = (len2 - len1) / YEARS_ELAPSED

        # Width growth
        wid1 = run1.get("width_in") or 0
        wid2 = run2.get("width_in") or 0
        match["width_growth_in_per_year"] = (wid2 - wid1) / YEARS_ELAPSED

    return matches


# =============================================================================
# Step 6: Exception Flagging
# =============================================================================


def flag_exceptions(matches):
    """Flag anomalies with unusual characteristics."""
    print("\nFlagging exceptions...")

    exception_counts = {}

    for match in matches:
        exceptions = []

        # Already flagged statuses
        if match["match_status"] == "NEW":
            exceptions.append("NEW_ANOMALY")
        elif match["match_status"] == "MISSING":
            exceptions.append("MISSING_ANOMALY")
        elif match["match_status"] == "UNCERTAIN":
            exceptions.append("UNCERTAIN_MATCH")

        # Growth-based flags (only for matched pairs)
        if match.get("depth_growth_pct_per_year") is not None:
            growth = match["depth_growth_pct_per_year"]

            if growth < -2.0:
                exceptions.append("NEGATIVE_GROWTH")
            elif growth > 3.0:
                exceptions.append("RAPID_GROWTH")

        # Dimension mismatch
        if match["match_status"] in ("MATCHED", "UNCERTAIN"):
            run1 = match["run1_data"]
            run2 = match["run2_data"]

            len1 = run1.get("length_in") or 0
            len2 = run2.get("length_in") or 0
            if len1 > 0 and abs(len2 - len1) / len1 > 1.0:
                exceptions.append("DIMENSION_MISMATCH")

        match["exceptions"] = ",".join(exceptions) if exceptions else None

        # Count exceptions
        for exc in exceptions:
            exception_counts[exc] = exception_counts.get(exc, 0) + 1

    print("  Exception counts:")
    for exc, count in sorted(exception_counts.items()):
        print(f"    {exc}: {count:,}")

    return matches


# =============================================================================
# Step 7: Output Results
# =============================================================================


def build_output_dataframe(matches):
    """Build output DataFrame from matches."""
    print("\nBuilding output dataset...")

    rows = []
    for i, match in enumerate(matches):
        row = {
            "match_id": i + 1,
            "match_status": match["match_status"],
            "match_confidence": match.get("match_confidence"),
            "exceptions": match.get("exceptions"),
            "years_elapsed": YEARS_ELAPSED,
        }

        # Run 1 data
        if "run1_data" in match:
            run1 = match["run1_data"]
            row["run1_log_distance_ft"] = run1.get("log_distance_ft")
            row["run1_corrected_distance_ft"] = run1.get("corrected_log_distance_ft")
            row["run1_clock_position"] = run1.get("clock_position_decimal")
            row["run1_event"] = run1.get("event")
            row["run1_depth_pct"] = run1.get("depth_pct")
            row["run1_length_in"] = run1.get("length_in")
            row["run1_width_in"] = run1.get("width_in")
            row["run1_joint_number"] = run1.get("joint_number")

        # Run 2 data
        if "run2_data" in match:
            run2 = match["run2_data"]
            row["run2_log_distance_ft"] = run2.get("log_distance_ft")
            row["run2_clock_position"] = run2.get("clock_position_decimal")
            row["run2_event"] = run2.get("event")
            row["run2_depth_pct"] = run2.get("depth_pct")
            row["run2_length_in"] = run2.get("length_in")
            row["run2_width_in"] = run2.get("width_in")
            row["run2_joint_number"] = run2.get("joint_number")

        # Growth rates
        row["depth_growth_pct_per_year"] = match.get("depth_growth_pct_per_year")
        row["length_growth_in_per_year"] = match.get("length_growth_in_per_year")
        row["width_growth_in_per_year"] = match.get("width_growth_in_per_year")

        rows.append(row)

    return pd.DataFrame(rows)


def save_output(df):
    """Save output to CSV."""
    df.to_csv(OUTPUT_FILE, index=False)
    print(f"\nOutput saved to: {OUTPUT_FILE}")
    print(f"  Total records: {len(df):,}")


def print_summary(df):
    """Print summary statistics."""
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)

    # Match status counts
    print("\nMatch Status Breakdown:")
    status_counts = df["match_status"].value_counts()
    for status, count in status_counts.items():
        pct = 100 * count / len(df)
        print(f"  {status}: {count:,} ({pct:.1f}%)")

    # Growth rate statistics (for matched pairs)
    matched = df[df["match_status"].isin(["MATCHED", "UNCERTAIN"])]
    if len(matched) > 0:
        print(f"\nGrowth Rate Statistics ({len(matched):,} matched pairs):")

        depth_growth = matched["depth_growth_pct_per_year"].dropna()
        if len(depth_growth) > 0:
            print(f"  Depth growth (%/year):")
            print(f"    Mean: {depth_growth.mean():.3f}")
            print(f"    Median: {depth_growth.median():.3f}")
            print(f"    Range: [{depth_growth.min():.3f}, {depth_growth.max():.3f}]")

    # Top exceptions
    if "exceptions" in df.columns:
        exceptions = df["exceptions"].dropna()
        if len(exceptions) > 0:
            print(f"\nRecords with exceptions: {len(exceptions):,}")


# =============================================================================
# Main Execution
# =============================================================================


def main():
    """Run the complete matching pipeline."""
    print("=" * 60)
    print("ILI ANOMALY MATCHING PIPELINE")
    print(f"Run 1: 2015-05-06 | Run 2: 2022-02-23")
    print(f"Years elapsed: {YEARS_ELAPSED:.2f}")
    print("=" * 60)

    # Step 1: Load data
    run1, run2 = load_data()

    # Step 2: Match girth welds
    calibration = match_girth_welds(run1, run2)

    # Step 3: Apply distance correction
    correct_fn = build_correction_function(calibration)
    run1 = apply_distance_correction(run1, correct_fn)

    # Step 4: Match anomalies
    matches = match_anomalies(run1, run2)

    # Step 5: Calculate growth rates
    matches = calculate_growth_rates(matches)

    # Step 6: Flag exceptions
    matches = flag_exceptions(matches)

    # Step 7: Build and save output
    output_df = build_output_dataframe(matches)
    save_output(output_df)
    print_summary(output_df)

    print("\n[OK] Pipeline complete!")
    return output_df


if __name__ == "__main__":
    main()
