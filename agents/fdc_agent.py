"""
fdc_agent.py — FDC 센서 이상 감지 에이전트
Z-score 기반 이상 감지 + 선형회귀 드리프트 분석

모니터링 센서 6종:
  rf_power, pressure, chuck_temp_center, chuck_temp_edge,
  gas_flow_cl2, gas_flow_ar
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "semiconductor_final_data.csv"

SENSOR_COLS = [
    "rf_power", "pressure",
    "chuck_temp_center", "chuck_temp_edge",
    "gas_flow_cl2", "gas_flow_ar",
]

SENSOR_LABELS = {
    "rf_power"          : "RF Power",
    "pressure"          : "Pressure",
    "chuck_temp_center" : "Chuck Temp Center",
    "chuck_temp_edge"   : "Chuck Temp Edge",
    "gas_flow_cl2"      : "Gas Flow Cl2",
    "gas_flow_ar"       : "Gas Flow Ar",
}

UNITS = {
    "rf_power"          : "W",
    "pressure"          : "mTorr",
    "chuck_temp_center" : "°C",
    "chuck_temp_edge"   : "°C",
    "gas_flow_cl2"      : "sccm",
    "gas_flow_ar"       : "sccm",
}

WARNING_Z  = 2.0
CRITICAL_Z = 3.0
DRIFT_WINDOW = 50   # 드리프트 분석에 사용할 최근 lot 수


class FDCAgent:
    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.baselines = self._build_baselines()

    def _build_baselines(self) -> dict:
        """챔버별 정상 구간 기준값 (정상 샘플 통계 기반 하드코딩)"""
        return {
            "CH-01": {
                "rf_power":          {"mean": 149.94, "std": 1.96},
                "pressure":          {"mean": 9.99,   "std": 0.18},
                "chuck_temp_center": {"mean": 20.04,  "std": 0.52},
                "chuck_temp_edge":   {"mean": 20.00,  "std": 0.47},
                "gas_flow_cl2":      {"mean": 50.34,  "std": 1.21},
                "gas_flow_ar":       {"mean": 19.97,  "std": 0.29},
            },
            "CH-02": {
                "rf_power":          {"mean": 149.15, "std": 1.71},
                "pressure":          {"mean": 9.89,   "std": 0.16},
                "chuck_temp_center": {"mean": 20.23,  "std": 0.42},
                "chuck_temp_edge":   {"mean": 20.13,  "std": 0.42},
                "gas_flow_cl2":      {"mean": 50.79,  "std": 1.21},
                "gas_flow_ar":       {"mean": 20.10,  "std": 0.30},
            },
            "CH-03": {
                "rf_power":          {"mean": 150.46, "std": 1.64},
                "pressure":          {"mean": 10.10,  "std": 0.13},
                "chuck_temp_center": {"mean": 19.80,  "std": 0.41},
                "chuck_temp_edge":   {"mean": 19.91,  "std": 0.41},
                "gas_flow_cl2":      {"mean": 50.31,  "std": 1.01},
                "gas_flow_ar":       {"mean": 19.91,  "std": 0.26},
            },
            "CH-04": {
                "rf_power":          {"mean": 150.19, "std": 1.50},
                "pressure":          {"mean": 10.01,  "std": 0.12},
                "chuck_temp_center": {"mean": 20.12,  "std": 0.41},
                "chuck_temp_edge":   {"mean": 19.98,  "std": 0.38},
                "gas_flow_cl2":      {"mean": 50.63,  "std": 1.00},
                "gas_flow_ar":       {"mean": 19.98,  "std": 0.25},
            },
            "CH-05": {
                "rf_power":          {"mean": 149.51, "std": 1.46},
                "pressure":          {"mean": 9.80,   "std": 0.15},
                "chuck_temp_center": {"mean": 20.31,  "std": 0.41},
                "chuck_temp_edge":   {"mean": 20.21,  "std": 0.39},
                "gas_flow_cl2":      {"mean": 50.44,  "std": 1.08},
                "gas_flow_ar":       {"mean": 20.20,  "std": 0.26},
            },
            "CH-06": {
                "rf_power":          {"mean": 150.76, "std": 1.46},
                "pressure":          {"mean": 10.19,  "std": 0.11},
                "chuck_temp_center": {"mean": 19.90,  "std": 0.37},
                "chuck_temp_edge":   {"mean": 19.80,  "std": 0.33},
                "gas_flow_cl2":      {"mean": 50.40,  "std": 0.98},
                "gas_flow_ar":       {"mean": 19.81,  "std": 0.25},
            },
        }

    def _get_zscore(self, chamber: str, sensor: str, value: float) -> float:
        b = self.baselines.get(chamber, {}).get(sensor)
        if b is None:
            return 0.0
        return (value - b["mean"]) / b["std"]

    def _detect_drift(self, chamber: str, sensor: str) -> dict | None:
        """선형회귀로 드리프트 감지"""
        ch_df = self.df[self.df["chamber_id"] == chamber].tail(DRIFT_WINDOW)
        if sensor not in ch_df.columns or len(ch_df) < 10:
            return None

        x = np.arange(len(ch_df))
        y = ch_df[sensor].values
        slope, _, r, p, _ = stats.linregress(x, y)

        # 기울기가 통계적으로 유의하고 일정 수준 이상일 때만 드리프트로 판정
        baseline_mean = self.baselines.get(chamber, {}).get(sensor, {}).get("mean", 1)
        rel_slope = abs(slope) / (abs(baseline_mean) + 1e-6)

        if p < 0.05 and rel_slope > 0.001:
            return {
                "sensor_name": SENSOR_LABELS.get(sensor, sensor),
                "direction"  : "상승" if slope > 0 else "하강",
                "slope"      : round(float(slope), 4),
                "r_squared"  : round(float(r**2), 3),
            }
        return None

    def analyze(self, chamber_id: str, timestamp: str = None) -> dict:
        """특정 시점 기준 챔버 FDC 분석"""
        ch_df = self.df[self.df["chamber_id"] == chamber_id].sort_values("timestamp")
        if ch_df.empty:
            return self._empty_result(chamber_id)

        if timestamp:
            ch_df_filtered = ch_df[ch_df["timestamp"] <= pd.Timestamp(timestamp)]
            if ch_df_filtered.empty:
                ch_df_filtered = ch_df
            # 해당 시점에 가장 가까운 행
            row = ch_df_filtered.iloc[-1]
        else:
            row = ch_df.iloc[-1]

        return self._analyze_row(chamber_id, row, ch_df)

    def analyze_latest(self, chamber_id: str) -> dict:
        """현재 시각을 데이터 범위에 매핑해서 해당 시점 분석"""
        from datetime import datetime
        ch_df = self.df[self.df["chamber_id"] == chamber_id].sort_values("timestamp")
        if ch_df.empty:
            return self._empty_result(chamber_id)

        # 데이터 시간 범위
        t_min = ch_df["timestamp"].min()
        t_max = ch_df["timestamp"].max()
        total_seconds = (t_max - t_min).total_seconds()

        # 현재 시각을 데이터 범위 내 비율로 매핑
        # 시연용: 전체 데이터의 30% 시점 (정상~열화 초기 구간)
        now = datetime.now()
        cycle_seconds = 3600 * 24  # 24시간 주기로 순환
        elapsed = (now.timestamp() % cycle_seconds)
        ratio = elapsed / cycle_seconds  # 0.0 ~ 1.0

        target_time = t_min + pd.Timedelta(seconds=total_seconds * ratio * 0.6)
        
        # target_time에 가장 가까운 데이터 선택
        idx = (ch_df["timestamp"] - target_time).abs().idxmin()
        row = ch_df.loc[idx]
        return self._analyze_row(chamber_id, row, ch_df)

    def _analyze_row(self, chamber_id: str, row, ch_df) -> dict:
        anomalies = []
        max_z = 0.0

        for col in SENSOR_COLS:
            if col not in row.index:
                continue
            value = float(row[col])
            z = self._get_zscore(chamber_id, col, value)
            abs_z = abs(z)

            if abs_z >= WARNING_Z:
                level = "critical" if abs_z >= CRITICAL_Z else "warning"
                anomalies.append({
                    "sensor_name": SENSOR_LABELS.get(col, col),
                    "value"      : round(value, 3),
                    "zscore"     : round(z, 2),
                    "level"      : level,
                    "baseline"   : round(self.baselines.get(chamber_id, {}).get(col, {}).get("mean", value), 3),
                    "unit"       : UNITS.get(col, ""),
                })
                max_z = max(max_z, abs_z)

        # 드리프트 분석
        drift_sensors = []
        for col in SENSOR_COLS:
            d = self._detect_drift(chamber_id, col)
            if d:
                drift_sensors.append(d)

        # 상태 판정
        if any(a["level"] == "critical" for a in anomalies):
            status = "anomaly"
        elif anomalies or drift_sensors:
            status = "warning"
        else:
            status = "normal"

        # lots_since_pm
        lots_since_pm = int(row.get("lots_since_pm", 0)) if "lots_since_pm" in row.index else 0

        # 요약
        if anomalies:
            top = max(anomalies, key=lambda a: abs(a["zscore"]))
            summary = f"{chamber_id} | {top['sensor_name']} {top['level'].upper()} (Z-score: {top['zscore']})"
        else:
            summary = f"{chamber_id} | 모든 센서 정상"

        return {
            "chamber_id"   : chamber_id,
            "status"       : status,
            "anomalies"    : anomalies,
            "drift_sensors": drift_sensors,
            "lots_since_pm": lots_since_pm,
            "summary"      : summary,
            "max_zscore"   : round(max_z, 2),
            "timestamp"    : str(row["timestamp"]) if "timestamp" in row.index else "",
        }

    def _empty_result(self, chamber_id: str) -> dict:
        return {
            "chamber_id"   : chamber_id,
            "status"       : "normal",
            "anomalies"    : [],
            "drift_sensors": [],
            "lots_since_pm": 0,
            "summary"      : f"{chamber_id} | 데이터 없음",
            "max_zscore"   : 0.0,
            "timestamp"    : "",
        }


# ── 싱글턴 ──────────────────────────────────
_fdc_agent_instance = None

def get_fdc_agent() -> FDCAgent:
    global _fdc_agent_instance
    if _fdc_agent_instance is None:
        if not DATA_PATH.exists():
            raise FileNotFoundError(f"센서 데이터 없음: {DATA_PATH}")
        df = pd.read_csv(str(DATA_PATH), parse_dates=["timestamp"])
        _fdc_agent_instance = FDCAgent(df)
    return _fdc_agent_instance


# ── 단독 실행 테스트 ────────────────────────
if __name__ == "__main__":
    agent = get_fdc_agent()
    for chamber in ["CH-01", "CH-02", "CH-03", "CH-04", "CH-05", "CH-06"]:
        result = agent.analyze_latest(chamber)
        print(f"\n[{chamber}] 상태: {result['status']}")
        print(f"  요약: {result['summary']}")
        for a in result["anomalies"]:
            print(f"  이상: {a['sensor_name']} = {a['value']} {a['unit']} (Z={a['zscore']}, {a['level']})")
        for d in result["drift_sensors"]:
            print(f"  드리프트: {d['sensor_name']} {d['direction']} (기울기={d['slope']})")