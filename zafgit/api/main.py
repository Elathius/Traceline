from __future__ import annotations

import io
import json
import math
import re
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from joblib import load
from pydantic import BaseModel
import uvicorn

app = FastAPI(title="ILI File Converter", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TARGET_COLUMNS = [
    "joint_number",
    "joint_length_ft",
    "wall_thickness_in",
    "dist_to_upstream_weld_ft",
    "log_distance_ft",
    "elevation_ft",
    "metal_loss_depth_pct",
    "event",
    "depth_pct",
    "length_in",
    "width_in",
    "source_year",
    "clock_position_decimal",
    "is_internal",
    "is_anomaly",
    "bend_radius_factor",
    "bend_angle_deg",
    "bend_direction",
    "count_anomaly_by_joint",
]

GROWTH_MODEL_PATH = Path('d:/TIDAL26/ML Models/growth_rate_model.pkl')
GROWTH_META_PATH = Path('d:/TIDAL26/ML Models/growth_rate_model_meta.json')
GROWTH_DATA_PATH = Path('d:/TIDAL26/ML Models/test_growth_rate_file.csv')
GROWTH_DATA_FALLBACK = Path('d:/TIDAL26/ML Models/test_growth_rate_file_new.csv')

ALIASES = {
    "joint_number": ["joint_number", "j_no", "joint_no", "jointnumber", "j_no_", "j_no__"],
    "joint_length_ft": ["joint_length_ft", "j_len_ft", "joint_length", "j_len", "j_len_ft_", "j_len__ft"],
    "wall_thickness_in": ["wall_thickness_in", "wall_thickness", "wt_in", "wt", "t_in"],
    "dist_to_upstream_weld_ft": ["dist_to_upstream_weld_ft", "distance_to_us_weld_ft", "to_us_w_ft"],
    "log_distance_ft": ["log_distance_ft", "log_dist_ft", "log_distance", "log_dist", "ili_wheel_count_ft"],
    "elevation_ft": ["elevation_ft", "elevation"],
    "event": ["event", "event_description", "feature_type", "event_desc"],
    "metal_loss_depth_pct": ["metal_loss_depth_pct", "depth_pct", "metal_loss_depth_%"],
    "depth_pct": ["depth_pct", "metal_loss_depth_pct"],
    "length_in": ["length_in", "length"],
    "width_in": ["width_in", "width"],
    "source_year": ["source_year", "year"],
    "clock_position_decimal": ["clock_position_decimal", "clock_position", "oclock"],
    "is_internal": ["is_internal"],
    "is_anomaly": ["is_anomaly", "anomaly", "is_anomalous"],
    "bend_radius_factor": ["bend_radius_factor"],
    "bend_angle_deg": ["bend_angle_deg"],
    "bend_direction": ["bend_direction"],
    "count_anomaly_by_joint": ["count_anomaly_by_joint", "anomalies_per_joint"],
}


def normalize_column(name: str) -> str:
    name = name.replace("\n", " ").strip().lower()
    name = re.sub(r"\([^)]*\)", "", name)
    name = re.sub(r"[^a-z0-9]+", "_", name)
    return name.strip("_")


def first_match(normalized_map: dict[str, str], candidates: list[str]) -> Optional[str]:
    for candidate in candidates:
        key = normalize_column(candidate)
        if key in normalized_map:
            return normalized_map[key]
    return None


def parse_bool(value):
    if pd.isna(value):
        return pd.NA
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in {"true", "t", "1", "yes", "y"}:
        return True
    if s in {"false", "f", "0", "no", "n"}:
        return False
    return pd.NA


def derive_year_from_filename(filename: str) -> Optional[str]:
    match = re.search(r"(19\d{2}|20\d{2})", filename)
    if match:
        return match.group(1)
    return None


def parse_clock_to_int(value):
    if pd.isna(value):
        return pd.NA
    s = str(value).strip()
    if not s:
        return pd.NA
    match = re.search(r"[-+]?\d*\.?\d+", s)
    if not match:
        return pd.NA
    x = float(match.group())
    if x >= 0:
        return int(math.floor(x + 0.5))
    return int(math.ceil(x - 0.5))


def is_blank(value):
    if pd.isna(value):
        return True
    return str(value).strip() == ""


def safe_value(value):
    if pd.isna(value):
        return "data_insufficient"
    if isinstance(value, float) and value != value:
        return "data_insufficient"
    return value


def clock_label(value):
    if pd.isna(value):
        return "data_insufficient"
    try:
        hour = int(float(value))
    except (TypeError, ValueError):
        return "data_insufficient"
    if hour == 0:
        hour = 12
    if hour < 0:
        hour = ((hour % 12) + 12) % 12 or 12
    if hour > 12:
        hour = ((hour - 1) % 12) + 1
    return f"{hour}:00"


def normalize_event_type(value):
    if pd.isna(value):
        return "feature"
    s = str(value).strip().lower()
    if "cluster" in s:
        return "cluster"
    if "dent" in s:
        return "dent"
    if "crack" in s:
        return "crack"
    if "metal" in s or "corrosion" in s:
        return "metal_loss"
    return "feature"


def severity_from_depth(depth):
    if pd.isna(depth):
        return 0, "unknown", "#94A3B8"
    try:
        d = float(depth)
    except (TypeError, ValueError):
        return 0, "unknown", "#94A3B8"
    score = max(1, min(5, round(d / 20)))
    level = {1: "low", 2: "moderate", 3: "high", 4: "severe", 5: "critical"}[score]
    color = {1: "#38BDF8", 2: "#FBBF24", 3: "#F97316", 4: "#EF4444", 5: "#7F1D1D"}[score]
    return score, level, color


def year_to_color(year):
    try:
        y = int(float(year))
    except (TypeError, ValueError):
        return "#94A3B8"
    return {2007: "#60A5FA", 2015: "#F59E0B", 2022: "#22C55E"}.get(y, "#94A3B8")


def read_input_file(upload: UploadFile, sheet: Optional[str]) -> pd.DataFrame:
    filename = upload.filename or "uploaded"
    suffix = Path(filename).suffix.lower()
    data = upload.file.read()

    if suffix in {".csv"}:
        return pd.read_csv(io.BytesIO(data))
    if suffix in {".xlsx", ".xls", ".xlsm", ".xlsb"}:
        xls = pd.ExcelFile(io.BytesIO(data))
        if sheet:
            if sheet not in xls.sheet_names:
                raise HTTPException(status_code=400, detail=f"Sheet '{sheet}' not found.")
            return pd.read_excel(xls, sheet_name=sheet)
        # Prefer a non-summary sheet if present
        for name in xls.sheet_names:
            if str(name).strip().lower() != "summary":
                return pd.read_excel(xls, sheet_name=name)
        return pd.read_excel(xls, sheet_name=xls.sheet_names[0])

    raise HTTPException(status_code=400, detail="Unsupported file type. Use CSV or Excel.")


def build_output(df: pd.DataFrame, filename: str) -> pd.DataFrame:
    normalized_map = {normalize_column(col): col for col in df.columns}

    def get_series(target: str) -> Optional[pd.Series]:
        candidates = ALIASES.get(target, [target])
        col = first_match(normalized_map, candidates)
        if col is None:
            return None
        return df[col]

    out = pd.DataFrame()

    for target in TARGET_COLUMNS:
        series = get_series(target)
        if series is not None:
            out[target] = series
            continue

        if target == "source_year":
            from_name = derive_year_from_filename(filename)
            out[target] = from_name if from_name else "data_insufficient"
            continue

        if target == "count_anomaly_by_joint":
            out[target] = "data_insufficient"
            continue

        out[target] = "data_insufficient"

    # Post-mapping cleanup & derivations (apply clean_* logic)
    out_cols = {normalize_column(c): c for c in out.columns}

    def col(name: str) -> str:
        key = normalize_column(name)
        return out_cols[key]

    anomaly_col = col("is_anomaly")
    joint_col = col("joint_number")
    internal_col = col("is_internal")
    clock_col = col("clock_position_decimal")
    dist_col = col("dist_to_upstream_weld_ft")
    depth_pct_col = col("depth_pct")
    metal_depth_col = col("metal_loss_depth_pct")
    length_col = col("length_in")
    width_col = col("width_in")

    bend_cols = [c for c in ["bend_radius_factor", "bend_angle_deg", "bend_direction"] if c in out.columns]

    # Round clock position to nearest whole number
    out[clock_col] = out[clock_col].apply(parse_clock_to_int).astype("Int64")

    # Normalize anomaly flag
    anomaly_flag = out[anomaly_col].apply(parse_bool)
    mask_false = anomaly_flag == False
    mask_true = anomaly_flag == True

    # Count anomalies per joint (overwrites if present)
    anomaly_bool = anomaly_flag.fillna(False).astype(bool)
    out["count_anomaly_by_joint"] = anomaly_bool.groupby(out[joint_col]).transform("sum")

    # Ensure string-assignable dtypes for text overrides
    out[internal_col] = out[internal_col].astype("object")
    for col_name in bend_cols:
        out[col_name] = out[col_name].astype("object")

    # If anomaly is False
    out.loc[mask_false, dist_col] = 0
    out.loc[mask_false, depth_pct_col] = 0
    out.loc[mask_false, metal_depth_col] = 0
    out.loc[mask_false, length_col] = 0
    out.loc[mask_false, width_col] = 0
    out.loc[mask_false, internal_col] = "N/A"

    for col_name in bend_cols:
        blank_mask = mask_false & out[col_name].apply(is_blank)
        out.loc[blank_mask, col_name] = "N/A"

    # If anomaly is True
    def internal_for_true(value):
        return "UNKNOWN" if is_blank(value) else value

    out.loc[mask_true, internal_col] = out.loc[mask_true, internal_col].apply(internal_for_true)

    for col_name in bend_cols:
        out.loc[mask_true, col_name] = "STRAIGHT"

    return out


def build_mockdata(df: pd.DataFrame, filename: str) -> dict:
    out = build_output(df, filename)

    years = pd.to_numeric(out["source_year"], errors="coerce")
    year_values = years.dropna().astype(int).unique().tolist()
    year = year_values[0] if year_values else "data_insufficient"
    min_year = min(year_values) if year_values else "data_insufficient"

    pipeline_length = safe_value(pd.to_numeric(out["log_distance_ft"], errors="coerce").max())

    anomaly_flag = out["is_anomaly"].apply(parse_bool).fillna(False)
    anomalies_df = out.loc[anomaly_flag == True].copy()

    anomalies = []
    for idx, row in anomalies_df.reset_index(drop=True).iterrows():
        depth_percent = row.get("metal_loss_depth_pct")
        if pd.isna(depth_percent) or depth_percent == "data_insufficient":
            depth_percent = row.get("depth_pct")
        score, level, marker_color = severity_from_depth(depth_percent)

        anomaly_year = row.get("source_year", year)
        pipe_color = year_to_color(anomaly_year)

        anomalies.append(
            {
                "id": f"{safe_value(anomaly_year)}_ANO_{int(idx) + 1:03d}",
                "year": safe_value(anomaly_year),
                "distance_ft": safe_value(row.get("log_distance_ft")),
                "type": normalize_event_type(row.get("event")),
                "event_raw": safe_value(row.get("event")),
                "pipe_color": pipe_color,
                "severity_score": score,
                "severity_level": level,
                "marker_color": marker_color,
                "status": "baseline" if anomaly_year == min_year else "run",
                "matched_to": [],
                "metrics": {
                    "depth_percent": safe_value(depth_percent),
                    "length_inches": safe_value(row.get("length_in")),
                    "width_inches": safe_value(row.get("width_in")),
                    "wall_thickness_inches": safe_value(row.get("wall_thickness_in")),
                    "clock_position": clock_label(row.get("clock_position_decimal")),
                    "clock_decimal": safe_value(row.get("clock_position_decimal")),
                },
                "location": {
                    "joint_number": safe_value(row.get("joint_number")),
                    "joint_length_ft": safe_value(row.get("joint_length_ft")),
                    "distance_to_upstream_weld_ft": safe_value(row.get("dist_to_upstream_weld_ft")),
                    "elevation_ft": safe_value(row.get("elevation_ft")),
                },
            }
        )

    weld_rows = out.copy()
    if "event" in weld_rows.columns:
        event_norm = weld_rows["event"].astype(str).str.lower()
        weld_mask = event_norm.str.contains("girth") & event_norm.str.contains("weld")
        if weld_mask.any():
            weld_rows = weld_rows.loc[weld_mask].copy()
        else:
            weld_rows = pd.DataFrame()

    girth_welds = []
    if not weld_rows.empty:
        for _, row in weld_rows.iterrows():
            girth_welds.append(
                {
                    "joint_number": safe_value(row.get("joint_number")),
                    "distance_ft": safe_value(row.get("log_distance_ft")),
                    "joint_length_ft": safe_value(row.get("joint_length_ft")),
                }
            )
    else:
        approx = out[["joint_number", "joint_length_ft", "log_distance_ft", "dist_to_upstream_weld_ft"]].copy()
        approx["log_distance_ft"] = pd.to_numeric(approx["log_distance_ft"], errors="coerce")
        approx["dist_to_upstream_weld_ft"] = pd.to_numeric(approx["dist_to_upstream_weld_ft"], errors="coerce")
        approx = approx.dropna(subset=["joint_number", "log_distance_ft", "dist_to_upstream_weld_ft"])
        approx = approx[approx["dist_to_upstream_weld_ft"] != 0]
        if not approx.empty:
            approx["distance_ft"] = approx["log_distance_ft"] - approx["dist_to_upstream_weld_ft"]
            grouped = approx.groupby("joint_number", dropna=False)
            for joint, group in grouped:
                girth_welds.append(
                    {
                        "joint_number": safe_value(joint),
                        "distance_ft": safe_value(group["distance_ft"].median()),
                        "joint_length_ft": safe_value(group["joint_length_ft"].iloc[0]),
                    }
                )
        else:
            for joint, group in out.groupby("joint_number", dropna=False):
                girth_welds.append(
                    {
                        "joint_number": safe_value(joint),
                        "distance_ft": "data_insufficient",
                        "joint_length_ft": safe_value(group["joint_length_ft"].iloc[0]),
                    }
                )

    payload = {
        "project": {
            "id": "proj_upload_001",
            "pipeline_length_ft": pipeline_length,
        },
        "reference": {
            "id": "ref_001",
            "filename": filename or "uploaded",
            "year": safe_value(year),
            "run_date": "data_insufficient",
            "pipe_color": year_to_color(year),
            "pipe_style": "solid",
            "anomaly_count": len(anomalies),
            "weld_count": len(girth_welds),
        },
        "comparisons": [],
        "anomalies": anomalies,
        "girth_welds": girth_welds,
    }

    return payload


class GrowthRequest(BaseModel):
    start_ft: float
    end_ft: float


_growth_assets = {
    "model": None,
    "meta": None,
    "data": None,
}


def load_growth_assets():
    if _growth_assets["model"] is None:
        if not GROWTH_MODEL_PATH.exists():
            raise HTTPException(status_code=500, detail="Growth model file not found.")
        _growth_assets["model"] = load(GROWTH_MODEL_PATH)

    if _growth_assets["meta"] is None:
        if not GROWTH_META_PATH.exists():
            raise HTTPException(status_code=500, detail="Growth model metadata not found.")
        with GROWTH_META_PATH.open("r", encoding="utf-8") as f:
            _growth_assets["meta"] = json.load(f)

    if _growth_assets["data"] is None:
        data_path = GROWTH_DATA_PATH if GROWTH_DATA_PATH.exists() else GROWTH_DATA_FALLBACK
        if not data_path.exists():
            raise HTTPException(status_code=500, detail="Growth rate dataset not found.")
        _growth_assets["data"] = pd.read_csv(data_path)

    return _growth_assets["model"], _growth_assets["meta"], _growth_assets["data"]


def build_feature_rows(df: pd.DataFrame, meta: dict, start_ft: float, end_ft: float):
    feature_cols = meta["feature_columns"]
    numeric_cols = meta["numeric_columns"]
    categorical_cols = meta["categorical_columns"]
    numeric_medians = meta["numeric_medians"]
    categorical_modes = meta["categorical_modes"]

    work = df.copy()
    for col in numeric_cols:
        if col in work.columns:
            work[col] = pd.to_numeric(work[col], errors="coerce")
    if "source_year" in work.columns:
        work["source_year"] = pd.to_numeric(work["source_year"], errors="coerce")
    if "log_distance_ft" in work.columns:
        work["log_distance_ft"] = pd.to_numeric(work["log_distance_ft"], errors="coerce")
    if "is_anomaly" in work.columns:
        work["is_anomaly"] = work["is_anomaly"].apply(parse_bool)

    years = sorted(work["source_year"].dropna().unique().tolist())
    rows = []
    stats = []

    for year in years:
        year_df = work[(work["source_year"] == year) & (work["log_distance_ft"] >= start_ft) & (work["log_distance_ft"] <= end_ft)]
        if "is_anomaly" in year_df.columns:
            year_df = year_df[year_df["is_anomaly"] == True]

        row = {}
        for col in numeric_cols:
            if col == "source_year":
                row[col] = year
                continue

            if col == "log_distance_ft":
                value = year_df[col].median() if not year_df.empty else (start_ft + end_ft) / 2
            else:
                value = year_df[col].median() if col in year_df.columns and not year_df.empty else None

            if value is None or pd.isna(value):
                value = numeric_medians.get(col, 0)

            row[col] = value

        for col in categorical_cols:
            value = None
            if col in year_df.columns and not year_df.empty:
                mode = year_df[col].mode(dropna=True)
                if not mode.empty:
                    value = mode.iloc[0]
            if value is None or (isinstance(value, str) and value.strip() == "") or pd.isna(value):
                value = categorical_modes.get(col, "data_insufficient")
            row[col] = value

        rows.append({col: row.get(col) for col in feature_cols})
        stats.append({"year": year, "rows_used": int(len(year_df))})

    return pd.DataFrame(rows), stats


@app.post("/convert")
async def convert_file(file: UploadFile = File(...), sheet: Optional[str] = None):
    df = read_input_file(file, sheet)
    output_df = build_output(df, file.filename or "uploaded")

    buffer = io.StringIO()
    output_df.to_csv(buffer, index=False)
    buffer.seek(0)

    output_name = f"converted_{Path(file.filename or 'file').stem}.csv"
    headers = {"Content-Disposition": f"attachment; filename={output_name}"}
    return StreamingResponse(buffer, media_type="text/csv", headers=headers)


@app.post("/convert/mock")
async def convert_file_mock(file: UploadFile = File(...), sheet: Optional[str] = None):
    df = read_input_file(file, sheet)
    payload = build_mockdata(df, file.filename or "uploaded")
    return JSONResponse(payload)


@app.post("/predict/growth")
async def predict_growth(req: GrowthRequest):
    if req.start_ft >= req.end_ft:
        raise HTTPException(status_code=400, detail="start_ft must be less than end_ft.")

    model, meta, data = load_growth_assets()

    feature_df, stats = build_feature_rows(data, meta, req.start_ft, req.end_ft)
    predictions = model.predict(feature_df).tolist()

    response = []
    for idx, stat in enumerate(stats):
        response.append(
            {
                "year": int(stat["year"]),
                "predicted_depth_pct": float(predictions[idx]),
                "rows_used": stat["rows_used"],
            }
        )

    # Compute growth rates between years
    response_sorted = sorted(response, key=lambda x: x["year"])
    growth_rates = []
    for i in range(1, len(response_sorted)):
        prev = response_sorted[i - 1]
        curr = response_sorted[i]
        year_diff = curr["year"] - prev["year"]
        if year_diff <= 0:
            continue
        rate = (curr["predicted_depth_pct"] - prev["predicted_depth_pct"]) / year_diff
        growth_rates.append(
            {
                "from_year": prev["year"],
                "to_year": curr["year"],
                "rate_pct_per_year": float(rate),
            }
        )

    print("Growth prediction request")
    print(f"  Range: {req.start_ft} to {req.end_ft}")
    for item in response_sorted:
        print(f"  Year {item['year']}: predicted depth_pct={item['predicted_depth_pct']:.4f} (rows={item['rows_used']})")
    metrics = meta.get("metrics", {})
    if metrics:
        print(f"  Model metrics: MAE={metrics.get('mae'):.4f}, RMSE={metrics.get('rmse'):.4f}, R2={metrics.get('r2'):.4f}")

    return JSONResponse(
        {
            "range_ft": {"start": req.start_ft, "end": req.end_ft},
            "predictions": response_sorted,
            "growth_rates": growth_rates,
            "model_metrics": metrics,
        }
    )


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
