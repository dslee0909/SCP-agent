import { create } from 'zustand'

const DUMMY_CHAMBERS = {
  'CH-01': { chamber_id: 'CH-01', status: 'anomaly', defect_rate: 0.142, top_defect: 'Edge-Ring', lots_since_pm: 87, anomalies: [{ sensor_name: 'RF Power', value: 165.2, zscore: 3.1, level: 'critical', baseline: 155.0 }], drift_sensors: [{ sensor_name: 'RF Power', direction: '상승', slope: 0.12 }], summary: 'CH-01 | RF Power CRITICAL (Z-score: 3.1)' },
  'CH-02': { chamber_id: 'CH-02', status: 'warning', defect_rate: 0.063, top_defect: 'Loc. Cluster', lots_since_pm: 42, anomalies: [{ sensor_name: 'Gas Flow', value: 98.3, zscore: 2.1, level: 'warning', baseline: 100.0 }], drift_sensors: [], summary: 'CH-02 | Gas Flow drifting' },
  'CH-03': { chamber_id: 'CH-03', status: 'normal', defect_rate: 0.021, top_defect: 'none', lots_since_pm: 15, anomalies: [], drift_sensors: [], summary: 'CH-03 | 모든 센서 정상' },
  'CH-04': { chamber_id: 'CH-04', status: 'anomaly', defect_rate: 0.198, top_defect: 'Center', lots_since_pm: 103, anomalies: [{ sensor_name: 'Temperature', value: 312.5, zscore: 3.7, level: 'critical', baseline: 300.0 }], drift_sensors: [{ sensor_name: 'Temperature', direction: '상승', slope: 0.09 }], summary: 'CH-04 | Temperature CRITICAL (Z-score: 3.7)' },
  'CH-05': { chamber_id: 'CH-05', status: 'normal', defect_rate: 0.018, top_defect: 'none', lots_since_pm: 28, anomalies: [], drift_sensors: [], summary: 'CH-05 | 모든 센서 정상' },
  'CH-06': { chamber_id: 'CH-06', status: 'warning', defect_rate: 0.078, top_defect: 'Donut', lots_since_pm: 61, anomalies: [{ sensor_name: 'RF Power', value: 151.3, zscore: 1.9, level: 'warning', baseline: 155.0 }], drift_sensors: [{ sensor_name: 'Pressure', direction: '하강', slope: -0.05 }], summary: 'CH-06 | Minor RF Power deviation' },
}

