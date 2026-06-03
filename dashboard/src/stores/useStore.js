import { create } from 'zustand'

const DUMMY_CHAMBERS = {
  'CH-01': { chamber_id: 'CH-01', status: 'anomaly', defect_rate: 0.142, top_defect: 'Edge-Ring', lots_since_pm: 87, anomalies: [{ sensor_name: 'RF Power', value: 165.2, zscore: 3.1, level: 'critical', baseline: 155.0 }], drift_sensors: [{ sensor_name: 'RF Power', direction: '상승', slope: 0.12 }], summary: 'CH-01 | RF Power CRITICAL (Z-score: 3.1)' },
  'CH-02': { chamber_id: 'CH-02', status: 'warning', defect_rate: 0.063, top_defect: 'Loc. Cluster', lots_since_pm: 42, anomalies: [{ sensor_name: 'Gas Flow', value: 98.3, zscore: 2.1, level: 'warning', baseline: 100.0 }], drift_sensors: [], summary: 'CH-02 | Gas Flow drifting' },
  'CH-03': { chamber_id: 'CH-03', status: 'normal', defect_rate: 0.021, top_defect: 'none', lots_since_pm: 15, anomalies: [], drift_sensors: [], summary: 'CH-03 | 모든 센서 정상' },
  'CH-04': { chamber_id: 'CH-04', status: 'anomaly', defect_rate: 0.198, top_defect: 'Center', lots_since_pm: 103, anomalies: [{ sensor_name: 'Temperature', value: 312.5, zscore: 3.7, level: 'critical', baseline: 300.0 }], drift_sensors: [{ sensor_name: 'Temperature', direction: '상승', slope: 0.09 }], summary: 'CH-04 | Temperature CRITICAL (Z-score: 3.7)' },
  'CH-05': { chamber_id: 'CH-05', status: 'normal', defect_rate: 0.018, top_defect: 'none', lots_since_pm: 28, anomalies: [], drift_sensors: [], summary: 'CH-05 | 모든 센서 정상' },
  'CH-06': { chamber_id: 'CH-06', status: 'warning', defect_rate: 0.078, top_defect: 'Donut', lots_since_pm: 61, anomalies: [{ sensor_name: 'RF Power', value: 151.3, zscore: 1.9, level: 'warning', baseline: 155.0 }], drift_sensors: [{ sensor_name: 'Pressure', direction: '하강', slope: -0.05 }], summary: 'CH-06 | Minor RF Power deviation' },
}

const DUMMY_LOTS = {
  'CH-01': [
    { lot_id: 'LOT-0054', wafer_id: 'LOT-0054-W01', timestamp: '2026-01-04 08:00', defect_rate: 0.142, failure_type: 'Edge-Ring', scenario_type: 'anomaly' },
    { lot_id: 'LOT-0053', wafer_id: 'LOT-0053-W01', timestamp: '2026-01-04 06:00', defect_rate: 0.085, failure_type: 'Edge-Ring', scenario_type: 'warning' },
    { lot_id: 'LOT-0052', wafer_id: 'LOT-0052-W01', timestamp: '2026-01-04 04:00', defect_rate: 0.031, failure_type: 'none', scenario_type: 'normal' },
  ],
}

const generateSensorData = (chamberId) => {
  const points = 60
  const sensors = ['RF Power', 'Pressure', 'Gas Flow Cl2', 'Chuck Temp Center']
  const baselines = { 'CH-01': [150, 10, 50, 20], 'CH-04': [150, 10, 50, 20] }
  const base = baselines[chamberId] || [150, 10, 50, 20]
  return sensors.map((name, si) => ({
    name,
    unit: ['W', 'mTorr', 'sccm', '°C'][si],
    timestamps: Array.from({ length: points }, (_, i) => `${String(Math.floor(i * 10 / 60)).padStart(2,'0')}:${String((i*10)%60).padStart(2,'0')}`),
    values: Array.from({ length: points }, (_, i) => +(base[si] + (Math.random() - 0.5) * 2).toFixed(2)),
    baseline: base[si],
  }))
}

