# 시뮬레이터 설계 문서

## 개요

SCP Agent의 시뮬레이터는 실제 반도체 드라이 에칭 장비의 센서 출력과 EDS 검사 장비의 웨이퍼맵 생성을 모사합니다. 두 시뮬레이터는 독립적으로 동작하되, **wafer_id / chamber_id / timestamp** 기준으로 연결됩니다.

```
Equipment Simulator                    Wafermap Simulator
 (장비 센서 역할)                        (검사 장비 역할)
      │                                       │
      │  1초 간격으로                           │  서버 polling
      │  센서 payload 전송                      │  센서 evidence 수집
      ↓                                       ↓
  POST /api/ingest/sensor              POST /api/ingest/wafermap
      ↓                                       ↓
  ┌─────────── FastAPI 서버 ───────────────────┐
  │  realtime_buffers에 저장                    │
  │  JSONL 파일로 영속화                        │
  └─────────────────────────────────────────────┘
```

---

## Equipment Simulator (`simulators/equipment_simulator.py`)

### 레시피 구조

하나의 웨이퍼 처리 사이클은 6개 스텝으로 구성됩니다:

| Step | 이름 | 시간(초) | 설명 |
|------|------|----------|------|
| 0 | IDLE | 6 | 대기 상태 |
| 1 | GAS_STABILIZE | 8 | 가스 투입 후 안정화 |
| 2 | PLASMA_IGNITION | 5 | 플라즈마 점화 |
| 3 | MAIN_ETCH | 36 | 메인 식각 (핵심 공정) |
| 4 | OVER_ETCH | 10 | 잔여 물질 제거 |
| 5 | PURGE | 8 | 가스 퍼지 후 정리 |

총 73초/사이클. 각 스텝마다 9종 센서의 setpoint가 정의되어 있습니다.

### 모니터링 센서 (9종)

| 센서 | 단위 | MAIN_ETCH Setpoint | 노이즈 σ |
|------|------|-------------------|----------|
| rf_power | W | 150.0 | 0.7 |
| bias_power | W | 55.0 | 0.4 |
| pressure | mTorr | 28.0 | 0.18 |
| chuck_temp_center | °C | 20.3 | 0.04 |
| chuck_temp_edge | °C | 21.0 | 0.05 |
| gas_flow_cl2 | sccm | 55.0 | 0.22 |
| gas_flow_ar | sccm | 90.0 | 0.28 |
| rf_reflected_power | W | 4.5 | 0.12 |
| endpoint_signal | - | 0.70 | 0.01 |

### 센서값 생성 논리

```
실제값 = 이전값 + α × (목표값 - 이전값) + noise
```

- **α (response_alpha)**: 센서별 응답 속도. 온도(0.08)는 느리고, RF(0.42)는 빠름
- **목표값**: setpoint + scenario_offset
- **noise**: 가우시안 노이즈 × noise_scale

이 1차 지수 이동 평균(EMA) 구조로 센서가 setpoint로 점진적으로 수렴하되, 시나리오 offset이 가해지면 drift가 발생합니다.

### 시나리오별 센서 이상 주입

시나리오 offset은 **target_chamber에만** 적용됩니다. 나머지 챔버는 항상 정상입니다.

#### `rf_drift` — RF Power 점진적 상승
```
MAIN_ETCH / OVER_ETCH 구간에서:
  rf_power     += min(24.0, max(0, tick - 25) × 0.22)
  rf_reflected += min(10.0, max(0, tick - 35) × 0.08)
  endpoint     -= min(0.12, max(0, tick - 35) × 0.0015)
```
tick 25 이후부터 RF가 상승 시작. 최대 +24W. RF 상승 → 반사파 증가 + endpoint 감소 동반.

#### `pressure_instability` — 압력 진동
```
MAIN_ETCH / OVER_ETCH 구간에서:
  pressure     += sin(tick × 1.7) × 3.8 + gauss(0, 0.9)
  rf_reflected += |sin(tick × 1.7)| × 3.5
```
사인파 기반 주기적 압력 불안정. 불규칙 진동을 표현하기 위해 가우시안 노이즈 추가.

#### `gas_flow_drop` — Cl2 가스 유량 감소
```
MAIN_ETCH 구간, step_elapsed 12~28초 사이에서:
  gas_flow_cl2 -= 9.5
  pressure     -= 1.6
  endpoint     -= 0.08
```
특정 시간 구간에서만 가스 유량 급감. MFC 노화 또는 가스 라인 부분 막힘을 모사.

#### `reflected_power_spike` — 플라즈마 점화 시 반사파 스파이크
```
PLASMA_IGNITION 구간, elapsed 2~3초에서:
  rf_reflected += 16.0
```
점화 순간의 임피던스 불매칭으로 인한 순간 스파이크. 짧은 시간 동안만 발생.

#### `post_pm_recovery` — 정비 후 회복
```
MAIN_ETCH / OVER_ETCH 구간에서:
  tick < 80:  rf_power += 18.0, rf_reflected += 8.0  (정비 전 이상)
  tick >= 80: factor = max(0, 1 - (tick-80)/45)      (점진적 회복)
```
tick 80에서 PM이 수행되었다고 가정. 이후 45tick에 걸쳐 정상으로 복귀.

### 제어 연동

