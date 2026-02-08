import json
import math
import re
from pathlib import Path

import pandas as pd
from joblib import dump
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

BASE_DIR = Path('d:/TIDAL26')
DATA_DIR = BASE_DIR / 'originalData'
OUTPUT_PATH = BASE_DIR / 'ML Models' / 'test_growth_rate_file.csv'
MODEL_PATH = BASE_DIR / 'ML Models' / 'growth_rate_model.pkl'
MODEL_META_PATH = BASE_DIR / 'ML Models' / 'growth_rate_model_meta.json'

INPUT_FILES = {
    2007: DATA_DIR / 'ILIDataV2_2007.xlsx',
    2015: DATA_DIR / 'ILIDataV2_2015.xlsx',
    2022: DATA_DIR / 'ILIDataV2_2022.xlsx',
}

OUTPUT_COLUMNS = [
    'source_year',
    'joint_number',
    'joint_length_ft',
    'wall_thickness_in',
    'dist_to_upstream_weld_ft',
    'dist_to_downstream_weld_ft',
    'log_distance_ft',
    'clock_position_decimal',
    'event',
    'is_internal',
    'is_anomaly',
    'depth_pct',
    'depth_in',
    'length_in',
    'width_in',
    'elevation_ft',
    'anomalies_per_joint',
    'tool_velocity_ft_s',
    'mop_psi',
    'smys_psi',
    'pdesign_psi',
    'evaluation_pressure_psi',
    'pipe_type',
    'pipe_diameter_in',
    'seam_position',
    'distance_to_seam_weld_in',
    'depth_with_tolerance_pct',
    'dimension_classification',
    'metal_loss_depth_tolerance_pct',
    'dent_depth_pct',
    'dent_depth_in',
    'magnetization_level',
    'length_tolerance_in',
    'width_tolerance_in',
    'bend_radius_factor',
    'bend_angle_deg',
    'bend_direction',
]

# Feature set focused on operational/environmental signals + location context
FEATURE_COLUMNS = [
    'source_year',
    'joint_number',
    'joint_length_ft',
    'wall_thickness_in',
    'dist_to_upstream_weld_ft',
    'dist_to_downstream_weld_ft',
    'log_distance_ft',
    'clock_position_decimal',
    'elevation_ft',
    'tool_velocity_ft_s',
    'mop_psi',
    'smys_psi',
    'pdesign_psi',
    'evaluation_pressure_psi',
    'pipe_diameter_in',
    'distance_to_seam_weld_in',
    'event',
    'is_internal',
    'pipe_type',
    'seam_position',
    'dimension_classification',
    'bend_direction',
]

TARGET_COLUMN = 'depth_pct'

