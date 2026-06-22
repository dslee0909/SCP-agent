"""
Train a small baseline FDC classifier from realtime wafer-level features.

This is intentionally a baseline, not the final model. It proves that the
generated sensor features and wafer-map labels can be joined and used for
supervised learning.
"""

from __future__ import annotations

import argparse
import json
import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "processed" / "combined_training_dataset.csv"
DEFAULT_MODEL_DIR = ROOT / "models" / "fdc_baseline"

DROP_COLUMNS = {
    "run_id",
    "chamber_id",
    "wafer_id",
    "lot_id",
    "tool_id",
    "recipe_id",
    "scenario",
    "process_start_time",
    "process_end_time",
    "label_available",
    "label_is_defect",
    "label_defect_type",
    "label_defect_rate",
    "map_file",
    "inspection_time",
    "linked_sensor_summary",
    "anomaly_sample_count",
    "warning_sample_count",
    "abnormal_sample_count",
    "anomaly_count_sum",
    "warning_ratio",
    "anomaly_ratio",
    "abnormal_ratio",
}


def bool_series(series: pd.Series) -> pd.Series:
    return series.astype(str).str.lower().isin(["true", "1", "yes"])


def load_labeled_data(path: Path, min_samples: int) -> tuple[pd.DataFrame, pd.Series, list[str], pd.DataFrame]:
    df = pd.read_csv(path, low_memory=False)
    if df.empty:
        raise ValueError(f"empty training dataset: {path}")

    labeled = df[bool_series(df["label_available"])].copy()
    if min_samples > 1:
        labeled = labeled[labeled["sample_count"].fillna(0) >= min_samples].copy()
    if labeled.empty:
        raise ValueError("no labeled rows available")

    y = bool_series(labeled["label_is_defect"]).astype(int)
    candidate = labeled.drop(columns=[c for c in DROP_COLUMNS if c in labeled.columns], errors="ignore")
    numeric = candidate.apply(pd.to_numeric, errors="coerce")
    feature_cols = [c for c in numeric.columns if numeric[c].notna().any()]
    if not feature_cols:
        raise ValueError("no numeric feature columns available")
    return numeric[feature_cols], y, feature_cols, labeled


def train_model(x: pd.DataFrame, y: pd.Series, model_type: str, random_state: int) -> Pipeline:
    if model_type == "logistic":
        estimator = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=random_state)
        return Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", estimator),
        ])

    estimator = RandomForestClassifier(
        n_estimators=200,
        max_depth=4,
        min_samples_leaf=1,
        class_weight="balanced",
        random_state=random_state,
    )
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("model", estimator),
    ])


def top_features(model: Pipeline, feature_cols: list[str], model_type: str) -> pd.DataFrame:
    clf = model.named_steps["model"]
    if model_type == "logistic":
        values = np.abs(clf.coef_[0])
    else:
        values = clf.feature_importances_
    rows = [{"feature": f, "importance": float(v)} for f, v in zip(feature_cols, values)]
    return pd.DataFrame(rows).sort_values("importance", ascending=False)


def split_or_train_all(x: pd.DataFrame, y: pd.Series, random_state: int):
    class_counts = y.value_counts()
    can_split = len(y) >= 6 and class_counts.min() >= 2
    if not can_split:
        return x, x, y, y, False
    return (*train_test_split(x, y, test_size=0.35, random_state=random_state, stratify=y), True)


def train(args: argparse.Namespace) -> dict[str, Any]:
    x, y, feature_cols, labeled = load_labeled_data(args.input, args.min_samples)
    class_counts = y.value_counts().sort_index().to_dict()
    if y.nunique() < 2:
        raise ValueError(f"need both normal and defect labels; class_counts={class_counts}")

    x_train, x_test, y_train, y_test, used_holdout = split_or_train_all(x, y, args.random_state)
    model = train_model(x_train, y_train, args.model_type, args.random_state)
    model.fit(x_train, y_train)

    y_pred = model.predict(x_test)
    metrics = {
        "model_type": args.model_type,
        "input": str(args.input),
        "rows_labeled": int(len(labeled)),
        "rows_used": int(len(x)),
        "class_counts": {str(k): int(v) for k, v in class_counts.items()},
        "used_holdout": bool(used_holdout),
        "accuracy": float(accuracy_score(y_test, y_pred)),
        "confusion_matrix": confusion_matrix(y_test, y_pred, labels=[0, 1]).tolist(),
        "classification_report": classification_report(y_test, y_pred, labels=[0, 1], target_names=["normal", "defect"], zero_division=0, output_dict=True),
        "note": "Holdout is disabled when data is too small; metrics then reflect fit sanity only.",
    }

    args.model_dir.mkdir(parents=True, exist_ok=True)
    model_path = args.model_dir / "fdc_baseline.pkl"
    metrics_path = args.model_dir / "metrics.json"
    features_path = args.model_dir / "feature_importance.csv"
    columns_path = args.model_dir / "feature_columns.json"

    with model_path.open("wb") as f:
        pickle.dump(model, f)
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    top_features(model, feature_cols, args.model_type).to_csv(features_path, index=False)
    columns_path.write_text(json.dumps(feature_cols, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[fdc] rows={len(x)} classes={class_counts} accuracy={metrics['accuracy']:.3f} holdout={used_holdout}")
    print(f"[fdc] model={model_path}")
    print(f"[fdc] metrics={metrics_path}")
    print(f"[fdc] importance={features_path}")
    return metrics


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train baseline FDC defect classifier")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--model-type", choices=["random_forest", "logistic"], default="random_forest")
    parser.add_argument("--min-samples", type=int, default=1)
    parser.add_argument("--random-state", type=int, default=42)
    return parser.parse_args()


if __name__ == "__main__":
    train(parse_args())
