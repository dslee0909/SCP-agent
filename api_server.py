"""
api_server.py — FastAPI 백엔드
HTML 프론트엔드 ↔ FDC/Vision/Orchestrator 연결

실행: python api_server.py  (SCP_Agent 루트에서)
접속: http://localhost:8000
"""

import sys
import json
import logging
import pickle
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

# agents/ 경로 추가
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "agents"))

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
import numpy as np

from fdc_agent    import get_fdc_agent
from vision_agent import get_vision_agent, CLASSES
from orchestrator import Orchestrator, call_ollama, build_prompt, determine_case, load_maintenance_db, DEMO_MODE, generate_demo_report

# ──────────────────────────────────────────────
# 로깅
# ──────────────────────────────────────────────
logging.basicConfig(level=logging.INFO,
                    format="[%(asctime)s][%(levelname)s] %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# FastAPI 앱
# ──────────────────────────────────────────────
app = FastAPI(title="SCP Agent Dashboard API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ──────────────────────────────────────────────
# 전역 에이전트
# ──────────────────────────────────────────────
fdc_agent    = None
vision_agent = None
orchestrator = None
metadata_df  = None
sensor_df    = None
maint_db     = None
fdc_ml_bundle = None
fdc_ml_top_features = []

# ──────────────────────────────────────────────
# 실시간 장비 시뮬레이터 수신 버퍼
# ──────────────────────────────────────────────
REALTIME_WINDOW = 240
realtime_buffers = defaultdict(lambda: deque(maxlen=REALTIME_WINDOW))
realtime_events = deque(maxlen=200)
realtime_wafermaps = deque(maxlen=500)
control_actions = {}
CURRENT_RUN_ID = datetime.now(timezone.utc).strftime("run_%Y%m%d_%H%M%S")
DATASET_DIR = ROOT / "data" / "realtime_dataset"

SENSOR_LIMITS = {
    "rf_power": {"warn_pct": 0.06, "alarm_pct": 0.10},
    "bias_power": {"warn_pct": 0.07, "alarm_pct": 0.12},
    "pressure": {"warn_pct": 0.08, "alarm_pct": 0.14},
    "chuck_temp_center": {"warn_abs": 1.5, "alarm_abs": 2.8},
    "chuck_temp_edge": {"warn_abs": 1.8, "alarm_abs": 3.2},
    "gas_flow_cl2": {"warn_pct": 0.06, "alarm_pct": 0.12},
    "gas_flow_ar": {"warn_pct": 0.06, "alarm_pct": 0.12},
    "rf_reflected_power": {"warn_abs": 8.0, "alarm_abs": 14.0},
}

REALTIME_MODEL_SENSOR_KEYS = [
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

@app.on_event("startup")
async def startup():
    global fdc_agent, vision_agent, orchestrator, metadata_df, sensor_df, maint_db, fdc_ml_bundle, fdc_ml_top_features
    log.info("에이전트 로딩 중...")
    fdc_agent    = get_fdc_agent()
    vision_agent = get_vision_agent()
    orchestrator = Orchestrator()
    metadata_df  = pd.read_csv(ROOT / "data" / "wafer_map_metadata.csv",
                               parse_dates=["timestamp"])
    sensor_csv = ROOT / "data" / "semiconductor_final_data.csv"
    sensor_df  = pd.read_csv(str(sensor_csv), parse_dates=["timestamp"])
    maint_db     = load_maintenance_db()
    model_path = ROOT / "models" / "fdc_tuned_logistic" / "fdc_tuned.pkl"
    if model_path.exists():
        try:
            with open(model_path, "rb") as f:
                fdc_ml_bundle = pickle.load(f)
            importance_path = model_path.parent / "feature_importance.csv"
            if importance_path.exists():
                fdc_ml_top_features = pd.read_csv(importance_path).head(12).to_dict("records")
            log.info("FDC ML model loaded: %s", model_path)
        except Exception as exc:
            fdc_ml_bundle = None
            fdc_ml_top_features = []
            log.warning("FDC ML model load failed: %s", exc)
    else:
        log.warning("FDC ML model not found: %s", model_path)
    log.info("✅ 모든 에이전트 준비 완료")


# ── 데이터 시간 범위 반환 ───────────────────
@app.get("/api/timerange")
async def get_timerange():
    """데이터의 시작/끝 시각 반환 (슬라이더 범위용)"""
    t_min = sensor_df["timestamp"].min()
    t_max = sensor_df["timestamp"].max()
    return {
        "start": str(t_min),
        "end"  : str(t_max),
    }


# ── 1. 전체 챔버 상태 요약 ──────────────────
@app.get("/api/chambers")
async def get_chambers(timestamp: Optional[str] = None):
    """
    전체 챔버 상태 반환
    timestamp 파라미터로 특정 시점 기준 상태 조회 가능
    """
    results = {}
    for chamber in sorted(metadata_df["chamber_id"].unique()):
        # FDC 분석: timestamp 있으면 해당 시점, 없으면 최신
        if timestamp:
            fdc = fdc_agent.analyze(chamber, timestamp)
        else:
            fdc = fdc_agent.analyze_latest(chamber)

        # 해당 시점 이전 50개 Lot 기준 불량률
        ch_meta = metadata_df[metadata_df["chamber_id"] == chamber].copy()
        if timestamp:
            ch_meta = ch_meta[ch_meta["timestamp"] <= pd.Timestamp(timestamp)]
        recent = ch_meta.sort_values("timestamp").tail(50)

        defect_rate = float((recent["failure_type"] != "none").mean()) if len(recent) > 0 else 0.0
        defects = recent[recent["failure_type"] != "none"]["failure_type"]
        top_defect = defects.value_counts().index[0] if len(defects) > 0 else "none"

        results[chamber] = {
            "chamber_id"   : chamber,
            "status"       : fdc["status"],
            "defect_rate"  : round(defect_rate, 4),
            "top_defect"   : top_defect,
            "lots_since_pm": fdc["lots_since_pm"],
            "anomalies"    : fdc["anomalies"],
            "drift_sensors": fdc["drift_sensors"],
            "summary"      : fdc["summary"],
        }
    return results


# ── 2. 챔버별 Lot 목록 ──────────────────────
@app.get("/api/chamber/{chamber_id}/lots")
async def get_lots(chamber_id: str, limit: int = 30, timestamp: Optional[str] = None):
    """챔버 클릭 시 Lot 목록 반환 (timestamp 기준 이전 데이터)"""
    ch_df = metadata_df[metadata_df["chamber_id"] == chamber_id].copy()

    if timestamp:
        ch_df = ch_df[ch_df["timestamp"] <= pd.Timestamp(timestamp)]

    ch_df = ch_df.sort_values("timestamp", ascending=False).head(limit)

    lots = []
    for _, row in ch_df.iterrows():
        lots.append({
            "wafer_id"    : row["wafer_id"],
            "lot_id"      : row["lot_id"],
            "timestamp"   : str(row["timestamp"]),
            "failure_type": row["failure_type"],
            "defect_rate" : round(float(row["defect_rate"]), 4),
            "map_file"    : str(row["map_file"]),
            "scenario_type": row.get("scenario_type", "normal"),
            "is_defect"   : row["failure_type"] != "none",
        })
    return {"chamber_id": chamber_id, "lots": lots}


# ── 3. 센서 시계열 데이터 ───────────────────
@app.get("/api/chamber/{chamber_id}/sensors")
async def get_sensors(chamber_id: str, timestamp: Optional[str] = None, days: int = 7):
    """센서 차트용 시계열 데이터 (timestamp 기준 이전 N일)"""
    ch_df = sensor_df[sensor_df["chamber_id"] == chamber_id].sort_values("timestamp").copy()

    if timestamp:
        ref_time = pd.Timestamp(timestamp)
        ch_df = ch_df[ch_df["timestamp"] <= ref_time]

    # 최근 N일
    if len(ch_df) > 0:
        cutoff = ch_df["timestamp"].max() - pd.Timedelta(days=days)
        ch_df  = ch_df[ch_df["timestamp"] >= cutoff]

    sensors = ["rf_power", "pressure", "chuck_temp_center",
               "chuck_temp_edge", "gas_flow_cl2", "gas_flow_ar"]

    result = {"timestamps": ch_df["timestamp"].astype(str).tolist()}
    for s in sensors:
        if s in ch_df.columns:
            result[s] = ch_df[s].round(3).tolist()

    # Z-score 이상 구간 마킹
    baselines = fdc_agent.baselines.get(chamber_id, {})
    anomaly_flags = []
    for _, row in ch_df.iterrows():
        is_anomaly = False
        for s in sensors:
            if s in baselines and s in row.index:
                b = baselines[s]
                z = abs((row[s] - b["mean"]) / b["std"])
                if z >= 3.0:
                    is_anomaly = True
                    break
        anomaly_flags.append(is_anomaly)
    result["anomaly_flags"] = anomaly_flags

    return result


# ── 4. 단일 웨이퍼 전체 분석 ────────────────
class AnalyzeRequest(BaseModel):
    chamber_id : str
    map_file   : str
    wafer_id   : Optional[str] = None
    timestamp  : Optional[str] = None
    realtime   : bool = False
    run_id     : Optional[str] = None


class SensorIngestRequest(BaseModel):
    run_id: Optional[str] = None
    timestamp: Optional[str] = None
    tool_id: str = "ETCH-01"
    chamber_id: str
    lot_id: Optional[str] = None
    wafer_id: Optional[str] = None
    recipe_id: str
    step_id: int
    step_name: str
    step_elapsed_s: float = 0.0
    step_duration_s: float = 1.0
    setpoints: Dict[str, float]
    sensors: Dict[str, float]
    scenario: str = "normal"


class WaferMapIngestRequest(BaseModel):
    run_id: Optional[str] = None
    timestamp: Optional[str] = None
    chamber_id: str
    lot_id: str
    wafer_id: str
    process_start_time: str
    process_end_time: str
    inspection_time: Optional[str] = None
    defect_type: str
    defect_rate: float
    scenario: str = "normal"
    linked_sensor_summary: Dict[str, float] = {}
    map_values: List[List[int]]


class ControlActionRequest(BaseModel):
    run_id: Optional[str] = None
    action_type: str = "maintenance_complete"
    duration_s: int = 180
    note: Optional[str] = None


def _parse_ts(ts: Optional[str]) -> str:
    if not ts:
        return datetime.now(timezone.utc).isoformat()
    return ts


def _run_id(value: Optional[str] = None) -> str:
    return value or CURRENT_RUN_ID


def _append_jsonl(name: str, record: dict) -> None:
    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    path = DATASET_DIR / f"{name}.jsonl"
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def _count_jsonl(path: Path) -> int:
    if not path.exists():
        return 0
    with open(path, "r", encoding="utf-8") as f:
        return sum(1 for line in f if line.strip())


def _sensor_display_name(name: str) -> str:
    return {
        "rf_power": "RF Power",
        "bias_power": "Bias Power",
        "pressure": "Pressure",
        "chuck_temp_center": "Chuck Temp Center",
        "chuck_temp_edge": "Chuck Temp Edge",
        "gas_flow_cl2": "Cl2 Flow",
        "gas_flow_ar": "Ar Flow",
        "rf_reflected_power": "RF Reflected Power",
        "endpoint_signal": "Endpoint Signal",
    }.get(name, name)


def _judge_sample(sample: dict) -> dict:
    anomalies = []
    status = "normal"
    setpoints = sample.get("setpoints", {})
    sensors = sample.get("sensors", {})
    controlled_steps = {"PLASMA_IGNITION", "MAIN_ETCH", "OVER_ETCH"}
    in_settling = sample.get("step_elapsed_s", 0.0) < min(4.0, sample.get("step_duration_s", 1.0) * 0.25)

    for name, value in sensors.items():
        if name == "endpoint_signal":
            continue
        if sample.get("step_name") not in controlled_steps:
            continue
        if in_settling and name not in ("rf_reflected_power",):
            continue
        sp = setpoints.get(name)
        if sp is None:
            continue
        limit = SENSOR_LIMITS.get(name, {"warn_pct": 0.08, "alarm_pct": 0.15})
        deviation = value - sp
        abs_dev = abs(deviation)
        warn = limit.get("warn_abs", max(1.0, abs(sp)) * limit.get("warn_pct", 0.08))
        alarm = limit.get("alarm_abs", max(1.0, abs(sp)) * limit.get("alarm_pct", 0.15))
        if abs_dev >= warn:
            level = "critical" if abs_dev >= alarm else "warning"
            status = "anomaly" if level == "critical" else ("warning" if status != "anomaly" else status)
            anomalies.append({
                "sensor_name": _sensor_display_name(name),
                "sensor_key": name,
                "value": round(float(value), 3),
                "setpoint": round(float(sp), 3),
                "deviation": round(float(deviation), 3),
                "level": level,
                "reason": f"setpoint 대비 {deviation:+.2f}",
            })

    chamber_id = sample["chamber_id"]
    history = list(realtime_buffers[chamber_id])
    if len(history) >= 20 and "rf_power" in sensors:
        recent = [h["sensors"].get("rf_power") for h in history[-20:] if "rf_power" in h["sensors"]]
        if len(recent) >= 20:
            slope = (recent[-1] - recent[0]) / max(1, len(recent) - 1)
            if slope > 0.18:
                status = "warning" if status == "normal" else status
                anomalies.append({
                    "sensor_name": "RF Power",
                    "sensor_key": "rf_power",
                    "value": round(float(sensors["rf_power"]), 3),
                    "setpoint": round(float(setpoints.get("rf_power", 0)), 3),
                    "deviation": round(float(sensors["rf_power"] - setpoints.get("rf_power", 0)), 3),
                    "level": "warning",
                    "reason": f"최근 20초 RF power 상승 drift {slope:+.3f}/sample",
                })

    return {"status": status, "anomalies": anomalies}


def _find_realtime_wafermap(wafer_id: Optional[str] = None, map_file: Optional[str] = None) -> Optional[dict]:
    for meta in realtime_wafermaps:
        if wafer_id and meta["wafer_id"] == wafer_id:
            return meta
        if map_file and meta["map_file"] == map_file:
            return meta
    return None


def _safe_float(value):
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _realtime_sensor_stats(values: List[float], setpoints: List[float]) -> dict:
    if not values:
        return {
            "mean": np.nan,
            "std": np.nan,
            "min": np.nan,
            "max": np.nan,
            "first": np.nan,
            "last": np.nan,
            "delta": np.nan,
            "mean_abs_dev": np.nan,
            "max_abs_dev": np.nan,
            "last_dev": np.nan,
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
        "mean_abs_dev": np.nan,
        "max_abs_dev": np.nan,
        "last_dev": np.nan,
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


def _select_realtime_samples(chamber_id: str, wafer_meta: Optional[dict] = None) -> List[dict]:
    samples = list(realtime_buffers[chamber_id])
    if not samples or not wafer_meta:
        return samples

    wafer_id = wafer_meta.get("wafer_id")
    if wafer_id:
        matched = [s for s in samples if s.get("wafer_id") == wafer_id]
        if matched:
            return matched

    start = pd.to_datetime(wafer_meta.get("process_start_time"), errors="coerce", utc=True)
    end = pd.to_datetime(wafer_meta.get("process_end_time"), errors="coerce", utc=True)
    if pd.notna(start) and pd.notna(end):
        windowed = []
        for sample in samples:
            ts = pd.to_datetime(sample.get("timestamp"), errors="coerce", utc=True)
            if pd.notna(ts) and start <= ts <= end:
                windowed.append(sample)
        if windowed:
            return windowed

    return samples


def _build_realtime_ml_feature_frame(chamber_id: str, wafer_meta: Optional[dict] = None) -> tuple[pd.DataFrame, int]:
    feature_columns = (fdc_ml_bundle or {}).get("feature_columns") or []
    samples = _select_realtime_samples(chamber_id, wafer_meta)

    row = {feature: np.nan for feature in feature_columns}
    row["sample_count"] = int(len(samples))
    row["day"] = 0
    row["lots_since_pm"] = int(len(realtime_buffers[chamber_id]))

    if samples:
        step_names = [s.get("step_name") or "UNKNOWN" for s in samples]
        total = max(1, len(step_names))
        for step_name in ["IDLE", "GAS_STABILIZE", "PLASMA_IGNITION", "MAIN_ETCH", "OVER_ETCH", "PURGE"]:
            row[f"step_frac_{step_name.lower()}"] = float(step_names.count(step_name) / total)

        for sensor in REALTIME_MODEL_SENSOR_KEYS:
            values = []
            setpoints = []
            for sample in samples:
                value = _safe_float((sample.get("sensors") or {}).get(sensor))
                if value is not None:
                    values.append(value)
                sp = _safe_float((sample.get("setpoints") or {}).get(sensor))
                if sp is not None:
                    setpoints.append(sp)
            stats = _realtime_sensor_stats(values, setpoints)
            for stat_name, stat_value in stats.items():
                row[f"{sensor}_{stat_name}"] = stat_value

    return pd.DataFrame([row], columns=feature_columns), len(samples)


def _predict_realtime_fdc_ml(chamber_id: str, wafer_meta: Optional[dict] = None) -> dict:
    if not fdc_ml_bundle:
        return {"available": False, "reason": "fdc_ml_model_not_loaded"}

    frame, sample_count = _build_realtime_ml_feature_frame(chamber_id, wafer_meta)
    if sample_count <= 0:
        return {"available": False, "reason": "no_realtime_sensor_samples"}

    try:
        model = fdc_ml_bundle["model"]
        threshold = float(fdc_ml_bundle.get("threshold", 0.5))
        if hasattr(model, "predict_proba"):
            risk_score = float(model.predict_proba(frame)[0][1])
        else:
            risk_score = float(model.predict(frame)[0])
        raw_risk_score = risk_score
        low_deviation_guard = all(
            abs(float(frame.iloc[0].get(feature, 0) or 0)) <= limit
            for feature, limit in {
                "rf_power_last_dev": 3.0,
                "pressure_last_dev": 1.0,
                "gas_flow_cl2_last_dev": 2.0,
                "chuck_temp_center_last_dev": 1.0,
                "rf_reflected_power_last_dev": 3.0,
            }.items()
            if feature in frame.columns
        )
        if risk_score >= threshold and low_deviation_guard:
            risk_score = min(risk_score, threshold * 0.5)
        top_factors = []
        row = frame.iloc[0]
        for item in fdc_ml_top_features[:8]:
            feature = item.get("feature")
            if feature not in row:
                continue
            value = row[feature]
            if pd.isna(value):
                continue
            top_factors.append({
                "feature": feature,
                "value": round(float(value), 4),
                "importance": round(float(item.get("importance", 0)), 4),
            })
        return {
            "available": True,
            "model_name": fdc_ml_bundle.get("model_name", "fdc_tuned"),
            "sample_count": sample_count,
            "risk_score": risk_score,
            "raw_risk_score": raw_risk_score,
            "threshold": threshold,
            "decision": "defect_risk" if risk_score >= threshold else "normal_risk",
            "guardrail": "low_deviation_physics_guard" if raw_risk_score != risk_score else None,
            "top_factors": top_factors,
        }
    except Exception as exc:
        log.warning("FDC ML inference failed: %s", exc)
        return {"available": False, "reason": "fdc_ml_inference_failed", "detail": str(exc)}


def _build_realtime_fdc_result(chamber_id: str, wafer_meta: Optional[dict] = None) -> dict:
    buf = list(realtime_buffers[chamber_id])
    latest = buf[-1] if buf else {}
    summary = dict(wafer_meta.get("linked_sensor_summary", {}) if wafer_meta else {})

    anomalies = []
    for a in latest.get("anomalies", []):
        anomalies.append({
            "sensor_name": a.get("sensor_name"),
            "value": a.get("value"),
            "baseline": a.get("setpoint"),
            "zscore": a.get("deviation", 0),
            "level": a.get("level", "warning"),
            "reason": a.get("reason"),
        })

    if not anomalies and summary:
        evidence = [
            ("RF Power", summary.get("max_rf_deviation", 0), 6.0, 12.0),
            ("Pressure", summary.get("max_pressure_deviation", 0), 2.2, 4.0),
            ("Cl2 Flow", summary.get("max_cl2_drop", 0), 3.0, 7.0),
            ("RF Reflected Power", summary.get("max_reflected_power_deviation", 0), 5.0, 10.0),
        ]
        for name, value, warn, critical in evidence:
            if value >= warn:
                anomalies.append({
                    "sensor_name": name,
                    "value": round(float(value), 3),
                    "baseline": 0,
                    "zscore": round(float(value), 3),
                    "level": "critical" if value >= critical else "warning",
                    "reason": f"wafer process window max deviation {value:.2f}",
                })

    warning_ratio = float(summary.get("warning_ratio", 0))
    has_critical = any(a.get("level") == "critical" for a in anomalies)
    status = "anomaly" if has_critical else ("warning" if anomalies or warning_ratio > 0.2 else "normal")
    ml_result = _predict_realtime_fdc_ml(chamber_id, wafer_meta)
    if ml_result.get("available") and ml_result.get("decision") == "defect_risk":
        if status == "normal":
            status = "warning"
        if not anomalies:
            top = (ml_result.get("top_factors") or [{}])[0]
            anomalies.append({
                "sensor_name": "FDC ML Risk",
                "value": round(float(ml_result.get("risk_score", 0)), 4),
                "baseline": round(float(ml_result.get("threshold", 0)), 4),
                "zscore": round(float(ml_result.get("risk_score", 0)), 4),
                "level": "warning",
                "reason": f"model risk above threshold; top factor={top.get('feature', 'n/a')}",
            })

    drift_sensors = []
    if summary.get("max_rf_deviation", 0) >= 6:
        drift_sensors.append({
            "sensor_name": "RF Power",
            "direction": "상승",
            "slope": round(float(summary.get("max_rf_deviation", 0)) / max(1.0, float(summary.get("samples", 1))), 4),
        })

    return {
        "chamber_id": chamber_id,
        "timestamp": (wafer_meta or latest).get("process_end_time") or latest.get("timestamp") or datetime.now(timezone.utc).isoformat(),
        "status": status,
        "lots_since_pm": int(latest.get("samples", len(buf)) or len(buf)),
        "anomalies": anomalies,
        "drift_sensors": drift_sensors,
        "summary": (
            f"Realtime {chamber_id} | {status} | warning_ratio={warning_ratio:.2f}"
            + (f" | ml_risk={ml_result.get('risk_score', 0):.3f}" if ml_result.get("available") else "")
        ),
        "realtime_summary": summary,
        "ml_result": ml_result,
    }


def _build_realtime_report(fdc_result: dict, vision_result: dict, case: str) -> str:
    summary = fdc_result.get("realtime_summary", {})
    ml_result = fdc_result.get("ml_result") or {}
    anomaly_lines = "\n".join(
        f"- {a['sensor_name']}: {a.get('reason') or a.get('zscore')}"
        for a in fdc_result.get("anomalies", [])
    ) or "- 이상 센서 없음"

    if ml_result.get("available"):
        anomaly_lines += (
            f"\n- ML FDC risk: {ml_result.get('risk_score', 0):.1%} "
            f"(threshold {ml_result.get('threshold', 0):.1%}, {ml_result.get('decision')})"
        )

    if case == "CASE_1":
        cause = "센서 이상과 웨이퍼맵 불량이 같은 wafer process window에서 함께 관측되어 장비/공정 조건 기인 가능성이 높습니다."
        urgency = "높음"
    elif case == "CASE_2":
        cause = "웨이퍼맵 불량은 확인되었지만 실시간 센서 이상 근거가 약해 전공정, 이송, 검사 조건 등 비-FDC 원인을 우선 검토해야 합니다."
        urgency = "보통"
    elif case == "CASE_3":
        cause = "실시간 센서 이상은 관측되었지만 웨이퍼맵은 정상에 가까워 일시적 장비 노이즈 또는 False Alarm 가능성이 있습니다."
        urgency = "낮음"
    else:
        cause = "실시간 센서와 웨이퍼맵 모두 안정 범위입니다."
        urgency = "낮음"

    return f"""## 1. 상황 요약
{fdc_result['chamber_id']}에서 처리된 {vision_result.get('wafer_id')} 웨이퍼맵은 {vision_result['defect_type']} 패턴으로 분석되었고, 불량 면적 비율은 {vision_result['defect_ratio']:.1%}입니다.

## 2. 실시간 센서 근거
{anomaly_lines}
- RF 최대 편차: {summary.get('max_rf_deviation', 0):.2f}
- Pressure 최대 편차: {summary.get('max_pressure_deviation', 0):.2f}
- Cl2 flow 최대 drop: {summary.get('max_cl2_drop', 0):.2f}
- Warning 지속 비율: {summary.get('warning_ratio', 0):.1%}

## 3. 추정 원인
{cause}

## 4. 권고 조치
1. 동일 챔버의 후속 wafer를 집중 모니터링합니다.
2. 동일 불량 패턴이 반복되면 해당 recipe step의 setpoint 대비 actual deviation을 점검합니다.
3. CASE_1이면 장비 조건 점검 또는 조기 PM을 검토합니다.

## 5. 긴급도: {urgency}"""

def _active_control_action(chamber_id: str) -> Optional[dict]:
    action = control_actions.get(chamber_id)
    if not action:
        return None
    expires_at = datetime.fromisoformat(action["expires_at"])
    if expires_at <= datetime.now(timezone.utc):
        control_actions.pop(chamber_id, None)
        return None
    return action


@app.post("/api/analyze")
async def analyze_wafer(req: AnalyzeRequest):
    map_path = ROOT / req.map_file if not Path(req.map_file).is_absolute() else Path(req.map_file)
    if not map_path.exists():
        raise HTTPException(status_code=404, detail=f"웨이퍼 맵 없음: {map_path}")

    result = orchestrator.run(
        chamber_id = req.chamber_id,
        map_file   = str(map_path),
        timestamp  = req.timestamp,
        wafer_id   = req.wafer_id,
    )

    vision = result["vision_result"].copy()
    if "gradcam" in vision and vision["gradcam"] is not None:
        vision["gradcam"] = vision["gradcam"].tolist()
    result["vision_result"] = vision

    return result


def _build_maintenance_info(fdc_result: dict, vision_result: dict, case: str) -> dict | None:
    defect_type = vision_result.get("defect_type", "none")
    defects_db = maint_db.get("defects", {})
    pattern_info = defects_db.get(defect_type)

    if case == "CASE_0":
        return None

    anomalies = fdc_result.get("anomalies", [])
    sensor_names = [a["sensor_name"] for a in anomalies]

    if pattern_info:
        top_cause = pattern_info["root_causes"][0]
        top_solution = pattern_info["solutions"][0]
        causal_links = []
        for a in anomalies:
            causal_links.append({
                "sensor": a["sensor_name"],
                "value": a.get("value"),
                "level": a.get("level", "warning"),
                "zscore": a.get("zscore", 0),
            })
        return {
            "defect_type": defect_type,
            "root_cause": top_cause["cause"],
            "root_cause_description": top_cause["description"],
            "confidence": top_cause["confidence"],
            "action": top_solution["action"],
            "repair_hours": top_solution["avg_repair_hours"],
            "success_rate": top_solution["success_rate"],
            "risk_level": pattern_info["severity"]["overall"].upper(),
            "expected_effect": pattern_info.get("prevention", ""),
            "causal_links": causal_links,
            "all_root_causes": [
                {"cause": rc["cause"], "confidence": rc["confidence"], "process": rc["process"]}
                for rc in pattern_info["root_causes"]
            ],
            "all_solutions": [
                {"action": s["action"], "hours": s["avg_repair_hours"], "success_rate": s["success_rate"], "priority": s["priority"]}
                for s in pattern_info["solutions"]
            ],
            "inspection_items": pattern_info.get("inspection_items", []),
            "fab_action_policy": pattern_info.get("fab_action_policy", {}),
        }

    if case == "CASE_3":
        return {
            "defect_type": "none",
            "root_cause": "센서 캘리브레이션 오류 또는 일시적 노이즈",
            "root_cause_description": "센서 이상이 감지되었으나 웨이퍼는 정상으로 False Alarm 가능성이 높습니다.",
            "confidence": 0.5,
            "action": "해당 센서 캘리브레이션 확인 후 5 Lot 모니터링",
            "repair_hours": 1,
            "success_rate": 0.8,
            "risk_level": "LOW",
            "expected_effect": "False Alarm 빈도 감소",
            "causal_links": [{"sensor": a["sensor_name"], "value": a.get("value"), "level": a.get("level"), "zscore": a.get("zscore", 0)} for a in anomalies],
            "all_root_causes": [],
            "all_solutions": [],
            "inspection_items": ["센서 캘리브레이션 점검", "이후 5 Lot 집중 모니터링"],
            "fab_action_policy": {"auto_stop": False, "engineer_call_level": "L1", "need_manual_review": False},
        }

    return {
        "defect_type": defect_type,
        "root_cause": "센서로 감지되지 않는 원인 (파티클, 전공정 등)",
        "root_cause_description": "FDC 센서는 정상이나 웨이퍼 불량이 감지되어 비-FDC 원인을 검토해야 합니다.",
        "confidence": 0.4,
        "action": "챔버 내부 파티클 카운트 측정 및 전공정 이력 확인",
        "repair_hours": 2,
        "success_rate": 0.7,
        "risk_level": "MEDIUM",
        "expected_effect": "비-FDC 원인 특정 후 대응",
        "causal_links": [],
        "all_root_causes": [],
        "all_solutions": [],
        "inspection_items": ["챔버 파티클 카운트", "이송 로봇 점검", "전공정 이력 교차 확인"],
        "fab_action_policy": {"auto_stop": False, "engineer_call_level": "L1", "need_manual_review": True},
    }


# ── 5. LLM 스트리밍 ──────────────────────────
@app.post("/api/realtime/analyze")
async def analyze_realtime_wafer(req: AnalyzeRequest):
    map_path = ROOT / req.map_file if not Path(req.map_file).is_absolute() else Path(req.map_file)
    if not map_path.exists():
        raise HTTPException(status_code=404, detail=f"wafer map not found: {map_path}")

    wafer_meta = _find_realtime_wafermap(req.wafer_id, req.map_file)
    fdc_result = _build_realtime_fdc_result(req.chamber_id, wafer_meta)
    timestamp = req.timestamp or (wafer_meta or {}).get("inspection_time")

    vision_result = vision_agent.analyze(
        map_file=str(map_path),
        wafer_id=req.wafer_id,
        timestamp=timestamp,
        chamber_id=req.chamber_id,
    )
    case = determine_case(fdc_result, vision_result)
    llm_report = _build_realtime_report(fdc_result, vision_result, case)

    vision = vision_result.copy()
    if "gradcam" in vision and vision["gradcam"] is not None:
        vision["gradcam"] = vision["gradcam"].tolist()

    maintenance_info = _build_maintenance_info(fdc_result, vision, case)

    result = {
        "run_id": _run_id(req.run_id or (wafer_meta or {}).get("run_id")),
        "chamber_id": req.chamber_id,
        "wafer_id": req.wafer_id or (wafer_meta or {}).get("wafer_id"),
        "timestamp": timestamp,
        "mode": "realtime",
        "case": case,
        "fdc_result": fdc_result,
        "vision_result": vision,
        "maintenance": maintenance_info,
        "llm_report": llm_report,
        "realtime_context": wafer_meta,
    }
    _append_jsonl("analysis_results", {
        "record_type": "analysis_result",
        "saved_at": datetime.now(timezone.utc).isoformat(),
        **result,
    })
    return result


@app.post("/api/analyze/stream")
async def analyze_stream(req: AnalyzeRequest):
    map_path = ROOT / req.map_file if not Path(req.map_file).is_absolute() else Path(req.map_file)

    fdc_result    = fdc_agent.analyze(req.chamber_id, req.timestamp)
    vision_result = vision_agent.analyze(
        map_file   = str(map_path),
        wafer_id   = req.wafer_id,
        timestamp  = req.timestamp,
        chamber_id = req.chamber_id,
    )
    case   = determine_case(fdc_result, vision_result)
    prompt = build_prompt(fdc_result, vision_result, case, maint_db)

    def stream_ollama():
        if DEMO_MODE:
            case = determine_case(fdc_result, vision_result)
            report = generate_demo_report(fdc_result, vision_result, case)
            for char in report:
                yield char
            return

        import requests as req_lib
        payload = {
            "model" : "qwen2.5:7b",
            "prompt": prompt,
            "stream": True,
            "options": {"temperature": 0.3, "num_predict": 512}
        }
        try:
            with req_lib.post("http://localhost:11434/api/generate",
                              json=payload, stream=True, timeout=120) as r:
                for line in r.iter_lines():
                    if line:
                        chunk = json.loads(line)
                        token = chunk.get("response", "")
                        if token:
                            yield token
        except Exception as e:
            yield f"\n[오류] {e}"

    return StreamingResponse(stream_ollama(), media_type="text/plain")


# ── 6. 웨이퍼 맵 이미지 반환 ────────────────
@app.get("/api/wafermap/{chamber_id}/{wafer_id}")
async def get_wafermap(chamber_id: str, wafer_id: str):
    import io
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    row = metadata_df[
        (metadata_df["chamber_id"] == chamber_id) &
        (metadata_df["wafer_id"]   == wafer_id)
    ]
    if row.empty:
        raise HTTPException(status_code=404, detail="웨이퍼 없음")

    map_file = ROOT / row.iloc[0]["map_file"]
    arr      = np.load(str(map_file))

    fig, ax = plt.subplots(figsize=(4, 4), facecolor="black")
    cmap    = plt.cm.colors.ListedColormap(["#1a1a2e", "#e94560", "#444444"])
    ax.imshow(arr, cmap=cmap, vmin=0, vmax=2)
    ax.axis("off")
    plt.tight_layout(pad=0)

    buf = io.BytesIO()
    plt.savefig(buf, format="png", dpi=100, facecolor="black")
    plt.close()
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


# ── 7. 실시간 장비 센서 수신/조회 ───────────
@app.post("/api/ingest/sensor")
async def ingest_sensor(req: SensorIngestRequest):
    """
    장비 시뮬레이터 또는 실제 장비 connector가 보내는 센서 payload 수신.
    현재는 메모리 버퍼에 저장하고 setpoint deviation 기반으로 상태를 판정한다.
    """
    sample = req.dict()
    sample["run_id"] = _run_id(req.run_id)
    sample["timestamp"] = _parse_ts(req.timestamp)
    sample["received_at"] = datetime.now(timezone.utc).isoformat()

    judgment = _judge_sample(sample)
    sample.update(judgment)
    realtime_buffers[req.chamber_id].append(sample)
    _append_jsonl("sensor_samples", {
        "record_type": "sensor_sample",
        **sample,
    })

    if judgment["status"] != "normal":
        event = {
            "run_id": sample["run_id"],
            "timestamp": sample["timestamp"],
            "chamber_id": req.chamber_id,
            "tool_id": req.tool_id,
            "status": judgment["status"],
            "scenario": req.scenario,
            "message": f"{req.chamber_id} {judgment['status']} detected in {req.step_name}",
            "anomalies": judgment["anomalies"][:3],
        }
        realtime_events.appendleft(event)
        _append_jsonl("events", {"record_type": "event", **event})

    return {
        "ok": True,
        "run_id": sample["run_id"],
        "chamber_id": req.chamber_id,
        "status": judgment["status"],
        "anomaly_count": len(judgment["anomalies"]),
        "buffer_size": len(realtime_buffers[req.chamber_id]),
    }


@app.get("/api/realtime/chambers")
async def get_realtime_chambers():
    """최근 수신된 실시간 장비 센서 상태 요약."""
    result = {}
    for chamber_id, buf in realtime_buffers.items():
        if not buf:
            continue
        latest = buf[-1]
        active_action = _active_control_action(chamber_id)
        result[chamber_id] = {
            "tool_id": latest["tool_id"],
            "chamber_id": chamber_id,
            "timestamp": latest["timestamp"],
            "lot_id": latest.get("lot_id"),
            "wafer_id": latest.get("wafer_id"),
            "recipe_id": latest["recipe_id"],
            "step_id": latest["step_id"],
            "step_name": latest["step_name"],
            "step_elapsed_s": latest.get("step_elapsed_s", 0.0),
            "step_duration_s": latest.get("step_duration_s", 1.0),
            "scenario": latest.get("scenario", "normal"),
            "status": latest.get("status", "normal"),
            "latest": latest["sensors"],
            "setpoints": latest["setpoints"],
            "anomalies": latest.get("anomalies", []),
            "samples": len(buf),
            "active_action": active_action,
        }
    return {
        "mode": "realtime_simulation",
        "window_size": REALTIME_WINDOW,
        "chambers": result,
        "events": list(realtime_events)[:50],
    }


@app.get("/api/realtime/chamber/{chamber_id}/series")
async def get_realtime_series(chamber_id: str, limit: int = 120):
    """대시보드 실시간 차트용 최근 센서 시계열."""
    buf = list(realtime_buffers[chamber_id])[-limit:]
    if not buf:
        return {"chamber_id": chamber_id, "timestamps": [], "series": {}}

    keys = sorted({k for sample in buf for k in sample.get("sensors", {}).keys()})
    series = {k: [] for k in keys}
    setpoints = {k: [] for k in keys}
    for sample in buf:
        for k in keys:
            series[k].append(sample.get("sensors", {}).get(k))
            setpoints[k].append(sample.get("setpoints", {}).get(k))

    return {
        "chamber_id": chamber_id,
        "timestamps": [sample["timestamp"] for sample in buf],
        "series": series,
        "setpoints": setpoints,
    }


@app.post("/api/control/chamber/{chamber_id}/action")
async def create_control_action(chamber_id: str, req: ControlActionRequest):
    now = datetime.now(timezone.utc)
    duration_s = max(30, min(int(req.duration_s), 900))
    action = {
        "run_id": _run_id(req.run_id),
        "chamber_id": chamber_id,
        "action_type": req.action_type,
        "scenario_override": "post_pm_recovery",
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(seconds=duration_s)).isoformat(),
        "duration_s": duration_s,
        "note": req.note,
        "message": "Maintenance action accepted. Incoming simulator data should enter recovery mode.",
    }
    control_actions[chamber_id] = action
    _append_jsonl("control_actions", {
        "record_type": "control_action",
        "saved_at": now.isoformat(),
        **action,
    })
    event = {
        "run_id": action["run_id"],
        "timestamp": action["created_at"],
        "chamber_id": chamber_id,
        "status": "action",
        "scenario": action["scenario_override"],
        "message": f"{chamber_id} maintenance action applied: {req.action_type}",
        "anomalies": [],
    }
    realtime_events.appendleft(event)
    _append_jsonl("events", {"record_type": "event", **event})
    return {"ok": True, "action": action}


@app.get("/api/control/chamber/{chamber_id}")
async def get_control_action(chamber_id: str):
    return {
        "chamber_id": chamber_id,
        "active": _active_control_action(chamber_id),
    }


@app.post("/api/ingest/wafermap")
async def ingest_wafermap(req: WaferMapIngestRequest):
    """
    웨이퍼맵 시뮬레이터 또는 검사 장비 connector가 보내는 wafer map 등록.
    26x26 map_values를 .npy로 저장하고 realtime metadata에 기록한다.
    """
    arr = np.array(req.map_values, dtype=np.int8)
    if arr.shape != (26, 26):
        raise HTTPException(status_code=400, detail=f"map_values must be 26x26, got {arr.shape}")

    out_dir = ROOT / "data" / "realtime_wafer_maps"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_wafer = req.wafer_id.replace("/", "_").replace("\\", "_")
    map_path = out_dir / f"{safe_wafer}.npy"
    np.save(str(map_path), arr)

    inspection_time = req.inspection_time or _parse_ts(req.timestamp)
    meta = {
        "run_id": _run_id(req.run_id),
        "timestamp": req.timestamp or inspection_time,
        "inspection_time": inspection_time,
        "lot_id": req.lot_id,
        "wafer_id": req.wafer_id,
        "chamber_id": req.chamber_id,
        "process_start_time": req.process_start_time,
        "process_end_time": req.process_end_time,
        "failure_type": req.defect_type,
        "defect_type": req.defect_type,
        "defect_rate": round(float(req.defect_rate), 4),
        "scenario": req.scenario,
        "linked_sensor_summary": req.linked_sensor_summary,
        "map_file": str(map_path.relative_to(ROOT)).replace("\\", "/"),
    }
    realtime_wafermaps.appendleft(meta)
    _append_jsonl("wafermap_records", {
        "record_type": "wafermap_record",
        "saved_at": datetime.now(timezone.utc).isoformat(),
        **meta,
    })
    event = {
        "run_id": meta["run_id"],
        "timestamp": inspection_time,
        "chamber_id": req.chamber_id,
        "status": "inspection",
        "scenario": req.scenario,
        "message": f"{req.wafer_id} wafer map generated: {req.defect_type} ({req.defect_rate:.1%})",
        "anomalies": [],
    }
    realtime_events.appendleft(event)
    _append_jsonl("events", {"record_type": "event", **event})

    return {"ok": True, "run_id": meta["run_id"], "wafer_id": req.wafer_id, "map_file": meta["map_file"], "defect_type": req.defect_type}


@app.get("/api/realtime/wafermaps")
async def get_realtime_wafermaps(chamber_id: Optional[str] = None, limit: int = 50):
    maps = list(realtime_wafermaps)
    if chamber_id:
        maps = [m for m in maps if m["chamber_id"] == chamber_id]
    return {"wafermaps": maps[:limit]}


# ── 8. 추가 대화 (채팅) ─────────────────────
@app.get("/api/dataset/summary")
async def get_dataset_summary():
    files = {
        "sensor_samples": DATASET_DIR / "sensor_samples.jsonl",
        "wafermap_records": DATASET_DIR / "wafermap_records.jsonl",
        "analysis_results": DATASET_DIR / "analysis_results.jsonl",
        "control_actions": DATASET_DIR / "control_actions.jsonl",
        "events": DATASET_DIR / "events.jsonl",
    }
    return {
        "current_run_id": CURRENT_RUN_ID,
        "dataset_dir": str(DATASET_DIR.relative_to(ROOT)).replace("\\", "/"),
        "counts": {name: _count_jsonl(path) for name, path in files.items()},
        "files": {name: str(path.relative_to(ROOT)).replace("\\", "/") for name, path in files.items()},
    }


class ChatRequest(BaseModel):
    prompt: str

@app.post("/api/chat")
async def chat(req: ChatRequest):
    """분석 결과 기반 추가 질문 응답"""
    payload = {
        "model" : "qwen2.5:7b",
        "prompt": req.prompt,
        "stream": False,
        "options": {"temperature": 0.4, "num_predict": 512}
    }
    try:
        import requests as req_lib
        resp = req_lib.post("http://localhost:11434/api/generate", json=payload, timeout=120)
        resp.raise_for_status()
        return {"response": resp.json().get("response", "").strip()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
dashboard_dir = ROOT / "dashboard"
dashboard_dist = dashboard_dir / "dist"
if dashboard_dist.exists():
    app.mount("/assets", StaticFiles(directory=str(dashboard_dist / "assets")), name="dashboard-assets")
if dashboard_dir.exists():
    app.mount("/static", StaticFiles(directory=str(dashboard_dir)), name="static")

@app.get("/")
async def serve_dashboard():
    built_index = dashboard_dist / "index.html"
    if built_index.exists():
        return FileResponse(str(built_index))
    index = ROOT / "dashboard" / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return {"message": "SCP Agent API 서버 실행 중", "docs": "/docs"}


# ══════════════════════════════════════════════
# 실행
# ══════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    log.info("SCP Agent API 서버 시작")
    log.info("대시보드: http://localhost:8000")
    log.info("API 문서: http://localhost:8000/docs")
    uvicorn.run("api_server:app", host="0.0.0.0", port=8000, reload=False)
