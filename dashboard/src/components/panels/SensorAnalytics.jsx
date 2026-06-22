import React, { useEffect, useMemo, useState } from 'react'
import ReactECharts from 'echarts-for-react'
import { motion } from 'framer-motion'
import { useStore } from '../../stores/useStore'

const SENSOR_COLORS = ['#00D4FF', '#7C3AED', '#10B981', '#F59E0B']

function buildOption(sensor, color, isRealtime) {
  if (!sensor || !color) return {}
  const safeColor = color.startsWith('#') ? color : '#00D4FF'
  const { name, timestamps, values, baseline, unit, setpoints } = sensor
  color = safeColor

  const mean = values.reduce((a, b) => a + b, 0) / values.length
  const std = Math.sqrt(values.reduce((a, b) => a + Math.pow(b - mean, 2), 0) / values.length)
  const upper = mean + 2 * std
  const lower = mean - 2 * std

  return {
    backgroundColor: 'transparent',
    grid: { top: 30, bottom: 30, left: 45, right: 15 },
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#0F172A',
      borderColor: '#00D4FF30',
      textStyle: { color: '#E2E8F0', fontSize: 11, fontFamily: 'JetBrains Mono' },
      formatter: (params) => {
        const p = params[0]
        const actual = params.find(item => item.seriesName === 'Actual') || params[0]
        const sp = params.find(item => item.seriesName === 'Setpoint')
        const diff = sp && typeof actual.value === 'number' && typeof sp.value === 'number'
          ? `<br/>Δ: <b style="color:${Math.abs(actual.value - sp.value) > 0 ? '#F59E0B' : '#10B981'}">${(actual.value - sp.value).toFixed(2)} ${unit}</b>`
          : ''
        return `<span style="font-family:JetBrains Mono;font-size:10px">${actual.axisValue}<br/>${name}: <b style="color:${color}">${actual.value} ${unit}</b>${sp ? `<br/>Setpoint: <b style="color:#94A3B8">${sp.value} ${unit}</b>` : ''}${diff}</span>`
      }
    },
    xAxis: {
      type: 'category',
      data: timestamps,
      axisLabel: { color: '#475569', fontSize: 9, fontFamily: 'JetBrains Mono', interval: 9 },
      axisLine: { lineStyle: { color: '#1E293B' } },
      axisTick: { show: false },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: '#475569', fontSize: 9, fontFamily: 'JetBrains Mono' },
      splitLine: { lineStyle: { color: '#1E293B', type: 'dashed' } },
      axisLine: { show: false },
    },
    visualMap: {
      show: false,
      dimension: 1,
      pieces: [
        { gt: upper, color: '#EF4444' },
        { lte: upper, gte: lower, color },
        { lt: lower, color: '#EF4444' },
      ],
    },
    series: [
      {
        name: 'Actual',
        type: 'line',
        data: values,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color },
        areaStyle: {
          color: {
            type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: color + '30' },
              { offset: 1, color: color + '05' }
            ]
          }
        },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: color + '60', type: 'dashed', width: 1 },
          data: isRealtime && setpoints?.length ? [] : [{ yAxis: baseline, label: { show: false } }]
        }
      },
      ...(isRealtime && setpoints?.length ? [{
        name: 'Setpoint',
        type: 'line',
        data: setpoints,
        smooth: false,
        symbol: 'none',
        lineStyle: { width: 1.2, color: '#94A3B8', type: 'dashed' },
        areaStyle: undefined,
      }] : [])
    ]
  }
}