ALIASES = {
    'joint_number': ['j. no.', 'joint number', 'joint_number', 'j_no'],
    'joint_length_ft': ['j. len [ft]', 'joint length [ft]', 'joint_length_ft', 'j_len_ft'],
    'wall_thickness_in': ['t [in]', 'wt [in]', 'wall_thickness_in', 'wall thickness in', 'wt_in'],
    'dist_to_upstream_weld_ft': ['to u/s w. [ft]', 'distance to u/s gw [ft]', 'dist_to_upstream_weld_ft', 'distance_to_us_weld_ft'],
    'dist_to_downstream_weld_ft': ['to d/s w. [ft]', 'distance to d/s gw [ft]', 'dist_to_downstream_weld_ft', 'distance_to_ds_weld_ft'],
    'log_distance_ft': ['log dist. [ft]', 'log dist [ft]', 'log_distance_ft', 'log distance ft', 'ili wheel count [ft.]', 'ili wheel count [ft]'],
    'clock_position_decimal': ["o'clock", "o'clock [hh:mm]", 'clock_position_decimal', 'clock position'],
    'event': ['event', 'event description'],
    'depth_pct': ['depth [%]', 'metal loss depth [%]', 'metal_loss_depth_pct', 'depth_pct'],
    'depth_in': ['depth [in]', 'metal loss depth [in]', 'metal_loss_depth_in', 'depth_in'],
    'length_in': ['length [in]', 'length_in'],
    'width_in': ['width [in]', 'width_in'],
    'elevation_ft': ['height [ft]', 'elevation [ft]', 'elevation_ft'],
    'is_internal': ['internal', 'id/od', 'is_internal'],
    'tool_velocity_ft_s': ['tool velocity [ft/s]'],
    'mop_psi': ['mop [psi]'],
    'smys_psi': ['smys [psi]'],
    'pdesign_psi': ['pdesign [psi]'],
    'evaluation_pressure_psi': ['evaluation pressure [psi]'],
    'pipe_type': ['pipe type', 'seam type'],
    'pipe_diameter_in': ['pipe diameter (o.d.) [in.]', 'pipe diameter (o.d.) [in]'],
    'seam_position': ['seam position (tfi)', 'seam position [hh:mm]'],
    'distance_to_seam_weld_in': ['distance to seam weld [in]'],
    'depth_with_tolerance_pct': ['metal loss depth + tolerance [%]'],
    'dimension_classification': ['dimension classification'],
    'metal_loss_depth_tolerance_pct': ['metal loss depth tolerance [%]'],
    'dent_depth_pct': ['dent depth [%]'],
    'dent_depth_in': ['dent depth [in]'],
    'magnetization_level': ['magnetization level [ka/m] for mfl survey or actual wt [in] for ut survey'],
    'length_tolerance_in': ['length tolerance [in]'],
    'width_tolerance_in': ['width tolerance [in]'],
    'bend_radius_factor': ['bend_radius_factor'],
    'bend_angle_deg': ['bend_angle_deg'],
    'bend_direction': ['bend_direction'],
}

NON_ANOMALY_KEYWORDS = {
    'valve', 'weld', 'girth', 'marker', 'fitting', 'casing', 'station', 'tee', 'elbow', 'reducer'
}
ANOMALY_KEYWORDS = {'metal', 'corrosion', 'dent', 'crack', 'cluster', 'anomaly', 'loss'}


def normalize_column(name: str) -> str:
    name = name.replace('\n', ' ').strip().lower()
    name = re.sub(r'\([^)]*\)', '', name)
    name = re.sub(r'[^a-z0-9]+', '_', name)
    return name.strip('_')


def first_match(columns_map: dict[str, str], candidates: list[str]):
    for candidate in candidates:
        key = normalize_column(candidate)
        if key in columns_map:
            return columns_map[key]
    return None


def to_numeric(series: pd.Series):
    return pd.to_numeric(series, errors='coerce')


def parse_clock_to_float(value):
    if pd.isna(value):
        return pd.NA
    s = str(value).strip()
    if not s:
        return pd.NA
    if ':' in s:
        parts = s.split(':')
        if len(parts) >= 2:
            try:
                hours = float(re.sub(r'[^0-9+\-.]', '', parts[0]))
                minutes = float(re.sub(r'[^0-9+\-.]', '', parts[1]))
                return hours + minutes / 60.0
            except ValueError:
                pass
    match = re.search(r'[-+]?\d*\.?\d+', s)
    if not match:
        return pd.NA
    return float(match.group())


def round_half_away_from_zero(value):
    if pd.isna(value):
        return pd.NA
    x = float(value)
    if x >= 0:
        return int(math.floor(x + 0.5))
    return int(math.ceil(x - 0.5))


def normalize_internal(value):
    if pd.isna(value):
        return pd.NA
    s = str(value).strip().lower()
    if not s:
        return pd.NA
    if s in {'id', 'i', 'internal', 'int', 'inside', 'true', 't', '1', 'yes', 'y'}:
        return 'ID'
    if s in {'od', 'o', 'external', 'ext', 'outside', 'false', 'f', '0', 'no', 'n'}:
        return 'OD'
    return value


