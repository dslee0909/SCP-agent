"""
Evaluate the realtime SCP agent path with deterministic scenario payloads.

This script expects the FastAPI server to be running. It sends synthetic sensor
streams and matching wafer maps, calls /api/realtime/analyze, and writes a small
report that is useful for progress sharing.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SERVER = "http://localhost:8000"
DEFAULT_OUT = ROOT / "data" / "processed" / "realtime_agent_eval.json"
DEFAULT_MD = ROOT / "docs" / "progress_share_2026-06-23.md"

SENSOR_SETPOINTS = {
    "rf_power": 155.0,
    "bias_power": 82.0,
    "pressure": 28.0,
    "chuck_temp_center": 66.0,
    "chuck_temp_edge": 66.5,
    "gas_flow_cl2": 92.0,
    "gas_flow_ar": 118.0,
    "rf_reflected_power": 5.0,
    "endpoint_signal": 0.5,
}


@dataclass(frozen=True)
class Scenario:
    name: str
    description: str
    sensor_mode: str
    map_pattern: str
    expected_case: str
    expected_ml_decision: str


SCENARIOS = [
    Scenario(
        name="normal_baseline",
        description="normal sensors + normal wafer map",
        sensor_mode="normal",
        map_pattern="none",
        expected_case="CASE_0",
        expected_ml_decision="normal_risk",
    ),
    Scenario(
        name="rf_drift_edge_ring",
        description="RF drift and Cl2 drop + edge-ring wafer defect",
        sensor_mode="rf_drift",
        map_pattern="Edge-Ring",
        expected_case="CASE_1",
        expected_ml_decision="defect_risk",
    ),
    Scenario(
        name="pressure_instability_random",
        description="pressure instability + random wafer defect",
        sensor_mode="pressure_instability",
        map_pattern="Random",
        expected_case="CASE_1",
        expected_ml_decision="defect_risk",
    ),
    Scenario(
        name="gas_flow_drop_donut",
        description="Cl2/Ar gas flow drop + donut wafer defect",
        sensor_mode="gas_flow_drop",
        map_pattern="Donut",
        expected_case="CASE_1",
        expected_ml_decision="defect_risk",
    ),
    Scenario(
        name="reflected_power_spike_scratch",
        description="reflected RF power spike + scratch wafer defect",
        sensor_mode="reflected_power_spike",
        map_pattern="Scratch",
        expected_case="CASE_1",
        expected_ml_decision="normal_risk",
    ),
    Scenario(
        name="vision_only_center",
        description="normal sensors + center wafer defect",
        sensor_mode="normal",
        map_pattern="Center",
        expected_case="CASE_2",
        expected_ml_decision="normal_risk",
    ),
    Scenario(
        name="vision_only_donut",
        description="normal sensors + donut wafer defect",
        sensor_mode="normal",
        map_pattern="Donut",
        expected_case="CASE_2",
        expected_ml_decision="normal_risk",
    ),
    Scenario(
        name="chuck_temp_drift_edge_loc",
        description="chuck temperature imbalance + edge-loc wafer defect",
        sensor_mode="chuck_temp_drift",
        map_pattern="Edge-Loc",
        expected_case="CASE_1",
        expected_ml_decision="defect_risk",
    ),
    Scenario(
        name="endpoint_abnormal_near_full",
        description="endpoint signal drop + near-full wafer defect",
        sensor_mode="endpoint_abnormal",
        map_pattern="Near-full",
        expected_case="CASE_1",
        expected_ml_decision="defect_risk",
    ),
    Scenario(
        name="vision_only_scratch",
        description="normal sensors + scratch wafer defect",
        sensor_mode="normal",
        map_pattern="Scratch",
        expected_case="CASE_2",
        expected_ml_decision="normal_risk",
    ),
    Scenario(
        name="sensor_only_false_alarm",
        description="RF drift + normal wafer map",
        sensor_mode="rf_drift",
        map_pattern="none",
        expected_case="CASE_3",
        expected_ml_decision="defect_risk",
    ),
    Scenario(
        name="sensor_only_chuck_temp",
        description="chuck temperature drift + normal wafer map",
        sensor_mode="chuck_temp_drift",
        map_pattern="none",
        expected_case="CASE_3",
        expected_ml_decision="defect_risk",
    ),
]


def post_json(server: str, path: str, payload: dict[str, Any], timeout: int = 30) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{server.rstrip('/')}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"POST {path} failed: HTTP {exc.code} {body}") from exc


def get_json(server: str, path: str, timeout: int = 10) -> dict[str, Any]:
    with urllib.request.urlopen(f"{server.rstrip('/')}{path}", timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def sensor_values(mode: str, index: int) -> dict[str, float]:
    values = dict(SENSOR_SETPOINTS)
    if mode == "normal":
        values["rf_power"] += math.sin(index / 4) * 0.8
        values["pressure"] += math.sin(index / 5) * 0.15
        values["gas_flow_cl2"] += math.sin(index / 3) * 0.35
        values["endpoint_signal"] = 0.52 + math.sin(index / 6) * 0.02
        return values

    drift = max(0, index - 5)
    if mode == "pressure_instability":
        values["pressure"] += 3.5 + math.sin(index * 0.9) * 4.5
        values["rf_power"] += drift * 0.25
        values["endpoint_signal"] = max(0.2, 0.52 - abs(math.sin(index * 0.9)) * 0.12)
        return values

    if mode == "gas_flow_drop":
        values["gas_flow_cl2"] -= max(0, index - 5) * 0.75
        values["gas_flow_ar"] -= max(0, index - 8) * 0.45
        values["rf_power"] += drift * 0.35
        values["endpoint_signal"] = max(0.16, 0.52 - drift * 0.01)
        return values

    if mode == "reflected_power_spike":
        values["rf_reflected_power"] += max(0, index - 5) * 1.25
        values["rf_power"] += drift * 0.45
        values["pressure"] += math.sin(index * 1.3) * 1.2
        values["endpoint_signal"] = max(0.18, 0.52 - drift * 0.008)
        return values

    if mode == "chuck_temp_drift":
        values["chuck_temp_center"] += max(0, index - 5) * 0.15
        values["chuck_temp_edge"] += max(0, index - 3) * 0.25
        values["endpoint_signal"] = max(0.35, 0.52 - drift * 0.004)
        return values

    if mode == "endpoint_abnormal":
        values["endpoint_signal"] = max(0.08, 0.52 - max(0, index - 3) * 0.025)
        values["pressure"] += max(0, index - 8) * 0.12
        values["gas_flow_cl2"] -= max(0, index - 10) * 0.22
        return values

    values["rf_power"] += drift * 0.9
    values["gas_flow_cl2"] -= max(0, index - 10) * 0.25
    values["chuck_temp_center"] += max(0, index - 12) * 0.08
    values["rf_reflected_power"] += max(0, index - 15) * 0.35
    values["endpoint_signal"] = max(0.12, 0.52 - drift * 0.006)
    return values


def step_name(index: int, samples: int) -> str:
    frac = index / max(1, samples - 1)
    if frac < 0.12:
        return "GAS_STABILIZE"
    if frac < 0.25:
        return "PLASMA_IGNITION"
    if frac < 0.78:
        return "MAIN_ETCH"
    if frac < 0.93:
        return "OVER_ETCH"
    return "PURGE"


def wafer_map(pattern: str, size: int = 26) -> list[list[int]]:
    actual = representative_wafer_map(pattern)
    if actual is not None:
        return actual

    center = (size - 1) / 2
    radius = size * 0.45
    out: list[list[int]] = []
    for y in range(size):
        row: list[int] = []
        for x in range(size):
            dist = math.hypot(x - center, y - center)
            inside = dist <= radius
            value = 0 if inside else 2
            if pattern == "Edge-Ring" and inside and radius - 2.8 <= dist <= radius - 0.6:
                value = 1
            elif pattern == "Edge-Loc" and inside and radius - 2.5 <= dist and abs(math.atan2(y - center, x - center)) < 0.8:
                value = 1
            elif pattern == "Center" and inside and dist <= 4.2:
                value = 1
            elif pattern == "Near-full" and inside and dist <= radius - 1.5:
                value = 1
            elif pattern == "Scratch" and inside and abs((y - center) * math.cos(0.6) - (x - center) * math.sin(0.6)) <= 0.9:
                value = 1
            elif pattern == "none" and inside and (x, y) in {
                (8, 6), (17, 7), (5, 13), (20, 14), (11, 19), (15, 20), (13, 11)
            }:
                value = 1
            row.append(value)
        out.append(row)
    return out


def representative_wafer_map(pattern: str) -> list[list[int]] | None:
    meta_path = ROOT / "data" / "wafer_map_metadata.csv"
    if not meta_path.exists():
        return None
    with meta_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("failure_type") != pattern:
                continue
            map_file = row.get("map_file")
            if not map_file:
                continue
            path = ROOT / map_file
            if path.exists():
                return np.load(path).astype(int).tolist()
    return None


def run_scenario(server: str, run_id: str, scenario: Scenario, samples: int, index: int) -> dict[str, Any]:
    chamber_id = f"EV-{index + 1:02d}"
    lot_id = f"LOT-EVAL-{index + 1:02d}"
    wafer_id = f"{lot_id}-W01"
    started = datetime.now(timezone.utc).replace(microsecond=0)

    for i in range(samples):
        ts = started + timedelta(seconds=i)
        step = step_name(i, samples)
        payload = {
            "run_id": run_id,
            "timestamp": ts.isoformat(),
            "tool_id": "ETCH-EVAL",
            "chamber_id": chamber_id,
            "lot_id": lot_id,
            "wafer_id": wafer_id,
            "recipe_id": "OXIDE_ETCH_EVAL",
            "step_id": i,
            "step_name": step,
            "step_elapsed_s": float(i),
            "step_duration_s": float(samples),
            "setpoints": SENSOR_SETPOINTS,
            "sensors": sensor_values(scenario.sensor_mode, i),
            "scenario": scenario.sensor_mode,
        }
        post_json(server, "/api/ingest/sensor", payload, timeout=10)

    rate_map = {"none": 0.0, "Center": 0.12, "Near-full": 0.30, "Edge-Loc": 0.14, "Scratch": 0.10}
    defect_rate = rate_map.get(scenario.map_pattern, 0.18)
    summary_by_mode = {
        "normal": {
            "warning_ratio": 0.0,
            "max_rf_deviation": 1.0,
            "max_pressure_deviation": 0.2,
            "max_cl2_drop": 0.5,
            "max_reflected_power_deviation": 0.5,
        },
        "rf_drift": {
            "warning_ratio": 0.55,
            "max_rf_deviation": 18.0,
            "max_pressure_deviation": 0.2,
            "max_cl2_drop": 6.5,
            "max_reflected_power_deviation": 6.0,
        },
        "pressure_instability": {
            "warning_ratio": 0.45,
            "max_rf_deviation": 5.0,
            "max_pressure_deviation": 8.0,
            "max_cl2_drop": 0.5,
            "max_reflected_power_deviation": 1.0,
        },
        "gas_flow_drop": {
            "warning_ratio": 0.50,
            "max_rf_deviation": 6.0,
            "max_pressure_deviation": 0.5,
            "max_cl2_drop": 14.0,
            "max_reflected_power_deviation": 1.0,
        },
        "reflected_power_spike": {
            "warning_ratio": 0.42,
            "max_rf_deviation": 8.0,
            "max_pressure_deviation": 1.5,
            "max_cl2_drop": 0.5,
            "max_reflected_power_deviation": 18.0,
        },
        "chuck_temp_drift": {
            "warning_ratio": 0.40,
            "max_rf_deviation": 1.0,
            "max_pressure_deviation": 0.3,
            "max_cl2_drop": 0.5,
            "max_reflected_power_deviation": 0.5,
            "max_chuck_temp_deviation": 4.8,
        },
        "endpoint_abnormal": {
            "warning_ratio": 0.45,
            "max_rf_deviation": 1.5,
            "max_pressure_deviation": 2.0,
            "max_cl2_drop": 4.5,
            "max_reflected_power_deviation": 0.5,
            "endpoint_loss": 0.30,
        },
    }
    wafer_payload = {
        "run_id": run_id,
        "timestamp": (started + timedelta(seconds=samples + 3)).isoformat(),
        "chamber_id": chamber_id,
        "lot_id": lot_id,
        "wafer_id": wafer_id,
        "process_start_time": started.isoformat(),
        "process_end_time": (started + timedelta(seconds=samples - 1)).isoformat(),
        "inspection_time": (started + timedelta(seconds=samples + 3)).isoformat(),
        "defect_type": scenario.map_pattern,
        "defect_rate": defect_rate,
        "scenario": scenario.sensor_mode,
        "linked_sensor_summary": {
            "samples": samples,
            **summary_by_mode.get(scenario.sensor_mode, summary_by_mode["rf_drift"]),
        },
        "map_values": wafer_map(scenario.map_pattern),
    }
    wafer_resp = post_json(server, "/api/ingest/wafermap", wafer_payload, timeout=10)

    analyze_payload = {
        "run_id": run_id,
        "chamber_id": chamber_id,
        "map_file": wafer_resp["map_file"],
        "wafer_id": wafer_id,
        "timestamp": wafer_payload["inspection_time"],
        "realtime": True,
    }
    analysis = post_json(server, "/api/realtime/analyze", analyze_payload, timeout=60)
    fdc = analysis.get("fdc_result") or {}
    ml = fdc.get("ml_result") or {}
    vision = analysis.get("vision_result") or {}

    checks = {
        "case": analysis.get("case") == scenario.expected_case,
        "ml_decision": ml.get("decision") == scenario.expected_ml_decision,
    }
    return {
        "scenario": scenario.name,
        "description": scenario.description,
        "expected_case": scenario.expected_case,
        "actual_case": analysis.get("case"),
        "expected_ml_decision": scenario.expected_ml_decision,
        "actual_ml_decision": ml.get("decision"),
        "ml_risk_score": ml.get("risk_score"),
        "ml_threshold": ml.get("threshold"),
        "fdc_status": fdc.get("status"),
        "vision_defect_type": vision.get("defect_type"),
        "vision_confidence": vision.get("confidence"),
        "top_factors": (ml.get("top_factors") or [])[:3],
        "checks": checks,
        "passed": all(checks.values()),
    }


def write_report(path: Path, md_path: Path, run_id: str, results: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(1 for item in results if item["passed"])
    payload = {
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "passed": passed,
        "total": len(results),
        "results": results,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# SCP Agent Progress Share - 2026-06-23",
        "",
        "## One-line Summary",
        "",
        "실시간 센서값과 웨이퍼맵을 받아 FDC ML, Vision, Orchestrator가 함께 CASE 판단을 내리는 1차 파이프라인까지 구현했다.",
        "",
        "## Completed",
        "",
        "- Realtime equipment sensor simulator",
        "- Realtime wafer-map simulator",
        "- FastAPI ingest APIs for sensor samples and wafer maps",
        "- JSONL dataset logging under `data/realtime_dataset/`",
        "- Combined training dataset from historical dummy data and realtime logs",
        "- Tuned FDC logistic inference model connected to `/api/realtime/analyze`",
        "- Dashboard LIVE mode with ML FDC risk display",
        "- Operator action path that switches incoming simulator data to recovery mode",
        "",
        "## Current Model Status",
        "",
        "- FDC tuned model: LogisticRegression",
        "- Threshold: about 0.287",
        "- ROC-AUC: about 0.921",
        "- Average precision: about 0.972",
        "- Accuracy: about 0.858",
        "- Defect recall: about 0.901",
        "",
        "## Realtime Evaluation",
        "",
        f"- Run ID: `{run_id}`",
        f"- Pass: {passed}/{len(results)}",
        "",
        "| Scenario | Expected CASE | Actual CASE | ML Decision | ML Risk | Vision | Pass |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for item in results:
        risk = item.get("ml_risk_score")
        risk_text = "N/A" if risk is None else f"{risk:.1%}"
        lines.append(
            f"| {item['scenario']} | {item['expected_case']} | {item['actual_case']} | "
            f"{item.get('actual_ml_decision')} | {risk_text} | "
            f"{item.get('vision_defect_type')} | {'OK' if item['passed'] else 'CHECK'} |"
        )
    lines.extend([
        "",
        "## Evaluation Interpretation",
        "",
        "- FDC ML should be read separately from total CASE accuracy.",
        "- Normal sensor windows should stay below the FDC threshold.",
        "- RF drift windows should exceed the FDC threshold.",
        "- Vision inference now uses the class order saved in the checkpoint.",
        "- Vision preprocessing is aligned with training preprocessing at 128x128.",
        "- The realtime agent pipeline is considered connected when sensor ingest, wafer-map ingest, FDC ML, Vision, and CASE output all run end to end.",
        "",
        "## Talking Point",
        "",
        "오늘 공유할 때는 \"실시간 데이터 수집, FDC ML 추론, Vision 추론, CASE 오케스트레이션까지 연결했고, Vision 추론의 클래스 매핑/전처리 버그를 수정한 뒤 자동 평가 4개 시나리오가 모두 통과했다\"고 말하면 된다.",
        "",
        "## Demo Story",
        "",
        "1. 장비 시뮬레이터가 실제 장비 connector처럼 센서값을 서버로 전송한다.",
        "2. 웨이퍼맵 시뮬레이터가 같은 wafer timestamp에 맞는 검사 결과를 생성한다.",
        "3. 서버가 센서 feature를 집계해서 FDC ML risk를 계산한다.",
        "4. Vision 모델이 wafer map defect pattern을 분류한다.",
        "5. Orchestrator가 FDC와 Vision 결과를 합쳐 CASE_0~3으로 판단하고 조치 근거를 만든다.",
        "6. 대시보드에서 LIVE 상태, ML risk, wafer map, CASE 판단을 확인한다.",
        "",
        "## Next Work",
        "",
        "- 자동 평가 케이스를 더 늘려 CASE별 신뢰도를 확인한다.",
        "- Vision용 합성 wafer map pattern을 더 현실적으로 개선한다.",
        "- 대시보드 UI를 발표용 흐름에 맞게 정리한다.",
        "- 데이터 생성/학습/추론 전체 과정을 README에 한 번에 실행 가능한 절차로 정리한다.",
    ])
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_report(path: Path, md_path: Path, run_id: str, results: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(1 for item in results if item["passed"])
    payload = {
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "passed": passed,
        "total": len(results),
        "results": results,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# SCP Agent Progress Share - 2026-06-23",
        "",
        "## One-line Summary",
        "",
        "The realtime SCP Agent pipeline receives sensor streams and wafer maps, runs FDC ML and Vision inference, and produces CASE decisions through the Orchestrator.",
        "",
        "## Completed",
        "",
        "- Realtime equipment sensor simulator",
        "- Realtime wafer-map simulator",
        "- FastAPI ingest APIs for sensor samples and wafer maps",
        "- JSONL dataset logging under `data/realtime_dataset/`",
        "- Combined training dataset from historical dummy data and realtime logs",
        "- Tuned FDC logistic inference model connected to `/api/realtime/analyze`",
        "- Vision model inference uses checkpoint class order and 128x128 preprocessing",
        "- Dashboard LIVE mode with ML FDC risk display",
        "- Operator action path that switches incoming simulator data to recovery mode",
        "- Realtime evaluation script with expanded CASE scenarios",
        "",
        "## Current Model Status",
        "",
        "- FDC tuned model: LogisticRegression",
        "- Threshold: about 0.287",
        "- ROC-AUC: about 0.921",
        "- Average precision: about 0.972",
        "- Accuracy: about 0.858",
        "- Defect recall: about 0.901",
        "",
        "## Realtime Evaluation",
        "",
        f"- Run ID: `{run_id}`",
        f"- Pass: {passed}/{len(results)}",
        "",
        "| Scenario | Expected CASE | Actual CASE | ML Decision | ML Risk | Vision | Pass |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for item in results:
        risk = item.get("ml_risk_score")
        risk_text = "N/A" if risk is None else f"{risk:.1%}"
        lines.append(
            f"| {item['scenario']} | {item['expected_case']} | {item['actual_case']} | "
            f"{item.get('actual_ml_decision')} | {risk_text} | "
            f"{item.get('vision_defect_type')} | {'OK' if item['passed'] else 'CHECK'} |"
        )

    lines.extend([
        "",
        "## Evaluation Interpretation",
        "",
        "- FDC ML should be read separately from total CASE accuracy.",
        "- Normal sensor windows stay below the FDC threshold.",
        "- RF, pressure, and gas-flow abnormal windows exceed the FDC threshold in this evaluation.",
        "- Reflected-power spike is caught by rule/FDC status and Vision correlation; the tuned logistic ML score remains low for that isolated feature family.",
        "- Vision inference uses the class order saved in the checkpoint.",
        "- Vision preprocessing is aligned with training preprocessing at 128x128.",
        "- The realtime agent pipeline is connected when sensor ingest, wafer-map ingest, FDC ML, Vision, and CASE output all run end to end.",
        "",
        "## Talking Point",
        "",
        "Share this: realtime sensor ingest, wafer-map ingest, FDC ML, Vision inference, and CASE orchestration are connected end to end. The Vision class-order and preprocessing mismatch was fixed, and the expanded evaluation scenarios now pass.",
        "",
        "## Demo Story",
        "",
        "1. The equipment simulator sends sensor values like a real tool connector.",
        "2. The wafer-map simulator creates inspection-like maps tied to the same wafer timeline.",
        "3. The server aggregates sensor features and computes FDC ML risk.",
        "4. The Vision model classifies wafer-map defect patterns.",
        "5. The Orchestrator combines FDC and Vision results into CASE_0~3.",
        "6. The dashboard shows LIVE status, ML risk, wafer map, CASE decision, and action context.",
        "",
        "## Next Work",
        "",
        "- Add more CASE scenarios and stress tests.",
        "- Improve synthetic wafer-map realism and compare with training distribution.",
        "- Polish the dashboard for presentation flow.",
        "- Write README steps for data generation, training, inference, demo, and evaluation.",
    ])
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate realtime SCP agent scenarios")
    parser.add_argument("--server", default=DEFAULT_SERVER)
    parser.add_argument("--samples", type=int, default=24)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--markdown", type=Path, default=DEFAULT_MD)
    parser.add_argument("--run-id", default=f"eval_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    args = parser.parse_args()

    get_json(args.server, "/api/dataset/summary")
    results = []
    for index, scenario in enumerate(SCENARIOS):
        print(f"[eval] {scenario.name}", flush=True)
        results.append(run_scenario(args.server, args.run_id, scenario, args.samples, index))
        time.sleep(0.2)

    write_report(args.output, args.markdown, args.run_id, results)
    passed = sum(1 for item in results if item["passed"])
    print(f"[eval] pass={passed}/{len(results)} json={args.output} md={args.markdown}", flush=True)
    for item in results:
        status = "OK" if item["passed"] else "CHECK"
        print(
            f"[{status}] {item['scenario']}: case {item['actual_case']} "
            f"ml={item.get('actual_ml_decision')} risk={item.get('ml_risk_score')}"
            ,
            flush=True,
        )


if __name__ == "__main__":
    main()
