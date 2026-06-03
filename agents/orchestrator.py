"""
orchestrator.py — 멀티에이전트 오케스트레이터
FDC + Vision 결과를 융합해서 Qwen2.5 7B (Ollama)로 자연어 추론

실행: python agents/orchestrator.py  (SCP_Agent 루트에서)
Ollama가 먼저 실행되어 있어야 합니다: ollama run qwen2.5:7b
"""

import json
import requests
import logging
from pathlib import Path
from datetime import datetime

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fdc_agent    import get_fdc_agent
from vision_agent import get_vision_agent

# ──────────────────────────────────────────────
# 로깅
# ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s][%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# 경로 설정
# ──────────────────────────────────────────────
ROOT    = Path(__file__).resolve().parent.parent
MAINT_DB_PATH = ROOT / "data" / "maintenance_db.json"

# ──────────────────────────────────────────────
# Ollama 설정
# ──────────────────────────────────────────────
OLLAMA_URL   = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:7b"


# ══════════════════════════════════════════════
# 케이스 판단 로직
# ══════════════════════════════════════════════
def determine_case(fdc_result: dict, vision_result: dict) -> str:
    """
    케이스 1: 센서 이상 + 웨이퍼 불량 → 원인 특정
    케이스 2: 센서 정상 + 웨이퍼 불량 → 다른 원인 추론 (파티클 등)
    케이스 3: 센서 이상 + 웨이퍼 정상 → False Alarm
    케이스 0: 센서 정상 + 웨이퍼 정상 → 이상 없음
    """
    sensor_anomaly = fdc_result["status"] in ("anomaly", "warning")
    wafer_defect   = vision_result["defect_type"] != "none"

    if sensor_anomaly and wafer_defect:
        return "CASE_1"
    elif not sensor_anomaly and wafer_defect:
        return "CASE_2"
    elif sensor_anomaly and not wafer_defect:
        return "CASE_3"
    else:
        return "CASE_0"


# ══════════════════════════════════════════════
# 정비 DB 로드
# ══════════════════════════════════════════════
def load_maintenance_db() -> dict:
    if not MAINT_DB_PATH.exists():
        log.warning(f"정비 DB 없음: {MAINT_DB_PATH}")
        return {}
    with open(MAINT_DB_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


# ══════════════════════════════════════════════
# 프롬프트 구성
# ══════════════════════════════════════════════
def build_prompt(fdc_result: dict,
                 vision_result: dict,
                 case: str,
                 maint_db: dict) -> str:

    # 정비 DB에서 해당 불량 클래스 정보 추출
    defect_type = vision_result["defect_type"]
    db_context  = ""
    if defect_type in maint_db.get("defect_patterns", {}):
        pattern = maint_db["defect_patterns"][defect_type]
        db_context = f"""
[정비 데이터베이스]
불량 패턴: {defect_type}
심각도: yield_impact={pattern.get('severity', {}).get('yield_impact', 'N/A')}
주요 원인: {json.dumps(pattern.get('root_causes', []), ensure_ascii=False)}
권장 조치: {json.dumps(pattern.get('solutions', []), ensure_ascii=False)}
"""

    # 케이스별 지시사항
    case_instruction = {
        "CASE_1": "센서 이상과 웨이퍼 불량이 동시에 발생했습니다. 센서 데이터를 근거로 불량 원인을 특정하고 즉각적인 정비 조치를 권고하세요.",
        "CASE_2": "센서는 정상이나 웨이퍼 불량이 발생했습니다. 파티클 오염, 웨이퍼 센터링 오차, 전공정 이상 등 센서로 감지되지 않는 원인을 추론하세요.",
        "CASE_3": "센서 이상이 감지됐으나 웨이퍼는 정상입니다. False Alarm 가능성을 검토하고 센서 캘리브레이션 여부를 판단하세요.",
        "CASE_0": "센서와 웨이퍼 모두 정상입니다. 간략히 정상 상태를 확인해주세요.",
    }

    # 센서 이상 목록
    anomaly_str = ""
    if fdc_result["anomalies"]:
        lines = []
        for a in fdc_result["anomalies"]:
            lines.append(
                f"  - {a['sensor_name']}: {a['value']} "
                f"(정상 기준: {a['baseline']}, Z-score: {a['zscore']}, {a['level'].upper()})"
            )
        anomaly_str = "\n".join(lines)
    else:
        anomaly_str = "  이상 없음"

    drift_str = ""
    if fdc_result["drift_sensors"]:
        lines = [f"  - {d['sensor_name']}: {d['direction']} (기울기: {d['slope']})"
                 for d in fdc_result["drift_sensors"]]
        drift_str = "\n".join(lines)
    else:
        drift_str = "  drift 없음"

    prompt = f"""당신은 반도체 식각 공정 전문가 AI입니다.
아래 데이터를 분석하여 한국어로 간결하게 답변하세요.

[분석 케이스]
{case} — {case_instruction[case]}

[FDC 센서 분석 결과]
챔버: {fdc_result['chamber_id']}
시각: {fdc_result.get('timestamp', '알 수 없음')}
상태: {fdc_result['status']}
마지막 정비 후 Lot 수: {fdc_result['lots_since_pm']}

이상 감지된 센서:
{anomaly_str}

Drift 감지된 센서:
{drift_str}

[Vision 분석 결과]
불량 패턴: {vision_result['defect_type']}
신뢰도: {vision_result['confidence']:.1%}
불량 면적 비율: {vision_result['defect_ratio']:.1%}
2순위 후보: {vision_result['top2_class']} ({vision_result['top2_conf']:.1%})
{db_context}

[요청 사항]
다음 형식으로 답변하세요:

1. 상황 요약 (1~2문장)
2. 추정 원인
3. 권고 조치
4. 긴급도: 높음 / 보통 / 낮음
"""
    return prompt


# ══════════════════════════════════════════════
# Ollama 호출
# ══════════════════════════════════════════════
def call_ollama(prompt: str) -> str:
    payload = {
        "model" : OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.3,   # 낮을수록 일관된 답변
            "num_predict": 512,
        }
    }
    try:
        resp = requests.post(OLLAMA_URL, json=payload, timeout=120)
        resp.raise_for_status()
        return resp.json().get("response", "").strip()
    except requests.exceptions.ConnectionError:
        return "[오류] Ollama가 실행되지 않았습니다. 터미널에서 'ollama run qwen2.5:7b'를 먼저 실행하세요."
    except requests.exceptions.Timeout:
        return "[오류] Ollama 응답 시간 초과 (120초). 모델이 로드 중일 수 있습니다."
    except Exception as e:
        return f"[오류] Ollama 호출 실패: {e}"