const DUMMY_ANALYZE = {
  'CH-01': {
    chamber_id: 'CH-01', wafer_id: 'LOT-0054-W01', timestamp: '2026-01-04 08:00:00', case: 'CASE_1',
    fdc_result: { status: 'anomaly', anomalies: [{ sensor_name: 'RF Power', value: 165.2, zscore: 3.1, level: 'critical', baseline: 155.0 }], drift_sensors: [{ sensor_name: 'RF Power', direction: '상승', slope: 0.12 }], lots_since_pm: 87, summary: 'CH-01 | RF Power CRITICAL' },
    vision_result: { defect_type: 'Edge-Ring', confidence: 0.9123, defect_ratio: 0.0842, top2_class: 'Edge-Loc', top2_conf: 0.0512, all_probs: { none: 0.01, 'Edge-Ring': 0.91, 'Edge-Loc': 0.05, 'Loc. Cluster': 0.01, Donut: 0.005, Center: 0.003, 'Near-full': 0.002, Random: 0.005, Scratch: 0.005 }, gradcam: null },
    llm_report: '## 1. 상황 요약\nCH-01 챔버에서 RF Power 이상 상승(Z-score 3.1)과 함께 Edge-Ring 패턴 불량이 91.2% 신뢰도로 감지되었습니다.\n\n## 2. 추정 원인\nRF Power의 지속적 상승 drift(0.12 W/lot)는 챔버 내벽 폴리머 누적 또는 매칭 네트워크 임피던스 변화를 시사합니다.\n\n## 3. 권고 조치\n1. 즉시 챔버 드라이 클리닝 실시\n2. RF 매칭 네트워크 점검\n3. PM 스케줄 앞당기기\n\n## 4. 긴급도\n🔴 높음 — 생산 중단 권고',
    maintenance: { root_cause: 'RF Power 이상 상승 + 챔버 내벽 폴리머 누적', confidence: 0.87, action: '챔버 드라이 클리닝 + RF 매칭 네트워크 점검', risk_level: 'HIGH', expected_effect: 'Edge-Ring 불량률 90% 이상 감소 예상' }
  }
}

