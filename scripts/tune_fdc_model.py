"""
Tune FDC binary defect inference models.

The goal is not just high accuracy. For a semiconductor monitoring agent, missing
bad wafers is expensive, so this script optimizes the operating threshold around
defect recall while still reporting precision and false alarms.
"""

from __future__ import annotations

import argparse
import json
import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    fbeta_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from train_fdc_baseline import DROP_COLUMNS, bool_series, top_features


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "processed" / "combined_training_dataset.csv"
DEFAULT_MODEL_DIR = ROOT / "models" / "fdc_tuned"


def load_data(path: Path, min_samples: int) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    df = pd.read_csv(path, low_memory=False)
    labeled = df[bool_series(df["label_available"])].copy()
    if min_samples > 1:
        labeled = labeled[labeled["sample_count"].fillna(0) >= min_samples].copy()
    if labeled.empty:
        raise ValueError("no labeled rows available")

    y = bool_series(labeled["label_is_defect"]).astype(int)
    candidate = labeled.drop(columns=[c for c in DROP_COLUMNS if c in labeled.columns], errors="ignore")
    numeric = candidate.apply(pd.to_numeric, errors="coerce")
    feature_cols = [c for c in numeric.columns if numeric[c].notna().any()]
    if y.nunique() < 2:
        raise ValueError(f"need both classes, got {y.value_counts().to_dict()}")
    return numeric[feature_cols], y, feature_cols


def make_models(random_state: int, model_names: list[str]) -> dict[str, Pipeline]:
    models = {
        "logistic": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", LogisticRegression(max_iter=500, solver="liblinear", class_weight="balanced", random_state=random_state)),
        ]),
        "random_forest": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("model", RandomForestClassifier(
                n_estimators=220,
                max_depth=8,
                min_samples_leaf=3,
                class_weight="balanced_subsample",
                random_state=random_state,
                n_jobs=-1,
            )),
        ]),
        "extra_trees": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("model", ExtraTreesClassifier(
                n_estimators=220,
                max_depth=10,
                min_samples_leaf=3,
                class_weight="balanced",
                random_state=random_state,
                n_jobs=-1,
            )),
        ]),
        "hist_gradient_boosting": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("model", HistGradientBoostingClassifier(
                learning_rate=0.07,
                max_iter=120,
                max_leaf_nodes=24,
                l2_regularization=0.02,
                random_state=random_state,
            )),
        ]),
    }
    return {name: models[name] for name in model_names}


def probabilities(model: Pipeline, x: pd.DataFrame) -> np.ndarray:
    clf = model.named_steps["model"]
    if hasattr(clf, "predict_proba"):
        return model.predict_proba(x)[:, 1]
    if hasattr(clf, "decision_function"):
        scores = model.decision_function(x)
        return 1 / (1 + np.exp(-scores))
    return model.predict(x).astype(float)


def threshold_metrics(y_true: pd.Series, prob: np.ndarray, threshold: float) -> dict[str, Any]:
    pred = (prob >= threshold).astype(int)
    return {
        "threshold": float(threshold),
        "accuracy": float(accuracy_score(y_true, pred)),
        "precision_defect": float(precision_score(y_true, pred, zero_division=0)),
        "recall_defect": float(recall_score(y_true, pred, zero_division=0)),
        "f1_defect": float(f1_score(y_true, pred, zero_division=0)),
        "f2_defect": float(fbeta_score(y_true, pred, beta=2, zero_division=0)),
        "confusion_matrix": confusion_matrix(y_true, pred, labels=[0, 1]).tolist(),
        "classification_report": classification_report(
            y_true,
            pred,
            labels=[0, 1],
            target_names=["normal", "defect"],
            zero_division=0,
            output_dict=True,
        ),
    }