# ══════════════════════════════════════════════
# Orchestrator 클래스
# ══════════════════════════════════════════════
class Orchestrator:
    """
    FDC + Vision 결과를 융합해서 자연어 추론

    사용법:
        orch   = Orchestrator()
        result = orch.run(chamber_id="CH-01",
                          map_file="data/wafer_maps/LOT-0012-W01.npy",
                          timestamp="2026-01-15 08:00:00")
        print(result["case"])        # CASE_1 / CASE_2 / CASE_3 / CASE_0
        print(result["llm_report"])  # Qwen2.5 자연어 리포트
    """

    def __init__(self):
        self.fdc_agent    = get_fdc_agent()
        self.vision_agent = get_vision_agent()
        self.maint_db     = load_maintenance_db()
        log.info("Orchestrator 준비 완료")

    def run(self,
            chamber_id : str,
            map_file   : str,
            timestamp  : str = None,
            wafer_id   : str = None) -> dict:
        """
        단일 웨이퍼 분석 실행
        Dashboard / 테스트에서 이 함수를 호출합니다.
        """
        log.info(f"분석 시작 | 챔버:{chamber_id}  웨이퍼:{wafer_id or Path(map_file).stem}")

        # ── Step 1: FDC 분석 ──
        log.info("Step 1: FDC 센서 분석 중 ...")
        fdc_result = self.fdc_agent.analyze(chamber_id, timestamp)
        log.info(f"FDC 상태: {fdc_result['status']}  |  {fdc_result['summary']}")

        # ── Step 2: Vision 분석 ──
        log.info("Step 2: Vision 웨이퍼 맵 분석 중 ...")
        vision_result = self.vision_agent.analyze(
            map_file   = map_file,
            wafer_id   = wafer_id,
            timestamp  = timestamp,
            chamber_id = chamber_id,
        )
        log.info(f"Vision 결과: {vision_result['defect_type']}  "
                 f"신뢰도:{vision_result['confidence']:.1%}")

        # ── Step 3: 케이스 판단 ──
        case = determine_case(fdc_result, vision_result)
        log.info(f"케이스 판단: {case}")

        # ── Step 4: Ollama 추론 ──
        log.info("Step 4: LLM 추론 중 (Qwen2.5 7B) ...")
        prompt     = build_prompt(fdc_result, vision_result, case, self.maint_db)
        llm_report = call_ollama(prompt)
        log.info("LLM 추론 완료")

        return {
            "chamber_id"   : chamber_id,
            "wafer_id"     : wafer_id or Path(map_file).stem,
            "timestamp"    : timestamp or fdc_result["timestamp"],
            "case"         : case,
            "fdc_result"   : fdc_result,
            "vision_result": vision_result,
            "llm_report"   : llm_report,
        }

    def run_batch(self, records: list[dict]) -> list[dict]:
        """
        여러 웨이퍼 일괄 분석
        records: [{"chamber_id":..., "map_file":..., "timestamp":..., "wafer_id":...}, ...]
        """
        results = []
        for i, r in enumerate(records, 1):
            log.info(f"배치 진행 {i}/{len(records)}")
            result = self.run(**r)
            results.append(result)
        return results


# ══════════════════════════════════════════════
# 테스트 (단독 실행 시)
# ══════════════════════════════════════════════
if __name__ == "__main__":
    import pandas as pd

    log.info("Orchestrator 테스트 시작")

    orch     = Orchestrator()
    metadata = pd.read_csv(ROOT / "data" / "wafer_map_metadata.csv")

    # 케이스별 샘플 테스트
    # CASE_1: 불량 웨이퍼 + 이상 챔버 조합 찾기
    defect_sample = metadata[metadata["failure_type"] != "none"].iloc[0]

    print("\n" + "=" * 60)
    print("테스트: 단일 웨이퍼 분석")
    print("=" * 60)

    result = orch.run(
        chamber_id = defect_sample["chamber_id"],
        map_file   = str(ROOT / defect_sample["map_file"]),
        timestamp  = defect_sample["timestamp"],
        wafer_id   = defect_sample["wafer_id"],
    )

    print(f"\n챔버     : {result['chamber_id']}")
    print(f"웨이퍼   : {result['wafer_id']}")
    print(f"케이스   : {result['case']}")
    print(f"FDC 상태 : {result['fdc_result']['status']}")
    print(f"불량 패턴: {result['vision_result']['defect_type']} "
          f"({result['vision_result']['confidence']:.1%})")
    print(f"\n{'─'*60}")
    print("[LLM 분석 리포트]")
    print(result["llm_report"])
    print("─" * 60)

    log.info("✅ Orchestrator 테스트 완료")