def infer_is_anomaly(df: pd.DataFrame):
    event = df['event'].astype(str).str.lower()
    depth_pct = to_numeric(df['depth_pct'])
    depth_in = to_numeric(df['depth_in'])
    length_in = to_numeric(df['length_in'])
    width_in = to_numeric(df['width_in'])

    size_flag = (depth_pct > 0) | (depth_in > 0) | (length_in > 0) | (width_in > 0)

    anomaly_keyword = event.apply(
        lambda x: any(k in x for k in ANOMALY_KEYWORDS) if x and x != 'nan' else False
    )
    non_anomaly_keyword = event.apply(
        lambda x: any(k in x for k in NON_ANOMALY_KEYWORDS) if x and x != 'nan' else False
    )

    return (size_flag | anomaly_keyword) & (~non_anomaly_keyword)


def load_sheet(path: Path, preferred_sheet: str | None) -> pd.DataFrame:
    xls = pd.ExcelFile(path)
    if preferred_sheet and preferred_sheet in xls.sheet_names:
        return pd.read_excel(xls, sheet_name=preferred_sheet)
    for name in xls.sheet_names:
        if str(name).strip().lower() != 'summary':
            return pd.read_excel(xls, sheet_name=name)
    return pd.read_excel(xls, sheet_name=xls.sheet_names[0])


def map_year_df(df: pd.DataFrame, year: int) -> pd.DataFrame:
    columns_map = {normalize_column(col): col for col in df.columns}

    mapped = pd.DataFrame()

    for target in OUTPUT_COLUMNS:
        if target in {'source_year', 'is_anomaly', 'anomalies_per_joint'}:
            continue
        col = first_match(columns_map, ALIASES.get(target, [target]))
        mapped[target] = df[col] if col else pd.NA

    mapped['source_year'] = year

    # Ensure joint_number is fully populated by carrying forward/backward values
    mapped['joint_number'] = to_numeric(mapped['joint_number'])
    mapped['joint_number'] = mapped['joint_number'].ffill().bfill().fillna(0)
    # Keep as Int64 if values are integer-like after fill, else keep float
    non_null = mapped['joint_number'].dropna()
    if (non_null % 1 == 0).all():
        mapped['joint_number'] = mapped['joint_number'].astype('Int64')

    # Normalize is_internal to ID/OD when possible
    mapped['is_internal'] = mapped['is_internal'].apply(normalize_internal)

    # Clock position to nearest whole number
    clock_float = mapped['clock_position_decimal'].apply(parse_clock_to_float)
    mapped['clock_position_decimal'] = clock_float.apply(round_half_away_from_zero).astype('Int64')

    # Derive is_anomaly when missing
    mapped['is_anomaly'] = infer_is_anomaly(mapped)

    # Count anomalies per joint
    anomaly_bool = mapped['is_anomaly'].fillna(False).astype(bool)
    mapped['anomalies_per_joint'] = anomaly_bool.groupby(mapped['joint_number']).transform('sum')

    # Cleaning rules (union of prior scripts)
    mask_false = mapped['is_anomaly'] == False
    mask_true = mapped['is_anomaly'] == True

    mapped.loc[mask_false, 'dist_to_upstream_weld_ft'] = 0
    if 'dist_to_downstream_weld_ft' in mapped.columns:
        mapped.loc[mask_false & mapped['dist_to_downstream_weld_ft'].isna(), 'dist_to_downstream_weld_ft'] = 0

    mapped.loc[mask_false, 'depth_pct'] = 0
    mapped.loc[mask_false, 'depth_in'] = 0
    mapped.loc[mask_false, 'length_in'] = 0
    mapped.loc[mask_false, 'width_in'] = 0
    mapped.loc[mask_false, 'is_internal'] = 'N/A'

    for col in ['bend_radius_factor', 'bend_angle_deg', 'bend_direction']:
        if col in mapped.columns:
            blank_mask = mask_false & mapped[col].astype(str).str.strip().eq('')
            mapped.loc[blank_mask, col] = 'N/A'

    def internal_for_true(value):
        if pd.isna(value) or str(value).strip() == '':
            return 'UNKNOWN'
        return value

    mapped.loc[mask_true, 'is_internal'] = mapped.loc[mask_true, 'is_internal'].apply(internal_for_true)

    for col in ['bend_radius_factor', 'bend_angle_deg', 'bend_direction']:
        if col in mapped.columns:
            mapped.loc[mask_true, col] = 'STRAIGHT'

    return mapped[OUTPUT_COLUMNS]