export default function SensorAnalytics() {
  const { sensorData, selectedChamber, fetchRealtimeSeries } = useStore()
  const [activeSensor, setActiveSensor] = useState(0)
  const sensors = sensorData || []

  useEffect(() => {
    if (!selectedChamber) return
    fetchRealtimeSeries(selectedChamber)
    const interval = setInterval(() => fetchRealtimeSeries(selectedChamber), 2000)
    return () => clearInterval(interval)
  }, [selectedChamber, fetchRealtimeSeries])

  if (!selectedChamber) {
    return (
      <div className="panel-glass rounded-lg p-4 relative corner-bracket">
        <p className="section-header">센서 분석</p>
        <div className="flex items-center justify-center h-32">
          <p className="font-mono text-sm text-text-muted">챔버를 선택하면 센서 데이터가 표시됩니다</p>
        </div>
      </div>
    )
  }

  if (sensors.length === 0) {
    return (
      <div className="panel-glass rounded-lg p-4">
        <p className="section-header">센서 분석</p>
        <div className="flex items-center justify-center h-32">
          <p className="font-mono text-sm text-text-muted animate-pulse">센서 데이터 로딩 중...</p>
        </div>
      </div>
    )
  }

  return (
    <div className="panel-glass rounded-lg p-4 relative corner-bracket">
      <div className="flex items-center justify-between mb-3">
        <div>
          <p className="section-header mb-0">센서 분석 — {selectedChamber}</p>
          <p className="font-mono text-[10px] text-text-muted mt-1">Actual vs Setpoint · 2초 주기 갱신</p>
        </div>
        <div className="flex gap-2">
          {sensors.map((s, i) => (
            <button
              key={s.name}
              onClick={() => setActiveSensor(i)}
              className={`px-2 py-0.5 rounded font-mono text-[10px] transition-all border ${
                activeSensor === i
                  ? 'bg-accent-blue/20 border-accent-blue/60 text-accent-blue'
                  : 'border-border-dim text-text-muted hover:border-accent-blue/30'
              }`}
              style={{ borderColor: activeSensor === i ? SENSOR_COLORS[i] + 'AA' : undefined, color: activeSensor === i ? SENSOR_COLORS[i] : undefined }}
            >
              {s.name}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-4 gap-3">
        <div className="col-span-3">
          <motion.div
            key={activeSensor}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.2 }}
          >
            {sensors[activeSensor] && SENSOR_COLORS[activeSensor] && (
              <ReactECharts
                option={buildOption(sensors[activeSensor], SENSOR_COLORS[activeSensor % SENSOR_COLORS.length], true)}
                style={{ height: '180px' }}
                opts={{ renderer: 'canvas' }}
              />
            )}
          </motion.div>
        </div>

        <div className="col-span-1 space-y-2">
          {sensors.map((s, i) => {
            const color = SENSOR_COLORS[i % SENSOR_COLORS.length]
            const latest = s.values?.[s.values.length - 1] ?? 0
            const latestSetpoint = s.setpoints?.length
              ? [...s.setpoints].reverse().find(v => typeof v === 'number')
              : undefined
            const mean = s.values?.reduce((a, b) => a + b, 0) / (s.values?.length || 1)
            const std = Math.sqrt(s.values?.reduce((a, b) => a + Math.pow(b - mean, 2), 0) / (s.values?.length || 1))
            const baseline = latestSetpoint ?? s.baseline ?? mean
            const diff = latest - baseline
            const isAnomaly = Math.abs(diff) > Math.max(1, Math.abs(baseline) * 0.06)
            return (
              <button
                key={s.name}
                onClick={() => setActiveSensor(i)}
                className={`w-full text-left p-2 rounded border transition-all ${
                  activeSensor === i ? 'bg-bg/60' : 'bg-bg/30 border-border-dim'
                }`}
                style={{ borderColor: activeSensor === i ? color + '60' : undefined }}
              >
                <div className="flex justify-between items-center">
                  <span className="font-mono text-[10px] text-text-muted">{s.name}</span>
                  {isAnomaly && <span className="text-critical text-[9px] font-mono font-bold">이상</span>}
                </div>
                <p className="font-mono text-sm font-bold" style={{ color }}>
                  {latest?.toFixed(1)} <span className="text-[10px] text-text-muted">{s.unit}</span>
                </p>
                <p className={`font-mono text-[9px] ${diff > 0 ? 'text-critical' : diff < 0 ? 'text-accent-blue' : 'text-text-muted'}`}>
                  Setpoint 대비 {diff > 0 ? '+' : ''}{diff.toFixed(2)}
                </p>
                {latestSetpoint !== undefined && (
                  <p className="font-mono text-[9px] text-text-muted">
                    SP {latestSetpoint.toFixed(1)} {s.unit}
                  </p>
                )}
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )
}
