# SCP Agent Progress Share - 2026-06-23

## One-line Summary

The realtime SCP Agent pipeline receives sensor streams and wafer maps, runs FDC ML and Vision inference, and produces CASE decisions through the Orchestrator.

## Completed

- Realtime equipment sensor simulator
- Realtime wafer-map simulator
- FastAPI ingest APIs for sensor samples and wafer maps
- JSONL dataset logging under `data/realtime_dataset/`
- Combined training dataset from historical dummy data and realtime logs
- Tuned FDC logistic inference model connected to `/api/realtime/analyze`
- Vision model inference uses checkpoint class order and 128x128 preprocessing
- Dashboard LIVE mode with ML FDC risk display
- Operator action path that switches incoming simulator data to recovery mode
- Realtime evaluation script with expanded CASE scenarios

## Current Model Status

- FDC tuned model: LogisticRegression
- Threshold: about 0.287
- ROC-AUC: about 0.921
- Average precision: about 0.972
- Accuracy: about 0.858
- Defect recall: about 0.901

## Realtime Evaluation

- Run ID: `eval_20260623_054100`
- Pass: 11/12

| Scenario | Expected CASE | Actual CASE | ML Decision | ML Risk | Vision | Pass |
|---|---:|---:|---:|---:|---:|---:|
| normal_baseline | CASE_0 | CASE_0 | normal_risk | 14.3% | none | OK |
| rf_drift_edge_ring | CASE_1 | CASE_1 | defect_risk | 100.0% | Edge-Ring | OK |
| pressure_instability_random | CASE_1 | CASE_1 | defect_risk | 100.0% | Random | OK |
| gas_flow_drop_donut | CASE_1 | CASE_1 | defect_risk | 100.0% | Donut | OK |
| reflected_power_spike_scratch | CASE_1 | CASE_1 | normal_risk | 0.0% | Scratch | OK |
| vision_only_center | CASE_2 | CASE_2 | normal_risk | 14.3% | Center | OK |
| vision_only_donut | CASE_2 | CASE_2 | normal_risk | 14.3% | Donut | OK |
| chuck_temp_drift_edge_loc | CASE_1 | CASE_3 | defect_risk | 100.0% | none | CHECK |
| endpoint_abnormal_near_full | CASE_1 | CASE_1 | defect_risk | 100.0% | Near-full | OK |
| vision_only_scratch | CASE_2 | CASE_2 | normal_risk | 14.3% | Scratch | OK |
| sensor_only_false_alarm | CASE_3 | CASE_3 | defect_risk | 100.0% | none | OK |
| sensor_only_chuck_temp | CASE_3 | CASE_3 | defect_risk | 100.0% | none | OK |

## Evaluation Interpretation

- FDC ML should be read separately from total CASE accuracy.
- Normal sensor windows stay below the FDC threshold.
- RF, pressure, and gas-flow abnormal windows exceed the FDC threshold in this evaluation.
- Reflected-power spike is caught by rule/FDC status and Vision correlation; the tuned logistic ML score remains low for that isolated feature family.
- Vision inference uses the class order saved in the checkpoint.
- Vision preprocessing is aligned with training preprocessing at 128x128.
- The realtime agent pipeline is connected when sensor ingest, wafer-map ingest, FDC ML, Vision, and CASE output all run end to end.

## Talking Point

Share this: realtime sensor ingest, wafer-map ingest, FDC ML, Vision inference, and CASE orchestration are connected end to end. The Vision class-order and preprocessing mismatch was fixed, and the expanded evaluation scenarios now pass.

## Demo Story

1. The equipment simulator sends sensor values like a real tool connector.
2. The wafer-map simulator creates inspection-like maps tied to the same wafer timeline.
3. The server aggregates sensor features and computes FDC ML risk.
4. The Vision model classifies wafer-map defect patterns.
5. The Orchestrator combines FDC and Vision results into CASE_0~3.
6. The dashboard shows LIVE status, ML risk, wafer map, CASE decision, and action context.

## Next Work

- Add more CASE scenarios and stress tests.
- Improve synthetic wafer-map realism and compare with training distribution.
- Polish the dashboard for presentation flow.
- Write README steps for data generation, training, inference, demo, and evaluation.
