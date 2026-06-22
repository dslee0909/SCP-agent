# SCP Agent — Semiconductor Copilot Agent

> 반도체 드라이 에칭 공정의 실시간 AI 불량 감지 및 원인 추론 멀티에이전트 시스템

---

## 프로젝트 소개

SCP Agent는 반도체 제조 공정에서 **장비 센서 데이터**와 **웨이퍼 맵 이미지**를 실시간으로 수집·분석하여, 불량을 사전에 감지하고 원인을 AI가 자동으로 추론하는 시스템입니다.

실제 현장에서는 장비에서 센서 데이터가 나오고, 검사 장비에서 웨이퍼 맵이 생성됩니다. 이 프로젝트는 **시뮬레이터**로 이 과정을 재현하며, FDC ML 모델과 Vision CNN이 실시간으로 분석하여 CASE 판정과 정비 권고를 생성합니다.

### 현업 흐름 vs 프로젝트 흐름

```
현업:     공정 장비 → 센서 수집(EES/FDC) → 검사 장비 웨이퍼맵 → 엔지니어 분석 → 조치
프로젝트:  시뮬레이터 → FastAPI 수신  → AI 에이전트(FDC ML + Vision CNN) → 대시보드 표시
```

---

## 시스템 구조

### 실시간 파이프라인

```
Equipment Simulator          Wafermap Simulator
  센서 데이터 생성               웨이퍼맵 생성
       ↓                           ↓
  POST /api/ingest/sensor    POST /api/ingest/wafermap
       ↓                           ↓
  ┌─────────── FastAPI 서버 ───────────┐
  │  센서 버퍼 저장 + 실시간 판정      │
  │  FDC ML (LogisticRegression)       │
  │  Vision CNN (ResNet18)             │
  │  Orchestrator → CASE 판정          │
  └────────────────────────────────────┘
                    ↓
          React Dashboard (LIVE)
```

### CASE 판정 기준

| CASE | FDC ML | Vision | 의미 |
|------|--------|--------|------|
| CASE_0 | 정상 | 정상 | 이상 없음 |
| CASE_1 | 이상 | 불량 | 센서 + 웨이퍼 동시 이상 → 원인 특정 가능 |
| CASE_2 | 정상 | 불량 | 파티클 등 센서 감지 불가 원인 |
| CASE_3 | 이상 | 정상 | False Alarm 가능성 |

### 폴더 구조

```
SCP_Agent/
├── simulators/
│   ├── equipment_simulator.py   # 실시간 센서 데이터 생성
│   └── wafermap_simulator.py    # 실시간 웨이퍼맵 생성
├── agents/
│   ├── fdc_agent.py             # FDC 통계 기반 이상 감지
│   ├── vision_agent.py          # ResNet18 웨이퍼맵 분류 + Grad-CAM
│   └── orchestrator.py          # FDC + Vision 융합 → CASE 판정
├── scripts/
│   ├── evaluate_realtime_agent.py   # 자동 평가 (8 시나리오)
│   ├── build_training_dataset.py    # FDC ML 학습 데이터 생성
│   ├── train_fdc_baseline.py        # FDC ML 학습
│   └── tune_fdc_model.py            # FDC ML 튜닝
├── models/
│   ├── wafer_cnn_model_v3.pth           # Vision CNN 모델
│   └── fdc_tuned_logistic/fdc_tuned.pkl # FDC ML 모델
├── data/
│   ├── maintenance_db.json              # 정비 이력 DB (논문 기반)
│   ├── realtime_dataset/                # 실행 중 생성되는 JSONL
│   └── realtime_wafer_maps/             # 실행 중 생성되는 .npy
├── dashboard/                   # React 대시보드 (LIVE)
├── api_server.py                # FastAPI 백엔드
├── start_demo.ps1 / .cmd        # 데모 실행
└── stop_demo.ps1 / .cmd         # 데모 종료
```

---

## 기술 스택

### AI / ML

| 항목 | 내용 |
|------|------|
| FDC ML 모델 | LogisticRegression (ROC-AUC 0.921, Defect Recall 0.901) |
| Vision CNN | ResNet18 (1채널, 9클래스, Test Accuracy 97.37%, Macro F1 0.978) |
| 설명 가능 AI | Grad-CAM |
| LLM (선택) | Qwen2.5 7B (Ollama, 완전 오프라인) |

### 백엔드

| 항목 | 내용 |
|------|------|
| 프레임워크 | FastAPI |
| 데이터 저장 | JSONL (센서 / 웨이퍼맵 / 분석 / 이벤트) |
| ML 추론 | scikit-learn (FDC) + PyTorch (Vision) |

### 프론트엔드

| 항목 | 내용 |
|------|------|
| 프레임워크 | React + Vite |
| 스타일링 | TailwindCSS |
| 3D 시각화 | Three.js, React Three Fiber |
| 차트 | ECharts |
| 상태 관리 | Zustand |

---

## 모델 성능

### FDC ML (LogisticRegression)