시뮬레이터는 매 tick마다 `GET /api/control/chamber/{id}`를 호출합니다. 서버에 `scenario_override`가 설정되어 있으면 해당 시나리오로 전환합니다. 이를 통해 대시보드에서 "조치 완료" 버튼을 누르면 `post_pm_recovery`로 전환되는 흐름이 구현됩니다.

---

## Wafermap Simulator (`simulators/wafermap_simulator.py`)

### 동작 원리

1. `GET /api/realtime/chambers`를 주기적으로 polling
2. 각 챔버의 wafer_id가 바뀌면 새 `WaferAccumulator` 생성
3. 매 polling마다 센서 deviation을 누적
4. PURGE 스텝 진입 시 웨이퍼맵 생성 + 서버 전송

### 센서 Evidence 수집 (WaferAccumulator)

웨이퍼 처리 사이클 동안 다음 값을 누적합니다:

| Evidence | 계산 방법 | 용도 |
|----------|----------|------|
| max_rf_deviation | max(rf_actual - rf_setpoint) | Edge-Ring 판단 |
| max_pressure_deviation | max(\|pressure_actual - setpoint\|) | Donut/Center 판단 |
| max_cl2_drop | max(cl2_setpoint - cl2_actual) | Loc. Cluster 판단 |
| max_reflected_power_deviation | max(reflected_actual - setpoint) | Random 판단 |
| endpoint_loss | max(endpoint_setpoint - endpoint_actual) | 전체 severity |
| warning_ratio | warning/anomaly 비율 | 전체 severity |

### 불량 패턴 결정 로직 (`infer_defect`)

```python
severity_scores = {
    rf_score:        max_rf_deviation / 24.0,
    pressure_score:  max_pressure_deviation / 5.0,
    flow_score:      max_cl2_drop / 10.0,
    reflected_score: max_reflected_power_deviation / 14.0,
}
```

1. 시나리오 또는 가장 높은 score 기준으로 불량 패턴 결정:
   - `rf_drift` 또는 rf_score ≥ 0.35 → **Edge-Ring**
   - `pressure_instability` 또는 pressure_score ≥ 0.45 → **Donut** (>0.7) 또는 **Center**
   - `gas_flow_drop` 또는 flow_score ≥ 0.45 → **Loc. Cluster**
   - `reflected_power_spike` 또는 reflected_score ≥ 0.55 → **Random**
   - 그 외 → **none**

2. 불량률 계산:
   - 정상: 0.8% ~ 2.0% (랜덤)
   - 불량: 2.5% + 20% × severity (최대 32%)

### 웨이퍼맵 이미지 생성 (`generate_wafer_map`)

26×26 numpy 배열로 생성합니다 (WM811K 형식과 동일).

| 값 | 의미 |
|----|------|
| 0 | 정상 다이 (Pass) |
| 1 | 불량 다이 (Fail) |
| 2 | 웨이퍼 외부 영역 |

#### 패턴별 생성 방법

| 패턴 | 생성 로직 |
|------|----------|
| **Edge-Ring** | 중심에서 반지름 9.3 이상인 가장자리 영역에 불량 배치 |
| **Center** | 중심에서 반지름 4.6 이하인 중앙 영역에 불량 배치 |
| **Donut** | 반지름 5.3 ~ 8.1 사이의 링 영역에 불량 배치 |
| **Loc. Cluster** | 랜덤 중심점 기준 반지름 4.8 이내에 군집 배치 |
| **Scratch** | 랜덤 각도의 직선(두께 0.9) 따라 선형 배치 |
| **Random** | 전체 유효 영역에서 랜덤 위치 선택 |

모든 패턴에 12%의 랜덤 노이즈를 추가해 현실적인 분포를 만듭니다.

### 생성 타이밍

웨이퍼맵은 **PURGE 스텝 진입 후 50% 이상 경과** 시점에 생성됩니다. 실제 fab에서 공정 완료 → EDS 검사까지 시간차가 있는 것을 반영하여, `inspection_time`은 `process_end_time + 5분`으로 설정됩니다.

---

## 센서 → 불량 패턴 매핑 (물리적 근거)

| 센서 이상 | 예상 불량 패턴 | 물리적 근거 |
|----------|--------------|------------|
| RF Power ↑ | Edge-Ring | RF 과전력 → 플라즈마 밀도 가장자리 집중 → 엣지 과식각 |
| Pressure 불안정 | Donut / Center | 압력 진동 → 가스 분포 불균일 → 공간적 식각 편차 |
| Cl2 Flow ↓ | Loc. Cluster | 가스량 부족 → 국소적 식각 부족 → 잔류 물질 군집 |
| RF Reflected ↑ | Random | 임피던스 불매칭 → 플라즈마 불안정 → 랜덤 결함 |
| Endpoint ↓ | (간접) | 식각 진행 지연 → 불완전 식각 (severity 증가) |

### 한계

- 웨이퍼맵 시뮬레이터가 센서 evidence에 연동되어 있어, CASE_2 (센서 정상 + 웨이퍼 불량)는 자연 발생하지 않습니다.
- 실제 fab의 파티클 오염, 로봇 핸들링 결함 등 센서 무관 불량은 별도 payload 주입으로 테스트합니다.
- 합성 웨이퍼맵은 WM811K 학습 데이터와 분포가 다를 수 있으며, Vision 신뢰도가 학습 시 성능(97.37%)보다 낮게 나올 수 있습니다.
