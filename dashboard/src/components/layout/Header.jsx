import React, { useState, useEffect } from 'react'
import { useStore } from '../../stores/useStore'
import { motion } from 'framer-motion'

export default function Header() {
  const {
    chambers, usingDummy,
    timelineStart, timelineEnd, selectedTimestamp,
    initTimeline, setTimestamp, fetchChambers
  } = useStore()
  const [time, setTime] = useState(new Date())

  useEffect(() => {
    const t = setInterval(() => setTime(new Date()), 1000)
    return () => clearInterval(t)
  }, [])

  useEffect(() => {
    initTimeline()
  }, [])

  const chamberList = Object.values(chambers)
  const anomalyCount = chamberList.filter(c => c.status === 'anomaly').length
  const warningCount = chamberList.filter(c => c.status === 'warning').length

  // 슬라이더 값 계산
  const startMs = new Date(timelineStart).getTime()
  const endMs   = new Date(timelineEnd).getTime()
  const curMs   = new Date(selectedTimestamp).getTime()
  const sliderVal = endMs > startMs ? Math.round(((curMs - startMs) / (endMs - startMs)) * 1000) : 0

  const handleSlider = (e) => {
    const ratio = parseInt(e.target.value) / 1000
    const newMs = startMs + ratio * (endMs - startMs)
    const d = new Date(newMs)
    const iso = d.toISOString().slice(0, 19)
    setTimestamp(iso)
  }

  const formatTs = (ts) => {
    if (!ts) return ''
    return ts.slice(0, 16).replace('T', ' ')
  }

  return (
    <header className="w-full px-4 py-2 border-b border-accent-blue/10 bg-panel/60 backdrop-blur-xl sticky top-0 z-50">
      <div className="flex items-center justify-between mb-2">
        {/* Logo */}
        <div className="flex items-center gap-3">
          <div className="relative">
            <div className="w-7 h-7 border border-accent-blue/60 rotate-45 flex items-center justify-center">
              <div className="w-2.5 h-2.5 bg-accent-blue/80" />
            </div>
          </div>
          <div>
            <h1 className="font-display text-base font-bold text-accent-blue tracking-[0.15em]">SCP AGENT</h1>
            <p className="font-mono text-[9px] text-text-muted tracking-[0.2em]">Semiconductor Copilot Agent</p>
          </div>
        </div>

        {/* 상태 표시 */}
        <div className="flex items-center gap-4">
          {anomalyCount > 0 && (
            <motion.div
              animate={{ opacity: [1, 0.5, 1] }}
              transition={{ duration: 1.5, repeat: Infinity }}
              className="flex items-center gap-2 px-3 py-1 bg-critical/10 border border-critical/30 rounded"
            >
              <div className="w-2 h-2 rounded-full bg-critical" />
              <span className="font-mono text-xs text-critical tracking-wider">이상 감지 {anomalyCount}건</span>
            </motion.div>
          )}
          <div className="hidden md:flex items-center gap-3 text-xs font-mono text-text-muted">
            <span className="text-normal">■ 정상 {chamberList.filter(c => c.status === 'normal').length}</span>
            <span className="text-warning">■ 주의 {warningCount}</span>
            <span className="text-critical">■ 이상 {anomalyCount}</span>
          </div>
        </div>

        {/* 시간 + 상태 */}
        <div className="flex items-center gap-3">
          {usingDummy && (
            <span className="font-mono text-[10px] text-warning/70 border border-warning/20 px-2 py-0.5 rounded">데모 모드</span>
          )}
          <div className="text-right">
            <p className="font-mono text-xs text-accent-blue tracking-wider">{time.toLocaleTimeString('ko-KR', { hour12: false })}</p>
            <p className="font-mono text-[10px] text-text-muted">{time.toLocaleDateString('ko-KR')}</p>
          </div>
        </div>
      </div>

      {/* 타임라인 슬라이더 */}
      <div className="flex items-center gap-3 py-1.5 px-1 bg-bg/40 rounded border border-accent-blue/10">
        <span className="font-mono text-[10px] text-text-muted whitespace-nowrap">공정 시점</span>
        <span className="font-mono text-[10px] text-text-muted whitespace-nowrap">{formatTs(timelineStart)}</span>

        <div className="flex-1 relative">
          <input
            type="range"
            min={0}
            max={1000}
            value={sliderVal}
            onChange={handleSlider}
            className="w-full h-1.5 rounded-full appearance-none cursor-pointer"
            style={{
              background: `linear-gradient(to right, #00D4FF ${sliderVal/10}%, #1E293B ${sliderVal/10}%)`,
            }}
          />
        </div>

        <span className="font-mono text-[10px] text-text-muted whitespace-nowrap">{formatTs(timelineEnd)}</span>

        <div className="bg-accent-blue/15 border border-accent-blue/40 rounded px-2 py-0.5 whitespace-nowrap">
          <span className="font-mono text-[11px] text-accent-blue font-semibold">{formatTs(selectedTimestamp)}</span>
        </div>
      </div>

      <style>{`
        input[type=range]::-webkit-slider-thumb {
          -webkit-appearance: none;
          width: 14px;
          height: 14px;
          border-radius: 50%;
          background: #00D4FF;
          border: 2px solid #050816;
          box-shadow: 0 0 6px #00D4FF80;
          cursor: pointer;
        }
        input[type=range]::-moz-range-thumb {
          width: 14px;
          height: 14px;
          border-radius: 50%;
          background: #00D4FF;
          border: 2px solid #050816;
          cursor: pointer;
        }
      `}</style>
    </header>
  )
}