def build_training_frame(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = df.copy()
    cleaned['source_year'] = to_numeric(cleaned['source_year'])
    cleaned[TARGET_COLUMN] = to_numeric(cleaned[TARGET_COLUMN])

    # Focus on anomaly rows with valid target
    cleaned = cleaned[cleaned['is_anomaly'] == True].copy()
    cleaned = cleaned[cleaned[TARGET_COLUMN].notna()].copy()

    return cleaned


def train_model(df: pd.DataFrame):
    train_df = build_training_frame(df)

    feature_cols = [col for col in FEATURE_COLUMNS if col in train_df.columns]
    if TARGET_COLUMN not in train_df.columns:
        raise KeyError(f'Missing target column: {TARGET_COLUMN}')

    X = train_df[feature_cols].copy().replace({pd.NA: None})
    y = pd.to_numeric(train_df[TARGET_COLUMN], errors='coerce')
    mask = y.notna()
    X = X.loc[mask].copy()
    y = y.loc[mask].copy()

    # Identify categorical vs numeric features
    categorical_cols = [c for c in feature_cols if X[c].dtype == 'object']
    numeric_cols = [c for c in feature_cols if c not in categorical_cols]

    for col in numeric_cols:
        X[col] = to_numeric(X[col])

    for col in categorical_cols:
        X[col] = X[col].astype('object')

    # Prepare preprocessing
    numeric_transformer = Pipeline(
        steps=[
            ('imputer', SimpleImputer(strategy='median')),
            ('scaler', StandardScaler()),
        ]
    )
    categorical_transformer = Pipeline(
        steps=[
            ('imputer', SimpleImputer(strategy='most_frequent')),
            ('onehot', OneHotEncoder(handle_unknown='ignore', sparse_output=False)),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ('num', numeric_transformer, numeric_cols),
            ('cat', categorical_transformer, categorical_cols),
        ],
        remainder='drop',
    )

    model = GradientBoostingRegressor(random_state=42)

    pipeline = Pipeline(
        steps=[
            ('preprocessor', preprocessor),
            ('model', model),
        ]
    )

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    mae = mean_absolute_error(y_test, y_pred)
    rmse = mean_squared_error(y_test, y_pred) ** 0.5
    r2 = r2_score(y_test, y_pred)

    print('Model training metrics')
    print(f'  MAE : {mae:.4f}')
    print(f'  RMSE: {rmse:.4f}')
    print(f'  R2  : {r2:.4f}')

    # Save model
    dump(pipeline, MODEL_PATH)

    # Save metadata for API usage
    numeric_medians = X[numeric_cols].median().to_dict()
    categorical_modes = {}
    for col in categorical_cols:
        mode_series = X[col].mode(dropna=True)
        categorical_modes[col] = mode_series.iloc[0] if not mode_series.empty else 'data_insufficient'

    meta = {
        'feature_columns': feature_cols,
        'numeric_columns': numeric_cols,
        'categorical_columns': categorical_cols,
        'numeric_medians': numeric_medians,
        'categorical_modes': categorical_modes,
        'metrics': {'mae': mae, 'rmse': rmse, 'r2': r2},
    }

    with MODEL_META_PATH.open('w', encoding='utf-8') as f:
        json.dump(meta, f, indent=2)


def main():
    frames = []
    for year, path in INPUT_FILES.items():
        if not path.exists():
            raise FileNotFoundError(f'Missing input file: {path}')
        df = load_sheet(path, str(year))
        frames.append(map_year_df(df, year))

    combined = pd.concat(frames, ignore_index=True)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        combined.to_csv(OUTPUT_PATH, index=False)
    except PermissionError:
        fallback = OUTPUT_PATH.with_name('test_growth_rate_file_new.csv')
        combined.to_csv(fallback, index=False)
        print(f'Permission denied writing {OUTPUT_PATH}. Wrote {fallback} instead.')

    train_model(combined)


if __name__ == '__main__':
    main()
