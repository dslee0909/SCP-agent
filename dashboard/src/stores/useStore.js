import { create } from 'zustand'

const DUMMY_CHAMBERS = {
  'CH-01': {
    chamber_id: 'CH-01',
    status: 'anomaly',
    defect_rate: 0.142,
    top_defect: 'Edge-Ring',
    lots_since_pm: 87,
    anomalies: [
      { sensor_name: 'RF Power', value: 165.2, zscore: 3.1, level: 'critical', baseline: 155.0 },
      { sensor_name: 'Pressure', value: 4.85, zscore: 2.4, level: 'warning', baseline: 4.5 }
    ],
    drift_sensors: [
      { sensor_name: 'RF Power', direction: '상승', slope: 0.12 }
    ],
    summary: 'CH-01 | RF Power CRITICAL (Z-score: 3.1)'
  },
  'CH-02': {
    chamber_id: 'CH-02',
    status: 'warning',
    defect_rate: 0.063,
    top_defect: 'Loc. Cluster',
    lots_since_pm: 42,
    anomalies: [
      { sensor_name: 'Gas Flow', value: 98.3, zscore: 2.1, level: 'warning', baseline: 100.0 }
    ],
    drift_sensors: [],
    summary: 'CH-02 | Gas Flow drifting'
  },
  'CH-03': {
    chamber_id: 'CH-03',
    status: 'normal',
    defect_rate: 0.021,
    top_defect: 'none',
    lots_since_pm: 15,
    anomalies: [],
    drift_sensors: [],
    summary: 'CH-03 | All sensors nominal'
  },
  'CH-04': {
    chamber_id: 'CH-04',
    status: 'anomaly',
    defect_rate: 0.198,
    top_defect: 'Center',
    lots_since_pm: 103,
    anomalies: [
      { sensor_name: 'Temperature', value: 312.5, zscore: 3.7, level: 'critical', baseline: 300.0 }
    ],
    drift_sensors: [
      { sensor_name: 'Temperature', direction: '상승', slope: 0.09 }
    ],
    summary: 'CH-04 | Temperature CRITICAL (Z-score: 3.7)'
  },
  'CH-05': {
    chamber_id: 'CH-05',
    status: 'normal',
    defect_rate: 0.018,
    top_defect: 'none',
    lots_since_pm: 28,
    anomalies: [],
    drift_sensors: [],
    summary: 'CH-05 | All sensors nominal'
  },
  'CH-06': {
    chamber_id: 'CH-06',
    status: 'warning',
    defect_rate: 0.078,
    top_defect: 'Donut',
    lots_since_pm: 61,
    anomalies: [
      { sensor_name: 'RF Power', value: 151.3, zscore: 1.9, level: 'warning', baseline: 155.0 }
    ],
    drift_sensors: [
      { sensor_name: 'Pressure', direction: '하강', slope: -0.05 }
    ],
    summary: 'CH-06 | Minor RF Power deviation'
  }
}

const DUMMY_LOTS = {
  'CH-01': [
    { lot_id: 'LOT-0054', wafer_id: 'LOT-0054-W01', timestamp: '2026-01-04 08:00', defect_rate: 0.142, failure_type: 'Edge-Ring', scenario_type: 'anomaly' },
    { lot_id: 'LOT-0053', wafer_id: 'LOT-0053-W01', timestamp: '2026-01-04 06:00', defect_rate: 0.085, failure_type: 'Edge-Ring', scenario_type: 'warning' },
    { lot_id: 'LOT-0052', wafer_id: 'LOT-0052-W01', timestamp: '2026-01-04 04:00', defect_rate: 0.031, failure_type: 'none', scenario_type: 'normal' },
    { lot_id: 'LOT-0051', wafer_id: 'LOT-0051-W01', timestamp: '2026-01-04 02:00', defect_rate: 0.022, failure_type: 'none', scenario_type: 'normal' },
    { lot_id: 'LOT-0050', wafer_id: 'LOT-0050-W01', timestamp: '2026-01-04 00:00', defect_rate: 0.019, failure_type: 'none', scenario_type: 'normal' },
  ],
  'CH-02': [
    { lot_id: 'LOT-0148', wafer_id: 'LOT-0148-W01', timestamp: '2026-01-04 07:30', defect_rate: 0.063, failure_type: 'Loc. Cluster', scenario_type: 'warning' },
    { lot_id: 'LOT-0147', wafer_id: 'LOT-0147-W01', timestamp: '2026-01-04 05:30', defect_rate: 0.044, failure_type: 'none', scenario_type: 'normal' },
    { lot_id: 'LOT-0146', wafer_id: 'LOT-0146-W01', timestamp: '2026-01-04 03:30', defect_rate: 0.028, failure_type: 'none', scenario_type: 'normal' },
  ],
  'CH-04': [
    { lot_id: 'LOT-0231', wafer_id: 'LOT-0231-W01', timestamp: '2026-01-04 08:15', defect_rate: 0.198, failure_type: 'Center', scenario_type: 'anomaly' },
    { lot_id: 'LOT-0230', wafer_id: 'LOT-0230-W01', timestamp: '2026-01-04 06:15', defect_rate: 0.155, failure_type: 'Center', scenario_type: 'anomaly' },
    { lot_id: 'LOT-0229', wafer_id: 'LOT-0229-W01', timestamp: '2026-01-04 04:15', defect_rate: 0.089, failure_type: 'Center', scenario_type: 'warning' },
  ]
}

