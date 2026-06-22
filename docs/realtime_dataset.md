# Realtime Dataset Storage

The realtime pipeline stores append-only JSONL records under:

```text
data/realtime_dataset/
```

This is the first training-data-ready storage layer. It is intentionally simple:
each record is one JSON object per line, so it can be read directly with pandas,
Spark, DuckDB, or a later database import job.

## Keys

Every generated realtime record includes a `run_id` whenever possible.

Recommended join keys:

```text
run_id
chamber_id
lot_id
wafer_id
timestamp / inspection_time / process_start_time / process_end_time
```

## Files

```text
sensor_samples.jsonl
```

Raw realtime equipment samples. Includes recipe step, setpoints, actual sensor
values, scenario label, server judgement, and detected anomalies.

```text
wafermap_records.jsonl
```

Generated wafer-map metadata. Includes defect type, defect rate, map file path,
process time window, and the linked sensor summary used to generate the map.

```text
analysis_results.jsonl
```

Realtime AI analysis output. Includes FDC result, Vision result, CASE judgement,
LLM report text, and linked realtime context.

```text
control_actions.jsonl
```

Operator or dashboard actions. Includes action type, recovery scenario override,
created time, expiry time, and note.

```text
events.jsonl
```

Compact event stream for warning/anomaly/inspection/action history.

## API

Check current dataset status:

```bash
curl http://localhost:8000/api/dataset/summary
```

Example response:

```json
{
  "current_run_id": "run_20260619_140000",
  "dataset_dir": "data/realtime_dataset",
  "counts": {
    "sensor_samples": 120,
    "wafermap_records": 2,
    "analysis_results": 1,
    "control_actions": 1,
    "events": 4
  }
}
```

## Demo Run ID

`start_demo.ps1` creates a run ID automatically and passes it to both realtime
simulators:

```powershell
powershell -ExecutionPolicy Bypass -File .\start_demo.ps1 -ForceRestart
```

You can also provide a fixed ID:

```powershell
powershell -ExecutionPolicy Bypass -File .\start_demo.ps1 -RunId run_experiment_001
```

## Later Training Use

The intended training flow is:

1. Load `sensor_samples.jsonl` and aggregate process-window features by wafer.
2. Load `wafermap_records.jsonl` for labels and map file paths.
3. Join by `run_id + chamber_id + wafer_id`.
4. Train or evaluate FDC logic from sensor features.
5. Train or evaluate Vision models from wafer-map files and labels.
6. Compare AI analysis decisions in `analysis_results.jsonl` against labels and
   action outcomes.

## Build Feature Table

Create a wafer-level CSV for model training:

```bash
python scripts/build_training_dataset.py
```

Default output:

```text
data/processed/realtime_training_dataset.csv
```

The output is one row per `run_id + chamber_id + wafer_id`. It includes:

```text
sample counts
warning/anomaly ratios
recipe step fractions
sensor mean/std/min/max/first/last/delta
sensor deviation from setpoint
wafer-map label columns when available
```

Use a stricter minimum sensor-window size:

```bash
python scripts/build_training_dataset.py --min-samples 20
```

Use custom paths:

```bash
python scripts/build_training_dataset.py ^
  --dataset-dir data/realtime_dataset ^
  --output data/processed/realtime_training_dataset.csv
```

## Fast Label Bootstrap

For quick dataset bootstrapping, run a single chamber and allow wafer-map
generation before the full recipe reaches `PURGE`:

```powershell
powershell -ExecutionPolicy Bypass -File .\start_demo.ps1 ^
  -NoBuild ^
  -ForceRestart ^
  -Scenario rf_drift ^
  -Chamber CH-01 ^
  -TargetChamber CH-01 ^
  -Interval 0.2 ^
  -EquipmentSamples 40 ^
  -WaferMapSamples 1 ^
  -WaferMinSamples 5 ^
  -AllowPartialWaferMap ^
  -RunId run_label_test_001
```

This is useful for building a small labeled table quickly. For a more realistic
process-flow dataset, omit `-AllowPartialWaferMap` so wafer maps are generated
only after the simulated wafer reaches the inspection point.

## Train Baseline FDC Model

Historical data and realtime logs can be combined into one training table:

```bash
python scripts/build_combined_training_dataset.py
```

Default output:

```text
data/processed/combined_training_dataset.csv
```

The combined table uses:

```text
data/semiconductor_final_data.csv
data/wafer_map_metadata.csv
data/realtime_dataset/*.jsonl
```

After building the combined feature table, train a simple baseline defect
classifier:

```bash
python scripts/train_fdc_baseline.py
```

Outputs:

```text
models/fdc_baseline/fdc_baseline.pkl
models/fdc_baseline/metrics.json
models/fdc_baseline/feature_importance.csv
models/fdc_baseline/feature_columns.json
```

This baseline uses only wafer-level sensor features and predicts
`label_is_defect`. It is meant to validate the learning pipeline first. With a
small number of realtime labels, historical data provides the initial supervised
base. Reported accuracy should still be treated as a baseline, because the
historical dataset is simulated.

Train with logistic regression instead of random forest:

```bash
python scripts/train_fdc_baseline.py --model-type logistic
```

Current baseline run after combining historical and realtime data:

```text
labeled rows: 15996
normal: 4001
defect: 11995
RandomForest accuracy: about 0.80
LogisticRegression accuracy: about 0.81
```

Top features are mainly Cl2 flow, pressure, and RF power deviation features,
which matches the simulated etch fault assumptions.

## Tuned FDC Inference Model

Tune model threshold around defect recall:

```bash
python scripts/tune_fdc_model.py --target-recall 0.90 --models logistic --model-dir models/fdc_tuned_logistic
```

Current tuned result:

```text
model: LogisticRegression
threshold: about 0.287
ROC-AUC: about 0.921
Average precision: about 0.972
accuracy: about 0.858
defect precision: about 0.909
defect recall: about 0.901
```

Compared with the default 0.5 threshold:

```text
defect recall: 0.791 -> 0.901
accuracy:      0.812 -> 0.858
```

Saved outputs:

```text
models/fdc_tuned_logistic/fdc_tuned.pkl
models/fdc_tuned_logistic/metrics.json
models/fdc_tuned_logistic/feature_importance.csv
models/fdc_tuned_logistic/feature_columns.json
```

The tuned model is better aligned with process monitoring because it reduces
missed defects while keeping defect precision around 0.91.
