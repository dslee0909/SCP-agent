"""
Build wafer-level training tables from realtime JSONL logs.

Input:
    data/realtime_dataset/sensor_samples.jsonl
    data/realtime_dataset/wafermap_records.jsonl

Output:
    data/processed/realtime_training_dataset.csv

The table is one row per run/chamber/wafer. Sensor streams are aggregated into
process-window features and joined with wafer-map labels when available.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET_DIR = ROOT / "data" / "realtime_dataset"
DEFAULT_OUTPUT = ROOT / "data" / "processed" / "realtime_training_dataset.csv"

SENSOR_KEYS = [
    "rf_power",
    "bias_power",
    "pressure",
    "chuck_temp_center",
    "chuck_temp_edge",
    "gas_flow_cl2",
    "gas_flow_ar",
    "rf_reflected_power",
    "endpoint_signal",
]


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig") as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                print(f"[warn] skip malformed JSON in {path.name}:{line_no}: {exc}")
    return records


def mode(values: Iterable[Any]) -> Any:
    clean = [v for v in values if v is not None and not (isinstance(v, float) and np.isnan(v))]
    if not clean:
        return None
    return Counter(clean).most_common(1)[0][0]


def safe_float(value: Any) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def sensor_stats(values: list[float], setpoints: list[float]) -> dict[str, float | None]:
    if not values:
        return {
            "mean": None,
            "std": None,
            "min": None,
            "max": None,
            "first": None,
            "last": None,
            "delta": None,
            "mean_abs_dev": None,
            "max_abs_dev": None,
            "last_dev": None,
        }

    arr = np.array(values, dtype=float)
    result = {
        "mean": float(np.mean(arr)),
        "std": float(np.std(arr, ddof=0)),
        "min": float(np.min(arr)),
        "max": float(np.max(arr)),
        "first": float(arr[0]),
        "last": float(arr[-1]),
        "delta": float(arr[-1] - arr[0]),
        "mean_abs_dev": None,
        "max_abs_dev": None,
        "last_dev": None,
    }

    if setpoints:
        sp = np.array(setpoints, dtype=float)
        n = min(len(arr), len(sp))
        if n > 0:
            dev = arr[:n] - sp[:n]
            result["mean_abs_dev"] = float(np.mean(np.abs(dev)))
            result["max_abs_dev"] = float(np.max(np.abs(dev)))
            result["last_dev"] = float(dev[-1])

    return result


def flatten_sensor_records(records: list[dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for rec in records:
        sensors = rec.get("sensors") or {}
        setpoints = rec.get("setpoints") or {}
        row = {
            "run_id": rec.get("run_id"),
            "timestamp": rec.get("timestamp"),
            "received_at": rec.get("received_at"),
            "tool_id": rec.get("tool_id"),
            "chamber_id": rec.get("chamber_id"),
            "lot_id": rec.get("lot_id"),
            "wafer_id": rec.get("wafer_id"),
            "recipe_id": rec.get("recipe_id"),
            "step_id": rec.get("step_id"),
            "step_name": rec.get("step_name"),
            "step_elapsed_s": rec.get("step_elapsed_s"),
            "step_duration_s": rec.get("step_duration_s"),
            "scenario": rec.get("scenario"),
            "status": rec.get("status"),
            "anomaly_count": len(rec.get("anomalies") or []),
        }
        for key in SENSOR_KEYS:
            row[key] = safe_float(sensors.get(key))
            row[f"{key}_setpoint"] = safe_float(setpoints.get(key))
        rows.append(row)
    return pd.DataFrame(rows)


def build_sensor_features(sensor_df: pd.DataFrame) -> pd.DataFrame:
    if sensor_df.empty:
        return pd.DataFrame()

    sensor_df = sensor_df.copy()
    sensor_df["timestamp"] = pd.to_datetime(sensor_df["timestamp"], errors="coerce", utc=True)
    sensor_df = sensor_df.sort_values(["run_id", "chamber_id", "wafer_id", "timestamp"])

    group_cols = ["run_id", "chamber_id", "wafer_id"]
    rows = []
    for (run_id, chamber_id, wafer_id), grp in sensor_df.groupby(group_cols, dropna=False):
        statuses = grp["status"].fillna("normal").tolist()
        step_counts = grp["step_name"].fillna("UNKNOWN").value_counts(normalize=True)
        row: dict[str, Any] = {
            "run_id": run_id,
            "chamber_id": chamber_id,
            "wafer_id": wafer_id,
            "lot_id": mode(grp["lot_id"]),
            "tool_id": mode(grp["tool_id"]),
            "recipe_id": mode(grp["recipe_id"]),
            "scenario": mode(grp["scenario"]),
            "process_start_time": grp["timestamp"].min().isoformat() if grp["timestamp"].notna().any() else None,
            "process_end_time": grp["timestamp"].max().isoformat() if grp["timestamp"].notna().any() else None,
            "sample_count": int(len(grp)),
            "anomaly_sample_count": int(sum(s == "anomaly" for s in statuses)),
            "warning_sample_count": int(sum(s == "warning" for s in statuses)),
            "abnormal_sample_count": int(sum(s in ("warning", "anomaly") for s in statuses)),
            "anomaly_count_sum": int(grp["anomaly_count"].fillna(0).sum()),
        }
        row["warning_ratio"] = row["warning_sample_count"] / max(1, row["sample_count"])
        row["anomaly_ratio"] = row["anomaly_sample_count"] / max(1, row["sample_count"])
        row["abnormal_ratio"] = row["abnormal_sample_count"] / max(1, row["sample_count"])

        for step_name in ["IDLE", "GAS_STABILIZE", "PLASMA_IGNITION", "MAIN_ETCH", "OVER_ETCH", "PURGE"]:
            row[f"step_frac_{step_name.lower()}"] = float(step_counts.get(step_name, 0.0))

        for sensor in SENSOR_KEYS:
            values = [v for v in grp[sensor].tolist() if pd.notna(v)]
            setpoints = [v for v in grp[f"{sensor}_setpoint"].tolist() if pd.notna(v)]
            stats = sensor_stats(values, setpoints)
            for stat_name, stat_value in stats.items():
                row[f"{sensor}_{stat_name}"] = stat_value

        rows.append(row)

    return pd.DataFrame(rows)


def build_label_table(records: list[dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for rec in records:
        defect_type = rec.get("defect_type") or rec.get("failure_type") or "none"
        rows.append({
            "run_id": rec.get("run_id"),
            "chamber_id": rec.get("chamber_id"),
            "wafer_id": rec.get("wafer_id"),
            "label_defect_type": defect_type,
            "label_is_defect": defect_type != "none",
            "label_defect_rate": safe_float(rec.get("defect_rate")),
            "map_file": rec.get("map_file"),
            "inspection_time": rec.get("inspection_time") or rec.get("timestamp"),
            "linked_sensor_summary": json.dumps(rec.get("linked_sensor_summary") or {}, ensure_ascii=False),
        })
    labels = pd.DataFrame(rows)
    if labels.empty:
        return labels
    labels = labels.drop_duplicates(["run_id", "chamber_id", "wafer_id"], keep="last")
    return labels


def build_training_dataset(dataset_dir: Path, output: Path, min_samples: int) -> pd.DataFrame:
    sensor_records = read_jsonl(dataset_dir / "sensor_samples.jsonl")
    wafer_records = read_jsonl(dataset_dir / "wafermap_records.jsonl")

    sensor_df = flatten_sensor_records(sensor_records)
    features = build_sensor_features(sensor_df)
    labels = build_label_table(wafer_records)

    if features.empty:
        output.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame().to_csv(output, index=False)
        return pd.DataFrame()

    if min_samples > 1:
        features = features[features["sample_count"] >= min_samples].copy()

    if labels.empty:
        dataset = features.copy()
        dataset["label_available"] = False
        dataset["label_defect_type"] = None
        dataset["label_is_defect"] = None
        dataset["label_defect_rate"] = None
        dataset["map_file"] = None
        dataset["inspection_time"] = None
    else:
        dataset = features.merge(labels, on=["run_id", "chamber_id", "wafer_id"], how="left")
        dataset["label_available"] = dataset["label_defect_type"].notna()

    label_cols = [
        "label_available",
        "label_is_defect",
        "label_defect_type",
        "label_defect_rate",
        "map_file",
        "inspection_time",
    ]
    front_cols = [
        "run_id",
        "chamber_id",
        "wafer_id",
        "lot_id",
        "tool_id",
        "recipe_id",
        "scenario",
        "process_start_time",
        "process_end_time",
        "sample_count",
    ]
    ordered = front_cols + label_cols + [c for c in dataset.columns if c not in set(front_cols + label_cols)]
    dataset = dataset[ordered]

    output.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(output, index=False)
    return dataset


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build realtime wafer-level training dataset")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--min-samples", type=int, default=1)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    dataset = build_training_dataset(args.dataset_dir, args.output, args.min_samples)
    labeled = int(dataset["label_available"].sum()) if "label_available" in dataset else 0
    print(f"[dataset] rows={len(dataset)} labeled={labeled} output={args.output}")


if __name__ == "__main__":
    main()