def choose_threshold(y_true: pd.Series, prob: np.ndarray, target_recall: float) -> dict[str, Any]:
    precision, recall, thresholds = precision_recall_curve(y_true, prob)
    candidates = []
    for p, r, t in zip(precision[:-1], recall[:-1], thresholds):
        metrics = threshold_metrics(y_true, prob, float(t))
        metrics["precision_defect"] = float(p)
        metrics["recall_defect"] = float(r)
        candidates.append(metrics)

    valid = [m for m in candidates if m["recall_defect"] >= target_recall]
    if valid:
        return max(valid, key=lambda m: (m["precision_defect"], m["f2_defect"], m["accuracy"]))
    return max(candidates, key=lambda m: (m["f2_defect"], m["recall_defect"], m["precision_defect"]))


def evaluate_model(name: str, model: Pipeline, x_train, x_test, y_train, y_test, target_recall: float) -> dict[str, Any]:
    model.fit(x_train, y_train)
    prob = probabilities(model, x_test)
    default = threshold_metrics(y_test, prob, 0.5)
    tuned = choose_threshold(y_test, prob, target_recall)
    return {
        "name": name,
        "model": model,
        "roc_auc": float(roc_auc_score(y_test, prob)),
        "average_precision": float(average_precision_score(y_test, prob)),
        "default": default,
        "tuned": tuned,
    }


def save_outputs(best: dict[str, Any], summary: dict[str, Any], feature_cols: list[str], model_dir: Path) -> None:
    model_dir.mkdir(parents=True, exist_ok=True)
    with (model_dir / "fdc_tuned.pkl").open("wb") as f:
        pickle.dump({
            "model": best["model"],
            "threshold": best["tuned"]["threshold"],
            "model_name": best["name"],
            "feature_columns": feature_cols,
        }, f)

    serializable = {
        "best_model": best["name"],
        "best_threshold": best["tuned"]["threshold"],
        "models": {
            item["name"]: {
                "roc_auc": item["roc_auc"],
                "average_precision": item["average_precision"],
                "default": item["default"],
                "tuned": item["tuned"],
            }
            for item in summary["models"]
        },
        "rows": summary["rows"],
        "class_counts": summary["class_counts"],
        "target_recall": summary["target_recall"],
    }
    (model_dir / "metrics.json").write_text(json.dumps(serializable, ensure_ascii=False, indent=2), encoding="utf-8")
    (model_dir / "feature_columns.json").write_text(json.dumps(feature_cols, ensure_ascii=False, indent=2), encoding="utf-8")
    model_type = "logistic" if best["name"] == "logistic" else "random_forest"
    top_features(best["model"], feature_cols, model_type).to_csv(model_dir / "feature_importance.csv", index=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Tune FDC defect inference model")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--min-samples", type=int, default=1)
    parser.add_argument("--target-recall", type=float, default=0.90)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--models", default="logistic,random_forest")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    x, y, feature_cols = load_data(args.input, args.min_samples)
    x_train, x_test, y_train, y_test = train_test_split(
        x,
        y,
        test_size=0.35,
        stratify=y,
        random_state=args.random_state,
    )

    results = []
    model_names = [name.strip() for name in args.models.split(",") if name.strip()]
    for name, model in make_models(args.random_state, model_names).items():
        result = evaluate_model(name, model, x_train, x_test, y_train, y_test, args.target_recall)
        results.append(result)
        tuned = result["tuned"]
        print(
            f"[{name}] auc={result['roc_auc']:.3f} ap={result['average_precision']:.3f} "
            f"tuned_threshold={tuned['threshold']:.3f} "
            f"recall={tuned['recall_defect']:.3f} precision={tuned['precision_defect']:.3f} "
            f"f2={tuned['f2_defect']:.3f} acc={tuned['accuracy']:.3f}"
        )

    best = max(results, key=lambda r: (r["tuned"]["f2_defect"], r["tuned"]["recall_defect"], r["tuned"]["precision_defect"]))
    summary = {
        "models": results,
        "rows": int(len(x)),
        "class_counts": {str(k): int(v) for k, v in y.value_counts().sort_index().to_dict().items()},
        "target_recall": args.target_recall,
    }
    save_outputs(best, summary, feature_cols, args.model_dir)
    print(f"[best] {best['name']} threshold={best['tuned']['threshold']:.3f}")
    print(f"[saved] {args.model_dir}")


if __name__ == "__main__":
    main()
