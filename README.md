# SCP Agent — Semiconductor Copilot Agent

> 반도체 웨이퍼 불량 사전 감지 및 원인 추론 멀티에이전트 시스템

---

## 프로젝트 소개

SCP Agent는 반도체 제조 공정에서 발생하는 웨이퍼 불량을 **사전에 감지**하고, 불량 원인을 **AI가 자동으로 추론**하여 정비 권고를 자연어로 제공하는 멀티에이전트 시스템입니다.

드라이 에칭(Dry Etching) 공정의 **FDC 센서 데이터**와 EDS 테스트의 **웨이퍼 맵 이미지**를 융합 분석하여, 개별 웨이퍼 단위가 아닌 **챔버 수준의 센서 드리프트 패턴**과 **하류 불량률 변화**의 상관관계를 추적합니다.

---

## 시스템 구조

### 에이전트 파이프라인

```
FDC Agent        →  센서 Z-score 이상 감지 + 선형회귀 드리프트 분석
Vision Agent     →  ResNet18 기반 웨이퍼 맵 불량 분류 + Grad-CAM
Orchestrator     →  FDC + Vision 결과 융합 → CASE 판정 → Qwen2.5 7B 자연어 추론
```

### CASE 판정 기준

| CASE | 센서 | 웨이퍼 | 의미 |
|------|------|--------|------|
| CASE_0 | 정상 | 정상 | 이상 없음 |
| CASE_1 | 이상 | 불량 | 원인 특정 가능 |
| CASE_2 | 정상 | 불량 | 파티클 등 기타 원인 추정 |
| CASE_3 | 이상 | 정상 | False Alarm 가능성 |

### 폴더 구조

```
SCP_Agent/
├── agents/
│   ├── fdc_agent.py          # FDC 센서 이상 감지
│   ├── vision_agent.py       # 웨이퍼 맵 분류
│   └── orchestrator.py       # FDC + Vision + LLM 통합
├── data/
│   ├── semiconductor_final_data.csv   # 센서 데이터 (15,993행)
│   ├── wafer_map_metadata.csv         # 웨이퍼 맵 메타데이터
│   ├── wafer_maps/                    # .npy 파일 (26x26)
│   └── maintenance_db.json            # 정비 이력 DB
├── models/
│   └── wafer_cnn_model_v3.pth         # 학습된 CNN 모델
├── dashboard/                         # React 대시보드 (메인)
├── dashboard1/                        # 초기 프로토타입 (참고용)
├── api_server.py                      # FastAPI 백엔드
└── train_cnn.py                       # CNN 학습 스크립트
```

---

## 기술 스택

### ML / AI
| 항목 | 내용 |
|------|------|
| 프레임워크 | PyTorch |
| 분류 모델 | ResNet18 (1채널, 9클래스) |
| 샘플링 | WeightedRandomSampler (클래스 불균형 보정) |
| 설명 가능 AI | Grad-CAM |
| 이상 감지 | Z-score + 선형회귀 드리프트 분석 |
| LLM | Qwen2.5 7B (Ollama, 완전 오프라인) |

### 백엔드
| 항목 | 내용 |
|------|------|
| 프레임워크 | FastAPI |
| 스트리밍 | SSE (Server-Sent Events) |

### 프론트엔드
| 항목 | 내용 |
|------|------|
| 프레임워크 | React + Vite |
| 스타일링 | TailwindCSS |
| 3D 시각화 | Three.js, React Three Fiber |
| 차트 | ECharts |
| 애니메이션 | Framer Motion |
| 상태 관리 | Zustand |

### 개발 환경
- 개발 PC: i5-12700, RTX 3060 Ti 12GB
- 시연 PC: RTX 4070 12GB

---

## 모델 성능

- **Test Accuracy**: 97.37%
- **Macro F1**: 0.978

### 분류 클래스 (9종)
`none` / `Edge-Ring` / `Edge-Loc` / `Loc. Cluster` / `Donut` / `Center` / `Near-full` / `Random` / `Scratch`

---

## 데이터셋

### 웨이퍼 맵
- 기반 데이터셋: **WM811K** (공개 데이터셋)
- 학습 샘플 수: **15,993개**
- 이미지 크기: 26×26 (`.npy` 형식)
- 불량 클래스별 Scratch 패턴은 임의각도 회전 증강 적용

### FDC 센서 데이터
- 모니터링 센서 6종: RF Power, Pressure, Chuck Temp Center/Edge, Gas Flow Cl₂/Ar
- 챔버 6개 (CH-01 ~ CH-06)
- 총 15,993행

---

## API 엔드포인트

| Method | Endpoint | 설명 |
|--------|----------|------|
| GET | `/api/chambers` | 전체 챔버 상태 |
| GET | `/api/chamber/{id}/lots` | 챔버별 Lot 목록 |
| GET | `/api/chamber/{id}/sensors` | 센서 시계열 데이터 |
| POST | `/api/analyze` | 단일 웨이퍼 전체 분석 |
| POST | `/api/analyze/stream` | LLM 스트리밍 출력 |
| GET | `/api/wafermap/{chamber}/{wafer}` | 웨이퍼 맵 PNG 반환 |

---

## 실행 방법

### 사전 설치
```bash
pip install fastapi uvicorn scikit-learn torch torchvision
```

### 대시보드 의존성 설치 (최초 1회)
```bash
cd dashboard
npm install --legacy-peer-deps
```

### 실행 (터미널 3개)

```bash
# 터미널 1 — LLM
ollama run qwen2.5:7b

# 터미널 2 — FastAPI 백엔드
python api_server.py

# 터미널 3 — 대시보드
cd dashboard
npm run dev
```

### 접속
```
http://localhost:5173
```

> 백엔드 없이 대시보드만 실행해도 더미 데이터로 동작합니다 (데모 모드).