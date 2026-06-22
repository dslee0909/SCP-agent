"""
Equipment sensor simulator for SCP Agent.

This script plays the role of an etch tool connector. It generates plausible
recipe-step sensor payloads and sends them to FastAPI:

    python simulators/equipment_simulator.py --scenario rf_drift --chamber CH-01

The current implementation is intentionally lightweight. It is not a physics
solver; it is a controllable process-data simulator shaped by common plasma
etch monitoring signals: RF power, pressure, gas flows, chuck temperature,
reflected RF power, and endpoint/OES-like progress signal.
"""

from __future__ import annotations

import argparse
import math
import random
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Iterable, List

import requests


SENSORS = [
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


@dataclass(frozen=True)
class RecipeStep:
    step_id: int
    name: str
    duration_s: int
    setpoints: Dict[str, float]


RECIPE_ID = "ETCH_EDGE_A"
RECIPE: List[RecipeStep] = [
    RecipeStep(
        0,
        "IDLE",
        6,
        {
            "rf_power": 0.0,
            "bias_power": 0.0,
            "pressure": 42.0,
            "chuck_temp_center": 20.0,
            "chuck_temp_edge": 20.0,
            "gas_flow_cl2": 0.0,
            "gas_flow_ar": 0.0,
            "rf_reflected_power": 0.0,
            "endpoint_signal": 0.05,
        },
    ),
    RecipeStep(
        1,
        "GAS_STABILIZE",
        8,
        {
            "rf_power": 0.0,
            "bias_power": 0.0,
            "pressure": 32.0,
            "chuck_temp_center": 20.0,
            "chuck_temp_edge": 20.2,
            "gas_flow_cl2": 48.0,
            "gas_flow_ar": 86.0,
            "rf_reflected_power": 0.0,
            "endpoint_signal": 0.10,
        },
    ),
    RecipeStep(
        2,
        "PLASMA_IGNITION",
        5,
        {
            "rf_power": 125.0,
            "bias_power": 42.0,
            "pressure": 30.0,
            "chuck_temp_center": 20.1,
            "chuck_temp_edge": 20.5,
            "gas_flow_cl2": 52.0,
            "gas_flow_ar": 88.0,
            "rf_reflected_power": 7.0,
            "endpoint_signal": 0.22,
        },
    ),
    RecipeStep(
        3,
        "MAIN_ETCH",
        36,
        {
            "rf_power": 150.0,
            "bias_power": 55.0,
            "pressure": 28.0,
            "chuck_temp_center": 20.3,
            "chuck_temp_edge": 21.0,
            "gas_flow_cl2": 55.0,
            "gas_flow_ar": 90.0,
            "rf_reflected_power": 4.5,
            "endpoint_signal": 0.70,
        },
    ),
    RecipeStep(
        4,
        "OVER_ETCH",
        10,
        {
            "rf_power": 162.0,
            "bias_power": 58.0,
            "pressure": 25.5,
            "chuck_temp_center": 20.5,
            "chuck_temp_edge": 21.3,
            "gas_flow_cl2": 50.0,
            "gas_flow_ar": 85.0,
            "rf_reflected_power": 5.0,
            "endpoint_signal": 0.92,
        },
    ),
    RecipeStep(
        5,
        "PURGE",
        8,
        {
            "rf_power": 0.0,
            "bias_power": 0.0,
            "pressure": 58.0,
            "chuck_temp_center": 20.2,
            "chuck_temp_edge": 20.8,
            "gas_flow_cl2": 0.0,
            "gas_flow_ar": 65.0,
            "rf_reflected_power": 0.0,
            "endpoint_signal": 0.12,
        },
    ),
]


def step_at(cycle_second: int) -> tuple[RecipeStep, int, int]:
    elapsed = 0
    for step in RECIPE:
        if cycle_second < elapsed + step.duration_s:
            return step, cycle_second - elapsed, elapsed
        elapsed += step.duration_s
    return RECIPE[-1], RECIPE[-1].duration_s - 1, elapsed - RECIPE[-1].duration_s


def cycle_duration() -> int:
    return sum(step.duration_s for step in RECIPE)


def noise(sensor: str, scale: float) -> float:
    base = {
        "rf_power": 0.7,
        "bias_power": 0.4,
        "pressure": 0.18,
        "chuck_temp_center": 0.04,
        "chuck_temp_edge": 0.05,
        "gas_flow_cl2": 0.22,
        "gas_flow_ar": 0.28,
        "rf_reflected_power": 0.12,
        "endpoint_signal": 0.01,
    }.get(sensor, 0.1)
    return random.gauss(0, base * scale)


def response_alpha(sensor: str, step_name: str) -> float:
    if step_name in ("IDLE", "PURGE"):
        return 0.35
    if sensor in ("chuck_temp_center", "chuck_temp_edge"):
        return 0.08
    if sensor == "pressure":
        return 0.24
    if sensor.startswith("gas_flow"):
        return 0.30
    return 0.42


class ChamberState:
    def __init__(self, chamber_id: str, seed: int):
        self.chamber_id = chamber_id
        self.rng = random.Random(seed)
        self.values = dict(RECIPE[0].setpoints)
        self.lot_counter = 1000 + seed * 17
        self.wafer_index = 1
        self.start_offset = seed * 9

    def lot_id(self, tick: int) -> str:
        cycle_no = (tick + self.start_offset) // cycle_duration()
        return f"LOT-{self.lot_counter + cycle_no:04d}"

    def wafer_id(self, tick: int) -> str:
        cycle_no = (tick + self.start_offset) // cycle_duration()
        wafer_no = cycle_no % 25 + 1
        return f"{self.lot_id(tick)}-W{wafer_no:02d}"


def scenario_offsets(
    scenario: str,
    chamber_id: str,
    target_chamber: str,
    step: RecipeStep,
    seconds_in_step: int,
    tick: int,
) -> Dict[str, float]:
    offsets = {sensor: 0.0 for sensor in SENSORS}
    if chamber_id != target_chamber:
        return offsets

    active_etch = step.name in ("MAIN_ETCH", "OVER_ETCH")

    if scenario == "rf_drift" and active_etch:
        offsets["rf_power"] += min(24.0, max(0, tick - 25) * 0.22)
        offsets["rf_reflected_power"] += min(10.0, max(0, tick - 35) * 0.08)
        offsets["endpoint_signal"] -= min(0.12, max(0, tick - 35) * 0.0015)

    elif scenario == "pressure_instability" and active_etch:
        offsets["pressure"] += math.sin(tick * 1.7) * 3.8 + random.gauss(0, 0.9)
        offsets["rf_reflected_power"] += abs(math.sin(tick * 1.7)) * 3.5

    elif scenario == "gas_flow_drop" and active_etch and 12 <= seconds_in_step <= 28:
        offsets["gas_flow_cl2"] -= 9.5
        offsets["pressure"] -= 1.6
        offsets["endpoint_signal"] -= 0.08

    elif scenario == "reflected_power_spike" and step.name == "PLASMA_IGNITION":
        offsets["rf_reflected_power"] += 16.0 if seconds_in_step in (2, 3) else 0.0

    elif scenario == "chuck_temp_drift" and active_etch:
        offsets["chuck_temp_center"] += min(3.0, max(0, tick - 20) * 0.06)
        offsets["chuck_temp_edge"] += min(5.5, max(0, tick - 15) * 0.10)
        offsets["endpoint_signal"] -= min(0.06, max(0, tick - 30) * 0.001)

    elif scenario == "endpoint_abnormal" and active_etch:
        offsets["endpoint_signal"] -= min(0.35, max(0, tick - 10) * 0.012)
        offsets["pressure"] += min(2.5, max(0, tick - 20) * 0.05)
        offsets["gas_flow_cl2"] -= min(4.0, max(0, tick - 25) * 0.08)

    elif scenario == "post_pm_recovery" and active_etch:
        before_pm = tick < 80
        factor = 1.0 if before_pm else max(0.0, 1.0 - (tick - 80) / 45.0)
        offsets["rf_power"] += 18.0 * factor
        offsets["rf_reflected_power"] += 8.0 * factor

    return offsets


def generate_payload(
    chamber: ChamberState,
    tick: int,
    scenario: str,
    target_chamber: str,
    tool_id: str,
    noise_scale: float,
    run_id: str | None,
) -> dict:
    cycle_second = (tick + chamber.start_offset) % cycle_duration()
    step, seconds_in_step, _ = step_at(cycle_second)
    offsets = scenario_offsets(scenario, chamber.chamber_id, target_chamber, step, seconds_in_step, tick)

    sensors = {}
    setpoints = dict(step.setpoints)
    for sensor in SENSORS:
        target = setpoints[sensor] + offsets[sensor]
        alpha = response_alpha(sensor, step.name)
        chamber.values[sensor] = chamber.values[sensor] + alpha * (target - chamber.values[sensor])
        value = chamber.values[sensor] + noise(sensor, noise_scale)

        if sensor == "endpoint_signal":
            progress = seconds_in_step / max(1, step.duration_s - 1)
            if step.name == "MAIN_ETCH":
                value = 0.25 + 0.55 * progress + offsets[sensor] + noise(sensor, noise_scale)
            elif step.name == "OVER_ETCH":
                value = 0.80 + 0.15 * progress + offsets[sensor] + noise(sensor, noise_scale)
            value = min(1.0, max(0.0, value))
        else:
            value = max(0.0, value)

        sensors[sensor] = round(value, 4)

    return {
        "run_id": run_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tool_id": tool_id,
        "chamber_id": chamber.chamber_id,
        "lot_id": chamber.lot_id(tick),
        "wafer_id": chamber.wafer_id(tick),
        "recipe_id": RECIPE_ID,
        "step_id": step.step_id,
        "step_name": step.name,
        "step_elapsed_s": float(seconds_in_step),
        "step_duration_s": float(step.duration_s),
        "setpoints": setpoints,
        "sensors": sensors,
        "scenario": scenario,
    }


def chamber_ids(selected: str) -> List[str]:
    if selected.upper() == "ALL":
        return [f"CH-{i:02d}" for i in range(1, 7)]
    return [selected.upper()]


def fetch_control_action(server: str, chamber_id: str) -> dict | None:
    try:
        resp = requests.get(f"{server}/api/control/chamber/{chamber_id}", timeout=1.5)
        resp.raise_for_status()
        return resp.json().get("active")
    except requests.RequestException:
        return None


def run(args: argparse.Namespace) -> None:
    chambers = [ChamberState(ch, i + 1) for i, ch in enumerate(chamber_ids(args.chamber))]
    print(f"[sim] sending {len(chambers)} chamber(s) to {args.url}")
    print(f"[sim] scenario={args.scenario}, target={args.target_chamber}, interval={args.interval}s")

    tick = 0
    while args.samples <= 0 or tick < args.samples:
        for chamber in chambers:
            scenario = args.scenario
            target_chamber = args.target_chamber.upper()
            action = None if args.disable_control else fetch_control_action(args.server, chamber.chamber_id)
            if action and action.get("scenario_override"):
                scenario = action["scenario_override"]
                target_chamber = chamber.chamber_id

            payload = generate_payload(
                chamber=chamber,
                tick=tick,
                scenario=scenario,
                target_chamber=target_chamber,
                tool_id=args.tool_id,
                noise_scale=args.noise,
                run_id=args.run_id,
            )
            if args.dry_run:
                print(payload)
                continue

            try:
                resp = requests.post(args.url, json=payload, timeout=3)
                resp.raise_for_status()
                result = resp.json()
                if tick % args.print_every == 0 or result.get("status") != "normal":
                    print(
                        f"[{payload['timestamp']}] {payload['chamber_id']} "
                        f"{payload['step_name']} scenario={payload['scenario']} "
                        f"status={result.get('status')} "
                        f"anomalies={result.get('anomaly_count')}"
                    )
            except requests.RequestException as exc:
                print(f"[sim][error] send failed: {exc}")

        tick += 1
        time.sleep(args.interval)


def parse_args(argv: Iterable[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SCP Agent realtime equipment sensor simulator")
    parser.add_argument("--url", default="http://localhost:8000/api/ingest/sensor")
    parser.add_argument("--server", default="http://localhost:8000")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--tool-id", default="ETCH-01")
    parser.add_argument("--chamber", default="ALL", help="CH-01..CH-06 or ALL")
    parser.add_argument("--target-chamber", default="CH-01", help="chamber receiving injected fault")
    parser.add_argument(
        "--scenario",
        default="normal",
        choices=[
            "normal",
            "rf_drift",
            "pressure_instability",
            "gas_flow_drop",
            "reflected_power_spike",
            "chuck_temp_drift",
            "endpoint_abnormal",
            "post_pm_recovery",
        ],
    )
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--samples", type=int, default=0, help="0 means run forever")
    parser.add_argument("--noise", type=float, default=1.0)
    parser.add_argument("--print-every", type=int, default=10)
    parser.add_argument("--disable-control", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


if __name__ == "__main__":
    run(parse_args())