export const useStore = create((set, get) => ({
  // Data
  chambers: {},
  selectedChamber: null,
  lots: [],
  selectedLot: null,
  sensorData: [],
  analysisResult: null,
  isAnalyzing: false,
  analysisStep: 0,
  streamingText: '',
  isStreaming: false,
  usingDummy: false,
  lastUpdated: new Date(),

  // Chat
  chatHistory: [],   // [{role: 'user'|'agent', text: '...'}]
  isChatting: false,

  // Timeline
  timelineStart: '2026-01-01T08:00:00',
  timelineEnd: '2026-03-01T14:48:00',
  selectedTimestamp: '2026-01-10T08:00:00',

  // UI State
  activePanel: 'overview',

  // 타임라인 범위 초기화
  initTimeline: async () => {
    try {
      const res = await fetch('/api/timerange')
      if (!res.ok) throw new Error()
      const data = await res.json()
      set({ timelineStart: data.start, timelineEnd: data.end, selectedTimestamp: data.start })
    } catch { /* 기본값 유지 */ }
  },

  // 타임슬라이더 변경
  setTimestamp: async (timestamp) => {
    set({ selectedTimestamp: timestamp, selectedChamber: null, selectedLot: null, analysisResult: null, streamingText: '' })
    await get().fetchChambers()
  },

  fetchChambers: async () => {
    const { selectedTimestamp } = get()
    try {
      const url = selectedTimestamp
        ? `/api/chambers?timestamp=${encodeURIComponent(selectedTimestamp)}`
        : '/api/chambers'
      const res = await fetch(url)
      if (!res.ok) throw new Error('API unavailable')
      const data = await res.json()
      set({ chambers: data, usingDummy: false, lastUpdated: new Date() })
    } catch {
      set({ chambers: DUMMY_CHAMBERS, usingDummy: true, lastUpdated: new Date() })
    }
  },

  selectChamber: async (chamberId) => {
    set({ selectedChamber: chamberId, selectedLot: null, analysisResult: null, lots: [], sensorData: [] })
    const { fetchLots, fetchSensors } = get()
    await Promise.all([fetchLots(chamberId), fetchSensors(chamberId)])
  },

  fetchLots: async (chamberId) => {
    const { selectedTimestamp } = get()
    try {
      const url = selectedTimestamp
        ? `/api/chamber/${chamberId}/lots?timestamp=${encodeURIComponent(selectedTimestamp)}`
        : `/api/chamber/${chamberId}/lots`
      const res = await fetch(url)
      if (!res.ok) throw new Error()
      const data = await res.json()
      set({ lots: data.lots || data })
    } catch {
      set({ lots: DUMMY_LOTS[chamberId] || [] })
    }
  },

  fetchSensors: async (chamberId) => {
    const { selectedTimestamp } = get()
    try {
      const url = selectedTimestamp
        ? `/api/chamber/${chamberId}/sensors?timestamp=${encodeURIComponent(selectedTimestamp)}`
        : `/api/chamber/${chamberId}/sensors`
      const res = await fetch(url)
      if (!res.ok) throw new Error()
      const data = await res.json()

      if (Array.isArray(data)) { set({ sensorData: data }); return }
      if (data.sensors && Array.isArray(data.sensors)) { set({ sensorData: data.sensors }); return }

      const SENSOR_META = [
        { key: 'rf_power',          name: 'RF Power',          unit: 'W' },
        { key: 'pressure',          name: 'Pressure',          unit: 'mTorr' },
        { key: 'gas_flow_cl2',      name: 'Gas Flow Cl2',      unit: 'sccm' },
        { key: 'chuck_temp_center', name: 'Chuck Temp Center', unit: '°C' },
        { key: 'gas_flow_ar',       name: 'Gas Flow Ar',       unit: 'sccm' },
        { key: 'chuck_temp_edge',   name: 'Chuck Temp Edge',   unit: '°C' },
      ]
      const timestamps = data.timestamps || []
      const converted = SENSOR_META
        .filter(s => data[s.key] && data[s.key].length > 0)
        .map(s => {
          const values = data[s.key]
          const mean = values.reduce((a, b) => a + b, 0) / values.length
          return { name: s.name, unit: s.unit, timestamps: timestamps.map(t => t.slice(5, 16)), values, baseline: +mean.toFixed(3) }
        })
      set({ sensorData: converted.length > 0 ? converted : generateSensorData(chamberId) })
    } catch {
      set({ sensorData: generateSensorData(chamberId) })
    }
  },

  selectLot: (lot) => {
    set({ selectedLot: lot, analysisResult: null, streamingText: '', activePanel: 'analysis' })
  },

  analyze: async () => {
    const { selectedChamber, selectedLot } = get()
    if (!selectedChamber || !selectedLot) return

    set({ isAnalyzing: true, analysisStep: 1, analysisResult: null, streamingText: '' })

    try {
      await new Promise(r => setTimeout(r, 800))
      set({ analysisStep: 2 })
      await new Promise(r => setTimeout(r, 800))
      set({ analysisStep: 3 })

      const res = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          chamber_id: selectedChamber,
          wafer_id: selectedLot.wafer_id,
          map_file: selectedLot.map_file,
          timestamp: selectedLot.timestamp,
        })
      })

      let result
      if (!res.ok) throw new Error()
      result = await res.json()

      set({ analysisStep: 4, analysisResult: result })
      await new Promise(r => setTimeout(r, 600))
      set({ isAnalyzing: false, isStreaming: true })
      await get().streamReport(result.llm_report)

    } catch {
      await new Promise(r => setTimeout(r, 600))
      const dummy = DUMMY_ANALYZE[selectedChamber] || DUMMY_ANALYZE['CH-01']
      set({ analysisStep: 4, analysisResult: { ...dummy, chamber_id: selectedChamber, wafer_id: selectedLot?.wafer_id } })
      await new Promise(r => setTimeout(r, 600))
      set({ isAnalyzing: false, isStreaming: true })
      await get().streamReport(dummy.llm_report)
    }
  },

  streamReport: async (text) => {
    set({ streamingText: '', isStreaming: true })
    const chars = text.split('')
    for (let i = 0; i < chars.length; i++) {
      await new Promise(r => setTimeout(r, 12))
      set(s => ({ streamingText: s.streamingText + chars[i] }))
    }
    set({ isStreaming: false })
  },

  askFollowUp: async (question) => {
    const { analysisResult, chatHistory } = get()
    if (!analysisResult) return

    // 사용자 메시지 추가
    set({ isChatting: true, chatHistory: [...chatHistory, { role: 'user', text: question }] })

    // 컨텍스트 포함 프롬프트 구성
    const fdc = analysisResult.fdc_result
    const vision = analysisResult.vision_result
    const context = `[분석 컨텍스트]
챔버: ${analysisResult.chamber_id}
판정: ${analysisResult.case}
FDC 상태: ${fdc?.status}, 이상 센서: ${fdc?.anomalies?.map(a => `${a.sensor_name}(Z=${a.zscore})`).join(', ') || '없음'}
불량 패턴: ${vision?.defect_type}, 신뢰도: ${((vision?.confidence || 0) * 100).toFixed(1)}%
기존 분석: ${analysisResult.llm_report?.slice(0, 300)}...

[추가 질문]
${question}

위 분석 결과를 바탕으로 추가 질문에 한국어로 간결하게 답변해주세요.`

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: context })
      })

      let answer = ''
      if (res.ok) {
        const data = await res.json()
        answer = data.response || '응답을 받지 못했습니다.'
      } else {
        throw new Error()
      }

      set(s => ({
        isChatting: false,
        chatHistory: [...s.chatHistory, { role: 'agent', text: answer }]
      }))
    } catch {
      // 더미 응답
      const dummyAnswer = `${question}에 대한 분석:\n\n현재 ${analysisResult.chamber_id} 챔버의 ${vision?.defect_type} 불량 패턴과 관련하여, FDC 센서 데이터를 종합적으로 검토한 결과 즉각적인 정비 조치가 권고됩니다. 추가적인 실시간 모니터링을 통해 상황을 확인하시기 바랍니다.`
      set(s => ({
        isChatting: false,
        chatHistory: [...s.chatHistory, { role: 'agent', text: dummyAnswer }]
      }))
    }
  },

  resetAnalysis: () => {
    set({ selectedLot: null, analysisResult: null, streamingText: '', isAnalyzing: false, analysisStep: 0, activePanel: 'overview', chatHistory: [], isChatting: false })
  },

  setActivePanel: (panel) => set({ activePanel: panel }),
}))