"""
api_server.py — FastAPI 백엔드
HTML 프론트엔드 ↔ FDC/Vision/Orchestrator 연결

실행: python api_server.py  (SCP_Agent 루트에서)
접속: http://localhost:8000
"""

import sys
import json
import logging
from pathlib import Path
from typing import Optional

# agents/ 경로 추가
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "agents"))

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
import numpy as np

from fdc_agent    import get_fdc_agent
from vision_agent import get_vision_agent, CLASSES
from orchestrator import Orchestrator, call_ollama, build_prompt, determine_case, load_maintenance_db

# ──────────────────────────────────────────────
# 로깅
# ──────────────────────────────────────────────
logging.basicConfig(level=logging.INFO,
                    format="[%(asctime)s][%(levelname)s] %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# FastAPI 앱
# ──────────────────────────────────────────────
app = FastAPI(title="SCP Agent Dashboard API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ──────────────────────────────────────────────
# 전역 에이전트
# ──────────────────────────────────────────────
fdc_agent    = None
vision_agent = None
orchestrator = None
metadata_df  = None
sensor_df    = None
maint_db     = None

@app.on_event("startup")
async def startup():
    global fdc_agent, vision_agent, orchestrator, metadata_df, sensor_df, maint_db
    log.info("에이전트 로딩 중...")
    fdc_agent    = get_fdc_agent()
    vision_agent = get_vision_agent()
    orchestrator = Orchestrator()
    metadata_df  = pd.read_csv(ROOT / "data" / "wafer_map_metadata.csv",
                               parse_dates=["timestamp"])
    sensor_csv = ROOT / "data" / "semiconductor_final_data.csv"
    sensor_df  = pd.read_csv(str(sensor_csv), parse_dates=["timestamp"])
    maint_db     = load_maintenance_db()
    log.info("✅ 모든 에이전트 준비 완료")


# ── 데이터 시간 범위 반환 ───────────────────
@app.get("/api/timerange")
async def get_timerange():
    """데이터의 시작/끝 시각 반환 (슬라이더 범위용)"""
    t_min = sensor_df["timestamp"].min()
    t_max = sensor_df["timestamp"].max()
    return {
        "start": str(t_min),
        "end"  : str(t_max),
    }


# ── 1. 전체 챔버 상태 요약 ──────────────────
@app.get("/api/chambers")
async def get_chambers(timestamp: Optional[str] = None):
    """
    전체 챔버 상태 반환
    timestamp 파라미터로 특정 시점 기준 상태 조회 가능
    """
    results = {}
    for chamber in sorted(metadata_df["chamber_id"].unique()):
        # FDC 분석: timestamp 있으면 해당 시점, 없으면 최신
        if timestamp:
            fdc = fdc_agent.analyze(chamber, timestamp)
        else:
            fdc = fdc_agent.analyze_latest(chamber)

        # 해당 시점 이전 50개 Lot 기준 불량률
        ch_meta = metadata_df[metadata_df["chamber_id"] == chamber].copy()
        if timestamp:
            ch_meta = ch_meta[ch_meta["timestamp"] <= pd.Timestamp(timestamp)]
        recent = ch_meta.sort_values("timestamp").tail(50)

        defect_rate = float((recent["failure_type"] != "none").mean()) if len(recent) > 0 else 0.0
        defects = recent[recent["failure_type"] != "none"]["failure_type"]
        top_defect = defects.value_counts().index[0] if len(defects) > 0 else "none"

        results[chamber] = {
            "chamber_id"   : chamber,
            "status"       : fdc["status"],
            "defect_rate"  : round(defect_rate, 4),
            "top_defect"   : top_defect,
            "lots_since_pm": fdc["lots_since_pm"],
            "anomalies"    : fdc["anomalies"],
            "drift_sensors": fdc["drift_sensors"],
            "summary"      : fdc["summary"],
        }
    return results


# ── 2. 챔버별 Lot 목록 ──────────────────────
@app.get("/api/chamber/{chamber_id}/lots")
async def get_lots(chamber_id: str, limit: int = 30, timestamp: Optional[str] = None):
    """챔버 클릭 시 Lot 목록 반환 (timestamp 기준 이전 데이터)"""
    ch_df = metadata_df[metadata_df["chamber_id"] == chamber_id].copy()

    if timestamp:
        ch_df = ch_df[ch_df["timestamp"] <= pd.Timestamp(timestamp)]

    ch_df = ch_df.sort_values("timestamp", ascending=False).head(limit)

    lots = []
    for _, row in ch_df.iterrows():
        lots.append({
            "wafer_id"    : row["wafer_id"],
            "lot_id"      : row["lot_id"],
            "timestamp"   : str(row["timestamp"]),
            "failure_type": row["failure_type"],
            "defect_rate" : round(float(row["defect_rate"]), 4),
            "map_file"    : str(row["map_file"]),
            "scenario_type": row.get("scenario_type", "normal"),
            "is_defect"   : row["failure_type"] != "none",
        })
    return {"chamber_id": chamber_id, "lots": lots}


# ── 3. 센서 시계열 데이터 ───────────────────
@app.get("/api/chamber/{chamber_id}/sensors")
async def get_sensors(chamber_id: str, timestamp: Optional[str] = None, days: int = 7):
    """센서 차트용 시계열 데이터 (timestamp 기준 이전 N일)"""
    ch_df = sensor_df[sensor_df["chamber_id"] == chamber_id].sort_values("timestamp").copy()

    if timestamp:
        ref_time = pd.Timestamp(timestamp)
        ch_df = ch_df[ch_df["timestamp"] <= ref_time]

    # 최근 N일
    if len(ch_df) > 0:
        cutoff = ch_df["timestamp"].max() - pd.Timedelta(days=days)
        ch_df  = ch_df[ch_df["timestamp"] >= cutoff]

    sensors = ["rf_power", "pressure", "chuck_temp_center",
               "chuck_temp_edge", "gas_flow_cl2", "gas_flow_ar"]

    result = {"timestamps": ch_df["timestamp"].astype(str).tolist()}
    for s in sensors:
        if s in ch_df.columns:
            result[s] = ch_df[s].round(3).tolist()

    # Z-score 이상 구간 마킹
    baselines = fdc_agent.baselines.get(chamber_id, {})
    anomaly_flags = []
    for _, row in ch_df.iterrows():
        is_anomaly = False
        for s in sensors:
            if s in baselines and s in row.index:
                b = baselines[s]
                z = abs((row[s] - b["mean"]) / b["std"])
                if z >= 3.0:
                    is_anomaly = True
                    break
        anomaly_flags.append(is_anomaly)
    result["anomaly_flags"] = anomaly_flags

    return result


# ── 4. 단일 웨이퍼 전체 분석 ────────────────
class AnalyzeRequest(BaseModel):
    chamber_id : str
    map_file   : str
    wafer_id   : Optional[str] = None
    timestamp  : Optional[str] = None

@app.post("/api/analyze")
async def analyze_wafer(req: AnalyzeRequest):
    map_path = ROOT / req.map_file if not Path(req.map_file).is_absolute() else Path(req.map_file)
    if not map_path.exists():
        raise HTTPException(status_code=404, detail=f"웨이퍼 맵 없음: {map_path}")

    result = orchestrator.run(
        chamber_id = req.chamber_id,
        map_file   = str(map_path),
        timestamp  = req.timestamp,
        wafer_id   = req.wafer_id,
    )

    vision = result["vision_result"].copy()
    if "gradcam" in vision and vision["gradcam"] is not None:
        vision["gradcam"] = vision["gradcam"].tolist()
    result["vision_result"] = vision

    return result


# ── 5. LLM 스트리밍 ──────────────────────────
@app.post("/api/analyze/stream")
async def analyze_stream(req: AnalyzeRequest):
    map_path = ROOT / req.map_file if not Path(req.map_file).is_absolute() else Path(req.map_file)

    fdc_result    = fdc_agent.analyze(req.chamber_id, req.timestamp)
    vision_result = vision_agent.analyze(
        map_file   = str(map_path),
        wafer_id   = req.wafer_id,
        timestamp  = req.timestamp,
        chamber_id = req.chamber_id,
    )
    case   = determine_case(fdc_result, vision_result)
    prompt = build_prompt(fdc_result, vision_result, case, maint_db)

    def stream_ollama():
        import requests as req_lib
        payload = {
            "model" : "qwen2.5:7b",
            "prompt": prompt,
            "stream": True,
            "options": {"temperature": 0.3, "num_predict": 512}
        }
        try:
            with req_lib.post("http://localhost:11434/api/generate",
                              json=payload, stream=True, timeout=120) as r:
                for line in r.iter_lines():
                    if line:
                        chunk = json.loads(line)
                        token = chunk.get("response", "")
                        if token:
                            yield token
        except Exception as e:
            yield f"\n[오류] {e}"

    return StreamingResponse(stream_ollama(), media_type="text/plain")


# ── 6. 웨이퍼 맵 이미지 반환 ────────────────
@app.get("/api/wafermap/{chamber_id}/{wafer_id}")
async def get_wafermap(chamber_id: str, wafer_id: str):
    import io
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    row = metadata_df[
        (metadata_df["chamber_id"] == chamber_id) &
        (metadata_df["wafer_id"]   == wafer_id)
    ]
    if row.empty:
        raise HTTPException(status_code=404, detail="웨이퍼 없음")

    map_file = ROOT / row.iloc[0]["map_file"]
    arr      = np.load(str(map_file))

    fig, ax = plt.subplots(figsize=(4, 4), facecolor="black")
    cmap    = plt.cm.colors.ListedColormap(["#1a1a2e", "#e94560", "#444444"])
    ax.imshow(arr, cmap=cmap, vmin=0, vmax=2)
    ax.axis("off")
    plt.tight_layout(pad=0)

    buf = io.BytesIO()
    plt.savefig(buf, format="png", dpi=100, facecolor="black")
    plt.close()
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


# ── 8. 추가 대화 (채팅) ─────────────────────
class ChatRequest(BaseModel):
    prompt: str

@app.post("/api/chat")
async def chat(req: ChatRequest):
    """분석 결과 기반 추가 질문 응답"""
    payload = {
        "model" : "qwen2.5:7b",
        "prompt": req.prompt,
        "stream": False,
        "options": {"temperature": 0.4, "num_predict": 512}
    }
    try:
        import requests as req_lib
        resp = req_lib.post("http://localhost:11434/api/generate", json=payload, timeout=120)
        resp.raise_for_status()
        return {"response": resp.json().get("response", "").strip()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
dashboard_dir = ROOT / "dashboard"
if dashboard_dir.exists():
    app.mount("/static", StaticFiles(directory=str(dashboard_dir)), name="static")

@app.get("/")
async def serve_dashboard():
    index = ROOT / "dashboard" / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return {"message": "SCP Agent API 서버 실행 중", "docs": "/docs"}


# ══════════════════════════════════════════════
# 실행
# ══════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    log.info("SCP Agent API 서버 시작")
    log.info("대시보드: http://localhost:8000")
    log.info("API 문서: http://localhost:8000/docs")
    uvicorn.run("api_server:app", host="0.0.0.0", port=8000, reload=False)