| 지표 | 값 |
|------|-----|
| ROC-AUC | 0.921 |
| Average Precision | 0.972 |
| Defect Recall | 0.901 |
| Threshold | 0.287 |

### Vision CNN (ResNet18)

| 지표 | 값 |
|------|-----|
| Test Accuracy | 97.37% |
| Macro F1 | 0.978 |

**분류 클래스 (9종)**: none / Edge-Ring / Edge-Loc / Loc. Cluster / Donut / Center / Near-full / Random / Scratch

---

## 자동 평가 결과

`scripts/evaluate_realtime_agent.py`로 12개 시나리오 자동 검증:

| 시나리오 | Expected CASE | Vision 결과 | ML Decision |
|----------|---------------|-------------|-------------|
| normal_baseline | CASE_0 | none | normal |
| rf_drift_edge_ring | CASE_1 | Edge-Ring | defect_risk |
| pressure_instability_random | CASE_1 | Random | defect_risk |
| gas_flow_drop_donut | CASE_1 | Donut | defect_risk |
| reflected_power_spike_scratch | CASE_1 | Scratch | normal_risk |
| chuck_temp_drift_edge_loc | CASE_1 | Edge-Loc | defect_risk |
| endpoint_abnormal_near_full | CASE_1 | Near-full | defect_risk |
| vision_only_center | CASE_2 | Center | normal_risk |
| vision_only_donut | CASE_2 | Donut | normal_risk |
| vision_only_scratch | CASE_2 | Scratch | normal_risk |
| sensor_only_false_alarm | CASE_3 | none | defect_risk |
| sensor_only_chuck_temp | CASE_3 | none | defect_risk |

---

## API 엔드포인트

### 실시간 (메인)

| Method | Endpoint | 설명 |
|--------|----------|------|
| POST | `/api/ingest/sensor` | 센서 데이터 수신 |
| POST | `/api/ingest/wafermap` | 웨이퍼맵 수신 |
| GET | `/api/realtime/chambers` | 전체 챔버 실시간 상태 |
| GET | `/api/realtime/chamber/{id}/series` | 챔버 센서 시계열 |
| GET | `/api/realtime/wafermaps` | 수신된 웨이퍼맵 목록 |
| POST | `/api/realtime/analyze` | FDC ML + Vision + CASE 분석 |
| POST | `/api/control/chamber/{id}/action` | 정비 조치 명령 |

---

## 실행 방법

### 사전 설치

```bash
pip install -r requirements.txt
cd dashboard && npm install --legacy-peer-deps
```

### 데모 실행 (CMD 더블클릭)

```bash
start_demo.cmd    # 서버 + 센서 시뮬레이터 + 웨이퍼맵 시뮬레이터 동시 실행
```

또는 PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\start_demo.ps1 -ForceRestart -Scenario rf_drift -TargetChamber CH-01 -AllowPartialWaferMap
```

### 접속

```
http://localhost:8000
```

### 자동 평가

```bash
run_eval.cmd
```

### 종료

```bash
stop_demo.cmd
```

---

## 시뮬레이터 시나리오

| 시나리오 | 설명 | 주요 영향 센서 | 예상 불량 패턴 |
|----------|------|----------------|----------------|
| `normal` | 정상 공정 | 없음 | none |
| `rf_drift` | RF Power 점진적 상승 | RF Power, RF Reflected | Edge-Ring |
| `pressure_instability` | 압력 진동 | Pressure, RF Reflected | Donut / Center |
| `gas_flow_drop` | Cl2 가스 유량 감소 | Gas Flow Cl2, Pressure | Loc. Cluster |
| `reflected_power_spike` | 플라즈마 점화 시 반사파 스파이크 | RF Reflected Power | Random |
| `chuck_temp_drift` | ESC 냉각 불균일로 척 온도 비대칭 상승 | Chuck Temp Center/Edge | Edge-Loc |
| `endpoint_abnormal` | 엔드포인트 신호 저하 + 가스/압력 변화 | Endpoint, Pressure, Cl2 | Near-full |
| `post_pm_recovery` | 정비 후 회복 과정 | RF Power → 점진 안정 | Edge-Ring → none |

---

## 알려진 제약

1. **웨이퍼맵 시뮬레이터가 센서 evidence에 연동됨** — 센서 이상 없이 발생하는 불량(CASE_2)은 시뮬레이터에서 자연 발생하지 않으며, 평가 스크립트에서 별도 payload 주입으로 테스트합니다.

2. **합성 웨이퍼맵의 분포** — 시뮬레이터가 규칙 기반으로 생성하므로 WM811K 학습 데이터 분포와 다를 수 있습니다. Vision 신뢰도 0.7 이상이면 유효한 판정으로 간주합니다.

3. **FDC ML Accuracy 85.8%** — Defect Recall(90.1%)을 우선 최적화한 결과입니다. 반도체 공정에서는 불량을 놓치는 것(false negative)이 정상을 잘못 잡는 것(false positive)보다 위험하므로, recall 기준으로 threshold를 설정했습니다.
