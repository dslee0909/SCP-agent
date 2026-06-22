# Realtime Equipment Simulator Design

## Purpose

This simulator is a university-project substitute for direct fab equipment access.
It sends recipe-step sensor payloads to the same ingestion API that a future
equipment connector could use.

Current flow:

```text
Equipment Simulator
-> POST /api/ingest/sensor
-> realtime memory buffer
-> realtime FDC judgment
-> GET /api/realtime/chambers

Wafer Map Simulator
-> polls GET /api/realtime/chambers
-> accumulates sensor evidence per wafer_id
-> POST /api/ingest/wafermap
-> saves data/realtime_wafer_maps/{wafer_id}.npy
```

Future field flow:

```text
SECS/GEM, MQTT, OPC-UA, or vendor connector
-> POST /api/ingest/sensor
-> same SCP Agent analysis pipeline
```

## Scientific Modeling Assumptions

The simulator is not a plasma physics solver. It is a controllable process-data
generator based on common plasma etch monitoring variables:

- RF power and bias power influence plasma generation and ion energy.
- Chamber pressure and gas flow are key recipe variables for plasma state.
- Chuck temperature affects process stability and wafer thermal condition.
- RF reflected power is a useful symptom for impedance mismatch, ignition issues,
  and plasma instability.
- Endpoint/OES-like signal changes over etch progress and is useful for endpoint
  detection.
- Fault scenarios should be recipe-step aware, because transient movement toward
  a setpoint at step boundaries is normal and should not be treated as a fault.

## Implemented Recipe Steps

```text
IDLE
GAS_STABILIZE
PLASMA_IGNITION
MAIN_ETCH
OVER_ETCH
PURGE
```

Each step has setpoints for:

```text
rf_power
bias_power
pressure
chuck_temp_center
chuck_temp_edge
gas_flow_cl2
gas_flow_ar
rf_reflected_power
endpoint_signal
```

## Implemented Scenarios

```text
normal
rf_drift
pressure_instability
gas_flow_drop
reflected_power_spike
post_pm_recovery
```

## Wafer Map Simulator

The wafer-map simulator links generated inspection data to the same `chamber_id`,
`lot_id`, `wafer_id`, and process time window observed in the sensor stream.

It generates 26x26 `.npy` maps using the same coding convention as the existing
Vision Agent:

```text
0 = pass die
1 = fail die
2 = outside wafer
```

Implemented wafer patterns:

```text
none
Edge-Ring
Center
Donut
Loc. Cluster
Scratch
Random
```

Scenario-to-pattern mapping used for simulation:

```text
rf_drift                -> Edge-Ring
pressure_instability    -> Center / Donut
gas_flow_drop           -> Loc. Cluster
reflected_power_spike   -> Random
normal                  -> none
```

The generated `defect_rate` increases with accumulated sensor evidence such as
RF power deviation, pressure instability, Cl2 flow drop, reflected power
deviation, and warning/anomaly persistence.

## Commands

Recommended one-command demo startup:

```powershell
powershell -ExecutionPolicy Bypass -File .\start_demo.ps1 -ForceRestart -Scenario rf_drift -TargetChamber CH-01
```

Stop the demo processes:

```powershell
powershell -ExecutionPolicy Bypass -File .\stop_demo.ps1
```

The startup script builds the dashboard unless `-NoBuild` is provided, starts the
FastAPI server, starts the realtime equipment simulator, and starts the realtime
wafer-map simulator. It writes logs to `logs/demo/` and tracks process IDs in
`.demo-pids.json`.

The startup script also creates a `run_id` and passes it into the simulators, so
sensor samples, wafer maps, analyses, and actions can be joined later as a
training dataset. See `docs/realtime_dataset.md`.

For quick labeled-data collection, `start_demo.ps1` also supports:

```powershell
-Chamber CH-01 -WaferMinSamples 5 -AllowPartialWaferMap
```

Use this only for fast dataset bootstrapping. For realistic inspection timing,
leave partial wafer-map generation disabled.

Manual server startup:

```bash
python api_server.py
```

Send a normal stream:

```bash
python simulators/equipment_simulator.py --scenario normal --chamber ALL
```

Inject RF drift into CH-01:

```bash
python simulators/equipment_simulator.py --scenario rf_drift --chamber ALL --target-chamber CH-01
```

Preview generated payloads without sending:

```bash
python simulators/equipment_simulator.py --scenario rf_drift --chamber CH-01 --samples 3 --dry-run
```

Check current realtime state:

```bash
curl http://localhost:8000/api/realtime/chambers
```

Generate matching realtime wafer maps:

```bash
python simulators/wafermap_simulator.py
```

Check generated wafer-map metadata:

```bash
curl "http://localhost:8000/api/realtime/wafermaps?chamber_id=CH-01"
```

Run realtime AI analysis for a generated wafer map:

```bash
curl -X POST http://localhost:8000/api/realtime/analyze ^
  -H "Content-Type: application/json" ^
  -d "{\"chamber_id\":\"CH-01\",\"wafer_id\":\"LOT-1017-W01\",\"map_file\":\"data/realtime_wafer_maps/LOT-1017-W01.npy\",\"realtime\":true}"
```

The dashboard uses the same endpoint in `LIVE` mode. Historical mode still uses
`/api/analyze`, so the demo dataset and realtime simulation can be shown
separately.

Trigger a simulated operator action from the API:

```bash
curl -X POST http://localhost:8000/api/control/chamber/CH-01/action ^
  -H "Content-Type: application/json" ^
  -d "{\"action_type\":\"operator_maintenance_complete\",\"duration_s\":180}"
```

While the action is active, `equipment_simulator.py` polls the control endpoint
and sends the affected chamber in `post_pm_recovery` mode. This supports the
demo loop: detect abnormal data, analyze it, apply an action, then watch the
following sensor stream return toward normal setpoints.