const generateSensorData = (chamberId) => {
  const points = 60
  const sensors = ['RF Power', 'Pressure', 'Gas Flow', 'Temperature']
  const baselines = { 'CH-01': [155, 4.5, 100, 300], 'CH-02': [153, 4.4, 98, 298], 'CH-04': [150, 4.3, 102, 300] }
  const base = baselines[chamberId] || [155, 4.5, 100, 300]
  const hasAnomaly = ['CH-01', 'CH-04'].includes(chamberId)

  return sensors.map((name, si) => ({
    name,
    timestamps: Array.from({ length: points }, (_, i) => {
      const d = new Date('2026-01-04T00:00:00')
      d.setMinutes(i * 10)
      return d.toISOString().slice(11, 16)
    }),
    values: Array.from({ length: points }, (_, i) => {
      const noise = (Math.random() - 0.5) * 2
      const drift = hasAnomaly && si === 0 ? i * 0.12 : 0
      return +(base[si] + noise + drift).toFixed(2)
    }),
    baseline: base[si],
    unit: ['W', 'mTorr', 'sccm', '°C'][si]
  }))
}

const DUMMY_ANALYZE = {
  'CH-01': {
    chamber_id: 'CH-01',
    wafer_id: 'LOT-0054-W01',
    timestamp: '2026-01-04 08:00:00',
    case: 'CASE_1',
    fdc_result: {
      status: 'anomaly',
      anomalies: [
        { sensor_name: 'RF Power', value: 165.2, zscore: 3.1, level: 'critical', baseline: 155.0 }
      ],
      drift_sensors: [{ sensor_name: 'RF Power', direction: '상승', slope: 0.12 }],
      lots_since_pm: 87,
      summary: 'CH-01 | RF Power CRITICAL (Z-score: 3.1)'
    },
    vision_result: {
      defect_type: 'Edge-Ring',
      confidence: 0.9123,
      defect_ratio: 0.0842,
      top2_class: 'Edge-Loc',
      top2_conf: 0.0512,
      all_probs: { none: 0.01, 'Edge-Ring': 0.91, 'Edge-Loc': 0.05, 'Loc. Cluster': 0.01, Donut: 0.005, Center: 0.003, 'Near-full': 0.002, Random: 0.005, Scratch: 0.005 },
      gradcam: null
    },
    llm_report: '## 1. 상황 요약\nCH-01 챔버에서 RF Power 이상 상승(Z-score 3.1)과 함께 Edge-Ring 패턴 불량이 91.2% 신뢰도로 감지되었습니다.\n\n## 2. 추정 원인\nRF Power의 지속적 상승 drift(0.12 W/lot)는 챔버 내벽 폴리머 누적 또는 매칭 네트워크 임피던스 변화를 시사합니다. Edge-Ring 패턴은 플라즈마 분포 불균일과 강한 상관관계가 있습니다.\n\n## 3. 권고 조치\n1. 즉시 챔버 드라이 클리닝 실시\n2. RF 매칭 네트워크 점검\n3. 챔버 내벽 파티클 측정\n4. PM 스케줄 앞당기기 (현재 87 lots, 권고 100 lots 이전 실시)\n\n## 4. 긴급도\n🔴 높음 — 생산 중단 권고',
    maintenance: {
      root_cause: 'RF Power 이상 상승 + 챔버 내벽 폴리머 누적',
      confidence: 0.87,
      action: '챔버 드라이 클리닝 + RF 매칭 네트워크 점검',
      risk_level: 'HIGH',
      expected_effect: 'Edge-Ring 불량률 90% 이상 감소 예상'
    }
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

  // UI State
  activePanel: 'overview', // overview | analysis

  // Actions
  fetchChambers: async () => {
    try {
      const res = await fetch('/api/chambers')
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
    try {
      const res = await fetch(`/api/chamber/${chamberId}/lots`)
      if (!res.ok) throw new Error()
      const data = await res.json()
      set({ lots: data.lots || data })
    } catch {
      set({ lots: DUMMY_LOTS[chamberId] || [] })
    }
  },

  fetchSensors: async (chamberId) => {
    try {
      const res = await fetch(`/api/chamber/${chamberId}/sensors`)
      if (!res.ok) throw new Error()
      const data = await res.json()
      set({ sensorData: data.sensors || data })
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
      // Step 1: Sensor analysis
      await new Promise(r => setTimeout(r, 800))
      set({ analysisStep: 2 })

      // Step 2: Wafer analysis
      await new Promise(r => setTimeout(r, 800))
      set({ analysisStep: 3 })

      // Step 3: Multi-agent reasoning
      const res = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chamber_id: selectedChamber, wafer_id: selectedLot.wafer_id })
      })

      let result
      if (!res.ok) throw new Error()
      result = await res.json()

      set({ analysisStep: 4, analysisResult: result })

      // Step 4: Streaming report
      await new Promise(r => setTimeout(r, 600))
      set({ isAnalyzing: false, isStreaming: true })
      await get().streamReport(result.llm_report)

    } catch {
      // Fallback to dummy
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

  resetAnalysis: () => {
    set({ selectedLot: null, analysisResult: null, streamingText: '', isAnalyzing: false, analysisStep: 0, activePanel: 'overview' })
  },

  setActivePanel: (panel) => set({ activePanel: panel }),
}))