export const useStore = create((set, get) => ({
  // Data
  chambers: {},
  realtimeChambers: {},
  realtimeEvents: [],
  realtimeSeries: {},
  realtimeWafermaps: [],
  realtimeConnected: false,
  selectedChamber: null,
  lots: [],
  selectedLot: null,
  sensorData: [],
  analysisResult: null,
  maintenanceAction: null,
  isAnalyzing: false,
  analysisStep: 0,
  streamingText: '',
  isStreaming: false,
  usingDummy: false,
  lastUpdated: new Date(),

  // Chat
  chatHistory: [],
  isChatting: false,

  // UI State
  activePanel: 'overview',

  fetchChambers: async () => {
    try {
      const res = await fetch('/api/realtime/chambers')
      if (!res.ok) throw new Error('Realtime API unavailable')
      const data = await res.json()
      const converted = {}
      const visibleChambers = Object.entries(data.chambers || {})
        .filter(([id]) => !String(id).startsWith('EV-'))
      visibleChambers.forEach(([id, ch]) => {
        const defectRate = ch.anomalies?.length > 0
          ? Math.min(0.3, 0.04 + ch.anomalies.length * 0.035)
          : 0.01
        converted[id] = {
          chamber_id: id,
          status: ch.status || 'normal',
          defect_rate: defectRate,
          top_defect: ch.scenario === 'rf_drift' ? 'Edge-Ring'
            : ch.scenario === 'pressure_instability' ? 'Donut'
            : ch.scenario === 'gas_flow_drop' ? 'Loc. Cluster'
            : 'none',
          lots_since_pm: ch.samples || 0,
          anomalies: (ch.anomalies || []).map(a => ({
            sensor_name: a.sensor_name,
            value: a.value,
            zscore: a.deviation ?? 0,
            level: a.level === 'critical' ? 'critical' : 'warning',
            baseline: a.setpoint,
            reason: a.reason,
          })),
          drift_sensors: [],
          summary: `${id} | ${ch.step_name} | ${ch.status}`,
          realtime: ch,
        }
      })
      const visibleEvents = (data.events || [])
        .filter(ev => !String(ev.chamber_id || '').startsWith('EV-'))
      set({
        chambers: converted,
        realtimeChambers: converted,
        realtimeEvents: visibleEvents,
        realtimeConnected: true,
        usingDummy: false,
        lastUpdated: new Date(),
      })
    } catch {
      if (Object.keys(get().chambers).length === 0) {
        set({ chambers: DUMMY_CHAMBERS, usingDummy: true })
      }
      set({ realtimeConnected: false, lastUpdated: new Date() })
    }
  },

  selectChamber: async (chamberId) => {
    set({ selectedChamber: chamberId, selectedLot: null, analysisResult: null, maintenanceAction: null, lots: [], sensorData: [] })
    const { fetchRealtimeSeries, fetchRealtimeWafermaps } = get()
    await Promise.all([fetchRealtimeSeries(chamberId), fetchRealtimeWafermaps(chamberId)])
  },

  fetchRealtimeSeries: async (chamberId) => {
    try {
      const res = await fetch(`/api/realtime/chamber/${chamberId}/series?limit=120`)
      if (!res.ok) throw new Error()
      const data = await res.json()
      const SENSOR_META = [
        { key: 'rf_power', name: 'RF Power', unit: 'W' },
        { key: 'pressure', name: 'Pressure', unit: 'mTorr' },
        { key: 'gas_flow_cl2', name: 'Gas Flow Cl2', unit: 'sccm' },
        { key: 'rf_reflected_power', name: 'RF Reflected', unit: 'W' },
        { key: 'endpoint_signal', name: 'Endpoint', unit: '' },
      ]
      const timestamps = data.timestamps || []
      const converted = SENSOR_META
        .filter(s => data.series?.[s.key]?.length > 0)
        .map(s => {
          const values = data.series[s.key]
          const setpointValues = data.setpoints?.[s.key] || []
          const latestSetpoint = [...setpointValues].reverse().find(v => typeof v === 'number')
          return {
            name: s.name,
            unit: s.unit,
            timestamps: timestamps.map(t => t.slice(11, 19)),
            values,
            baseline: latestSetpoint ?? values.reduce((a, b) => a + b, 0) / values.length,
            setpoints: setpointValues,
          }
        })
      set(s => ({
        sensorData: converted,
        realtimeSeries: { ...s.realtimeSeries, [chamberId]: data },
      }))
    } catch {
      set({ sensorData: [] })
    }
  },

  fetchRealtimeWafermaps: async (chamberId) => {
    try {
      const res = await fetch(`/api/realtime/wafermaps?chamber_id=${encodeURIComponent(chamberId)}`)
      if (!res.ok) throw new Error()
      const data = await res.json()
      const maps = data.wafermaps || []
      set({
        realtimeWafermaps: maps,
        lots: maps.map(m => ({
          lot_id: m.lot_id,
          run_id: m.run_id,
          wafer_id: m.wafer_id,
          timestamp: m.inspection_time || m.timestamp,
          defect_rate: m.defect_rate,
          failure_type: m.defect_type || m.failure_type,
          scenario_type: m.scenario,
          map_file: m.map_file,
          is_defect: (m.defect_type || m.failure_type) !== 'none',
        })),
      })
    } catch {
      set({ realtimeWafermaps: [], lots: [] })
    }
  },

  selectLot: (lot) => {
    set({ selectedLot: lot, analysisResult: null, maintenanceAction: null, streamingText: '', activePanel: 'analysis' })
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

      const res = await fetch('/api/realtime/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          chamber_id: selectedChamber,
          wafer_id: selectedLot.wafer_id,
          map_file: selectedLot.map_file,
          timestamp: selectedLot.timestamp,
          realtime: true,
          run_id: selectedLot.run_id,
        })
      })

      if (!res.ok) throw new Error()
      const result = await res.json()

      set({ analysisStep: 4, analysisResult: result })
      await new Promise(r => setTimeout(r, 600))
      set({ isAnalyzing: false, isStreaming: true })
      await get().streamReport(result.llm_report)

    } catch {
      set({ isAnalyzing: false, analysisStep: 0 })
    }
  },

  applyMaintenanceAction: async () => {
    const { selectedChamber, selectedLot, analysisResult } = get()
    if (!selectedChamber) return

    try {
      const res = await fetch(`/api/control/chamber/${encodeURIComponent(selectedChamber)}/action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action_type: 'operator_maintenance_complete',
          duration_s: 180,
          run_id: selectedLot?.run_id || analysisResult?.run_id,
          note: 'Dashboard action: maintenance completed after AI recommendation',
        }),
      })
      if (!res.ok) throw new Error()
      const result = await res.json()
      set({ maintenanceAction: result.action })
      await get().fetchChambers()
      await get().fetchRealtimeSeries(selectedChamber)
    } catch {
      set({
        maintenanceAction: {
          action_type: 'failed',
          message: '조치 명령 전송 실패',
        },
      })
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

    set({ isChatting: true, chatHistory: [...chatHistory, { role: 'user', text: question }] })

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

      if (!res.ok) throw new Error()
      const data = await res.json()
      const answer = data.response || '응답을 받지 못했습니다.'

      set(s => ({
        isChatting: false,
        chatHistory: [...s.chatHistory, { role: 'agent', text: answer }]
      }))
    } catch {
      const dummyAnswer = `${question}에 대한 분석:\n\n현재 ${analysisResult.chamber_id} 챔버의 ${vision?.defect_type} 불량 패턴과 관련하여, FDC 센서 데이터를 종합적으로 검토한 결과 즉각적인 정비 조치가 권고됩니다.`
      set(s => ({
        isChatting: false,
        chatHistory: [...s.chatHistory, { role: 'agent', text: dummyAnswer }]
      }))
    }
  },

  resetAnalysis: () => {
    set({ selectedLot: null, analysisResult: null, maintenanceAction: null, streamingText: '', isAnalyzing: false, analysisStep: 0, activePanel: 'overview', chatHistory: [], isChatting: false })
  },

  setActivePanel: (panel) => set({ activePanel: panel }),
}))
