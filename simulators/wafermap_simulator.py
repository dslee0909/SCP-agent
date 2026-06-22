"""
Realtime wafer-map simulator for SCP Agent.

It watches realtime sensor summaries from the FastAPI server and generates a
matching 26x26 wafer map when a wafer process cycle is complete. This keeps the
same chamber_id, lot_id, wafer_id, and process time window as the sensor stream.

Run with the equipment simulator:

    python api_server.py
    python simulators/equipment_simulator.py --scenario rf_drift --chamber ALL --target-chamber CH-01
    python simulators/wafermap_simulator.py
"""

from __future__ import annotations

import argparse
import math
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Optional

import numpy as np
import requests


MAP_SIZE = 26
PASS_DIE = 0
FAIL_DIE = 1
OUTSIDE_WAFER = 2


@dataclass
class WaferAccumulator:
    chamber_id: str
    lot_id: str
    wafer_id: str
    scenario: str
    process_start_time: str
    process_end_time: str
    samples: int = 0
    max_rf_dev: float = 0.0
    max_pressure_dev: float = 0.0
    max_cl2_drop: float = 0.0
    max_reflected_power_dev: float = 0.0
    max_chuck_temp_dev: float = 0.0
    endpoint_loss: float = 0.0
    statuses: List[str] = field(default_factory=list)

    def update(self, chamber_state: dict) -> None:
        latest = chamber_state.get("latest", {})
        setpoints = chamber_state.get("setpoints", {})
        self.samples += 1
        self.process_end_time = chamber_state["timestamp"]
        self.scenario = chamber_state.get("scenario", self.scenario)
        self.statuses.append(chamber_state.get("status", "normal"))

        rf_dev = latest.get("rf_power", 0.0) - setpoints.get("rf_power", 0.0)
        pressure_dev = abs(latest.get("pressure", 0.0) - setpoints.get("pressure", 0.0))
        cl2_drop = setpoints.get("gas_flow_cl2", 0.0) - latest.get("gas_flow_cl2", 0.0)
        reflected_dev = latest.get("rf_reflected_power", 0.0) - setpoints.get("rf_reflected_power", 0.0)
        chuck_center_dev = abs(latest.get("chuck_temp_center", 0.0) - setpoints.get("chuck_temp_center", 0.0))
        chuck_edge_dev = abs(latest.get("chuck_temp_edge", 0.0) - setpoints.get("chuck_temp_edge", 0.0))
        chuck_temp_dev = max(chuck_center_dev, chuck_edge_dev)
        endpoint_loss = max(0.0, setpoints.get("endpoint_signal", 0.0) - latest.get("endpoint_signal", 0.0))

        self.max_rf_dev = max(self.max_rf_dev, rf_dev)
        self.max_pressure_dev = max(self.max_pressure_dev, pressure_dev)
        self.max_cl2_drop = max(self.max_cl2_drop, cl2_drop)
        self.max_reflected_power_dev = max(self.max_reflected_power_dev, reflected_dev)
        self.max_chuck_temp_dev = max(self.max_chuck_temp_dev, chuck_temp_dev)
        self.endpoint_loss = max(self.endpoint_loss, endpoint_loss)

    def summary(self) -> Dict[str, float]:
        warning_ratio = sum(1 for s in self.statuses if s in ("warning", "anomaly")) / max(1, len(self.statuses))
        return {
            "samples": float(self.samples),
            "max_rf_deviation": round(self.max_rf_dev, 4),
            "max_pressure_deviation": round(self.max_pressure_dev, 4),
            "max_cl2_drop": round(self.max_cl2_drop, 4),
            "max_reflected_power_deviation": round(self.max_reflected_power_dev, 4),
            "max_chuck_temp_deviation": round(self.max_chuck_temp_dev, 4),
            "endpoint_loss": round(self.endpoint_loss, 4),
            "warning_ratio": round(warning_ratio, 4),
        }


def wafer_mask(size: int = MAP_SIZE) -> np.ndarray:
    yy, xx = np.mgrid[:size, :size]
    center = (size - 1) / 2.0
    rr = np.sqrt((xx - center) ** 2 + (yy - center) ** 2)
    return rr <= center - 0.8


def base_map() -> np.ndarray:
    arr = np.full((MAP_SIZE, MAP_SIZE), OUTSIDE_WAFER, dtype=np.int8)
    arr[wafer_mask()] = PASS_DIE
    return arr


def valid_coords() -> np.ndarray:
    return np.argwhere(wafer_mask())


def target_fail_count(defect_rate: float) -> int:
    return max(0, int(round(len(valid_coords()) * defect_rate)))


def add_random_noise(arr: np.ndarray, rng: random.Random, count: int) -> None:
    coords = valid_coords()
    if count <= 0:
        return
    chosen = rng.sample(range(len(coords)), min(count, len(coords)))
    for idx in chosen:
        y, x = coords[idx]
        arr[y, x] = FAIL_DIE


