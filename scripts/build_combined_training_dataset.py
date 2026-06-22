"""
Build a combined FDC training table from historical dummy data and realtime logs.

Historical data gives a broad labeled base dataset. Realtime data adds the
online simulation/agent loop records. The output keeps the same wafer-level
feature schema used by scripts/train_fdc_baseline.py.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from build_training_dataset import (
    DEFAULT_DATASET_DIR,
    SENSOR_KEYS,
    build_training_dataset,
    sensor_stats,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SENSOR_CSV = ROOT / "data" / "semiconductor_final_data.csv"
DEFAULT_META_CSV = ROOT / "data" / "wafer_map_metadata.csv"
DEFAULT_REALTIME_OUTPUT = ROOT / "data" / "processed" / "realtime_training_dataset.csv"
DEFAULT_OUTPUT = ROOT / "data" / "processed" / "combined_training_dataset.csv"

HISTORICAL_SENSOR_MAP = {
    "rf_power": "rf_power",
    "pressure": "pressure",
    "chuck_temp_center": "chuck_temp_center",
    "chuck_temp_edge": "chuck_temp_edge",
    "gas_flow_cl2": "gas_flow_cl2",
    "gas_flow_ar": "gas_flow_ar",
}


def mode_or_none(series: pd.Series) -> Any:
    clean = series.dropna()
    if clean.empty:
        return None
    return clean.mode().iloc[0] if not clean.mode().empty else clean.iloc[0]


def historical_baselines(df: pd.DataFrame) -> dict[str, dict[str, float]]:
    normal = df[df["failure_type"].fillna("none") == "none"].copy()
    if normal.empty:
        normal = df
    baselines: dict[str, dict[str, float]] = {}
    for chamber_id, grp in normal.groupby("chamber_id"):
        baselines[chamber_id] = {}
        for sensor, col in HISTORICAL_SENSOR_MAP.items():
            if col in grp:
                baselines[chamber_id][sensor] = float(grp[col].median())
    return baselines


def historical_row(row: pd.Series, baselines: dict[str, dict[str, float]]) -> dict[str, Any]:
    chamber_id = row["chamber_id"]
    defect_type = row.get("failure_type", "none") or "none"
    record: dict[str, Any] = {
        "run_id": "historical_v1",
        "chamber_id": chamber_id,
        "wafer_id": row["wafer_id"],
        "lot_id": row.get("lot_id"),
        "tool_id": row.get("cluster_id"),
        "recipe_id": row.get("process_step", "ETCH"),
        "scenario": row.get("scenario_type", "historical"),
        "process_start_time": row.get("timestamp"),
        "process_end_time": row.get("timestamp"),
        "sample_count": 1,
        "label_available": True,
        "label_is_defect": defect_type != "none",
        "label_defect_type": defect_type,
        "label_defect_rate": float(row.get("defect_rate", 0.0)),
        "map_file": row.get("map_file"),
        "inspection_time": row.get("timestamp"),
        "data_source": "historical",
        "day": row.get("day"),
        "lots_since_pm": row.get("lots_since_pm"),
        "anomaly_sample_count": 1 if defect_type != "none" else 0,
        "warning_sample_count": 0,
        "abnormal_sample_count": 1 if defect_type != "none" else 0,
        "anomaly_count_sum": 1 if defect_type != "none" else 0,
        "warning_ratio": 0.0,
        "anomaly_ratio": 1.0 if defect_type != "none" else 0.0,
        "abnormal_ratio": 1.0 if defect_type != "none" else 0.0,
        "linked_sensor_summary": json.dumps({}, ensure_ascii=False),
    }

    for step_name in ["IDLE", "GAS_STABILIZE", "PLASMA_IGNITION", "MAIN_ETCH", "OVER_ETCH", "PURGE"]:
        record[f"step_frac_{step_name.lower()}"] = 1.0 if step_name == "MAIN_ETCH" else 0.0

    chamber_baseline = baselines.get(chamber_id, {})
    for sensor in SENSOR_KEYS:
        col = HISTORICAL_SENSOR_MAP.get(sensor)
        value = float(row[col]) if col and col in row and pd.notna(row[col]) else None
        baseline = chamber_baseline.get(sensor)
        stats = sensor_stats([value] if value is not None else [], [baseline] if baseline is not None else [])
        for stat_name, stat_value in stats.items():
            record[f"{sensor}_{stat_name}"] = stat_value

    return record


def build_historical_dataset(sensor_csv: Path, meta_csv: Path) -> pd.DataFrame:
    sensor_df = pd.read_csv(sensor_csv)
    meta_df = pd.read_csv(meta_csv)
    join_cols = ["timestamp", "lot_id", "wafer_id", "chamber_id"]
    meta_cols = join_cols + ["map_file", "failure_type", "defect_rate", "scenario_type", "lots_since_pm"]
    merged = sensor_df.merge(
        meta_df[meta_cols],
        on=join_cols,
        how="left",
        suffixes=("", "_meta"),
    )
    for col in ["failure_type", "defect_rate", "scenario_type", "lots_since_pm"]:
        meta_col = f"{col}_meta"
        if meta_col in merged:
            merged[col] = merged[meta_col].combine_first(merged[col] if col in merged else None)
            merged = merged.drop(columns=[meta_col])

    baselines = historical_baselines(merged)
    rows = [historical_row(row, baselines) for _, row in merged.iterrows()]
    hist = pd.DataFrame(rows)
    hist = hist.drop_duplicates(["run_id", "chamber_id", "wafer_id", "process_start_time"], keep="last")
    return hist


def build_combined_dataset(args: argparse.Namespace) -> pd.DataFrame:
    historical = build_historical_dataset(args.sensor_csv, args.meta_csv)
    realtime = build_training_dataset(args.realtime_dataset_dir, args.realtime_output, args.min_realtime_samples)
    if not realtime.empty:
        realtime = realtime.copy()
        realtime["data_source"] = "realtime"
    combined = pd.concat([historical, realtime], ignore_index=True, sort=False)
    combined["label_available"] = combined["label_available"].fillna(False).astype(bool)
    combined = combined.drop_duplicates(["run_id", "chamber_id", "wafer_id", "process_start_time"], keep="last")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(args.output, index=False)
    return combined


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build historical + realtime FDC training dataset")
    parser.add_argument("--sensor-csv", type=Path, default=DEFAULT_SENSOR_CSV)
    parser.add_argument("--meta-csv", type=Path, default=DEFAULT_META_CSV)
    parser.add_argument("--realtime-dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--realtime-output", type=Path, default=DEFAULT_REALTIME_OUTPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--min-realtime-samples", type=int, default=1)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    df = build_combined_dataset(args)
    labeled = df[df["label_available"]]
    print(f"[combined] rows={len(df)} labeled={len(labeled)} output={args.output}")
    if not labeled.empty:
        print(labeled["label_defect_type"].value_counts().to_string())


if __name__ == "__main__":
    main()