def add_edge_ring(arr: np.ndarray, rng: random.Random, count: int) -> None:
    yy, xx = np.mgrid[:MAP_SIZE, :MAP_SIZE]
    center = (MAP_SIZE - 1) / 2.0
    rr = np.sqrt((xx - center) ** 2 + (yy - center) ** 2)
    mask = wafer_mask() & (rr >= 9.3)
    coords = np.argwhere(mask)
    rng.shuffle(coords)
    for y, x in coords[:count]:
        arr[y, x] = FAIL_DIE


def add_center(arr: np.ndarray, rng: random.Random, count: int) -> None:
    yy, xx = np.mgrid[:MAP_SIZE, :MAP_SIZE]
    center = (MAP_SIZE - 1) / 2.0
    rr = np.sqrt((xx - center) ** 2 + (yy - center) ** 2)
    coords = np.argwhere(wafer_mask() & (rr <= 4.6))
    rng.shuffle(coords)
    for y, x in coords[:count]:
        arr[y, x] = FAIL_DIE


def add_donut(arr: np.ndarray, rng: random.Random, count: int) -> None:
    yy, xx = np.mgrid[:MAP_SIZE, :MAP_SIZE]
    center = (MAP_SIZE - 1) / 2.0
    rr = np.sqrt((xx - center) ** 2 + (yy - center) ** 2)
    coords = np.argwhere(wafer_mask() & (rr >= 5.3) & (rr <= 8.1))
    rng.shuffle(coords)
    for y, x in coords[:count]:
        arr[y, x] = FAIL_DIE


def add_cluster(arr: np.ndarray, rng: random.Random, count: int) -> None:
    coords = valid_coords()
    cy, cx = coords[rng.randrange(len(coords))]
    candidates = []
    for y, x in coords:
        d = math.sqrt((y - cy) ** 2 + (x - cx) ** 2)
        if d <= 4.8:
            candidates.append((d + rng.random() * 0.25, y, x))
    candidates.sort()
    for _, y, x in candidates[:count]:
        arr[y, x] = FAIL_DIE


def add_scratch(arr: np.ndarray, rng: random.Random, count: int) -> None:
    angle = rng.uniform(0, math.pi)
    center = (MAP_SIZE - 1) / 2.0
    coords = []
    for y, x in valid_coords():
        dx, dy = x - center, y - center
        distance = abs(math.sin(angle) * dx - math.cos(angle) * dy)
        if distance <= 0.9:
            coords.append((abs(dx) + abs(dy) + rng.random(), y, x))
    coords.sort()
    for _, y, x in coords[:count]:
        arr[y, x] = FAIL_DIE


def infer_defect(summary: Dict[str, float], scenario: str) -> tuple[str, float]:
    if scenario == "normal" and summary.get("warning_ratio", 0.0) == 0:
        return "none", 0.008 + 0.012 * random.random()

    rf_score = max(0.0, summary["max_rf_deviation"]) / 24.0
    pressure_score = summary["max_pressure_deviation"] / 5.0
    flow_score = summary["max_cl2_drop"] / 10.0
    reflected_score = summary["max_reflected_power_deviation"] / 14.0
    chuck_score = summary.get("max_chuck_temp_deviation", 0.0) / 5.0
    endpoint_score = summary.get("endpoint_loss", 0.0) / 0.30
    warning_score = summary["warning_ratio"]
    severity = max(rf_score, pressure_score, flow_score, reflected_score, chuck_score, endpoint_score, warning_score)
    severity = min(1.0, max(0.0, severity))

    if scenario == "rf_drift" or rf_score >= 0.35:
        defect = "Edge-Ring"
    elif scenario == "chuck_temp_drift" or chuck_score >= 0.45:
        defect = "Edge-Loc"
    elif scenario == "pressure_instability" or pressure_score >= 0.45:
        defect = "Donut" if pressure_score > 0.7 else "Center"
    elif scenario == "gas_flow_drop" or flow_score >= 0.45:
        defect = "Loc. Cluster"
    elif scenario == "endpoint_abnormal" or endpoint_score >= 0.55:
        defect = "Near-full"
    elif scenario == "reflected_power_spike" or reflected_score >= 0.55:
        defect = "Random"
    else:
        defect = "none"

    if defect == "none":
        defect_rate = 0.008 + 0.012 * random.random()
    else:
        defect_rate = 0.025 + 0.20 * severity
    return defect, min(0.32, defect_rate)


def generate_wafer_map(defect_type: str, defect_rate: float, seed: int) -> np.ndarray:
    rng = random.Random(seed)
    arr = base_map()
    count = target_fail_count(defect_rate)
    noise_count = max(1, int(count * 0.12)) if defect_type != "none" else count

    if defect_type == "Edge-Ring":
        add_edge_ring(arr, rng, count)
    elif defect_type == "Center":
        add_center(arr, rng, count)
    elif defect_type == "Donut":
        add_donut(arr, rng, count)
    elif defect_type == "Loc. Cluster":
        add_cluster(arr, rng, count)
    elif defect_type == "Scratch":
        add_scratch(arr, rng, count)
    elif defect_type == "Random":
        add_random_noise(arr, rng, count)

    add_random_noise(arr, rng, noise_count)
    return arr


def actual_defect_rate(arr: np.ndarray) -> float:
    valid = arr[arr != OUTSIDE_WAFER]
    return float((valid == FAIL_DIE).sum() / max(1, len(valid)))


def should_finalize(chamber_state: dict, seen: set[str], min_samples: int) -> bool:
    wafer_id = chamber_state.get("wafer_id")
    if not wafer_id or wafer_id in seen:
        return False
    step_name = chamber_state.get("step_name")
    elapsed = float(chamber_state.get("step_elapsed_s", 0.0))
    duration = float(chamber_state.get("step_duration_s", 1.0))
    return step_name == "PURGE" and elapsed >= max(2.0, duration * 0.5)


def post_wafermap(server: str, accumulator: WaferAccumulator, seed: int, run_id: str | None) -> Optional[dict]:
    summary = accumulator.summary()
    defect_type, planned_rate = infer_defect(summary, accumulator.scenario)
    arr = generate_wafer_map(defect_type, planned_rate, seed=seed)
    rate = actual_defect_rate(arr)
    inspection_time = (
        datetime.fromisoformat(accumulator.process_end_time.replace("Z", "+00:00")) + timedelta(minutes=5)
    ).isoformat()
    payload = {
        "run_id": run_id,
        "timestamp": inspection_time,
        "inspection_time": inspection_time,
        "chamber_id": accumulator.chamber_id,
        "lot_id": accumulator.lot_id,
        "wafer_id": accumulator.wafer_id,
        "process_start_time": accumulator.process_start_time,
        "process_end_time": accumulator.process_end_time,
        "defect_type": defect_type,
        "defect_rate": rate,
        "scenario": accumulator.scenario,
        "linked_sensor_summary": summary,
        "map_values": arr.tolist(),
    }
    resp = requests.post(f"{server}/api/ingest/wafermap", json=payload, timeout=5)
    resp.raise_for_status()
    return resp.json()


def run(args: argparse.Namespace) -> None:
    active: Dict[str, WaferAccumulator] = {}
    finalized: set[str] = set()
    seed = args.seed
    print(f"[wafer-sim] polling {args.server}/api/realtime/chambers")

    while args.samples <= 0 or len(finalized) < args.samples:
        try:
            data = requests.get(f"{args.server}/api/realtime/chambers", timeout=5).json()
        except requests.RequestException as exc:
            print(f"[wafer-sim][wait] realtime server unavailable: {exc}")
            time.sleep(args.interval)
            continue

        for chamber_id, state in data.get("chambers", {}).items():
            wafer_id = state.get("wafer_id")
            if not wafer_id:
                continue

            acc = active.get(chamber_id)
            if acc is None or acc.wafer_id != wafer_id:
                active[chamber_id] = WaferAccumulator(
                    chamber_id=chamber_id,
                    lot_id=state.get("lot_id") or wafer_id.split("-W")[0],
                    wafer_id=wafer_id,
                    scenario=state.get("scenario", "normal"),
                    process_start_time=state["timestamp"],
                    process_end_time=state["timestamp"],
                )
                acc = active[chamber_id]

            acc.update(state)

            ready_for_inspection = should_finalize(state, finalized, args.min_samples)
            ready_for_bootstrap = args.allow_partial_finalize and acc.wafer_id not in finalized
            if acc.samples >= args.min_samples and (ready_for_inspection or ready_for_bootstrap):
                try:
                    seed += 1
                    result = post_wafermap(args.server, acc, seed, args.run_id)
                    finalized.add(acc.wafer_id)
                    print(
                        f"[wafer-sim] {acc.chamber_id} {acc.wafer_id} "
                        f"generated {result['defect_type']} -> {result['map_file']}"
                    )
                except requests.RequestException as exc:
                    print(f"[wafer-sim][error] upload failed for {acc.wafer_id}: {exc}")

        time.sleep(args.interval)


def parse_args(argv: Iterable[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SCP Agent realtime wafer-map simulator")
    parser.add_argument("--server", default="http://localhost:8000")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--samples", type=int, default=0, help="number of wafer maps to generate; 0 runs forever")
    parser.add_argument("--min-samples", type=int, default=20)
    parser.add_argument("--allow-partial-finalize", action="store_true")
    parser.add_argument("--seed", type=int, default=2026)
    return parser.parse_args(argv)


if __name__ == "__main__":
    run(parse_args())
