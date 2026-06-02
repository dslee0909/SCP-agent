import React, { useState, useEffect } from 'react'
import { useStore } from '../../stores/useStore'
import { motion } from 'framer-motion'

export default function Header() {
  const { chambers, usingDummy, lastUpdated } = useStore()
  const [time, setTime] = useState(new Date())

  useEffect(() => {
    const t = setInterval(() => setTime(new Date()), 1000)
    return () => clearInterval(t)
  }, [])

  const chamberList = Object.values(chambers)
  const anomalyCount = chamberList.filter(c => c.status === 'anomaly').length
  const warningCount = chamberList.filter(c => c.status === 'warning').length

  return (
    <header className="w-full px-4 py-3 flex items-center justify-between border-b border-accent-blue/10 bg-panel/60 backdrop-blur-xl sticky top-0 z-50">
      {/* Logo */}
      <div className="flex items-center gap-4">
        <div className="relative">
          <div className="w-8 h-8 border border-accent-blue/60 rotate-45 flex items-center justify-center">
            <div className="w-3 h-3 bg-accent-blue/80 rotate-0" />
          </div>
          <div className="absolute inset-0 border border-accent-blue/20 rotate-45 scale-125" />
        </div>
        <div>
          <h1 className="font-display text-lg font-bold text-accent-blue tracking-[0.15em]">
            SCP AGENT
          </h1>
          <p className="font-mono text-[9px] text-text-muted tracking-[0.3em] uppercase">
            Semiconductor Copilot Agent
          </p>
        </div>
      </div>

      {/* 중앙 상태 표시 */}
      <div className="flex items-center gap-6">
        {anomalyCount > 0 && (
          <motion.div
            animate={{ opacity: [1, 0.5, 1] }}
            transition={{ duration: 1.5, repeat: Infinity }}
            className="flex items-center gap-2 px-3 py-1.5 bg-critical/10 border border-critical/30 rounded"
          >
            <div className="w-2 h-2 rounded-full bg-critical" />
            <span className="font-mono text-xs text-critical tracking-wider">
              이상 감지 {anomalyCount}건
            </span>
          </motion.div>
        )}
        <div className="hidden md:flex items-center gap-4 text-xs font-mono text-text-muted">
          <span className="text-normal">■ 정상 {chamberList.filter(c => c.status === 'normal').length}</span>
          <span className="text-warning">■ 주의 {warningCount}</span>
          <span className="text-critical">■ 이상 {anomalyCount}</span>
        </div>
      </div>

      {/* 우측: 시간 + 시스템 상태 */}
      <div className="flex items-center gap-4">
        {usingDummy && (
          <span className="font-mono text-[10px] text-warning/70 tracking-wider border border-warning/20 px-2 py-0.5 rounded">
            데모 모드
          </span>
        )}
        <div className="text-right">
          <p className="font-mono text-xs text-accent-blue tracking-wider">
            {time.toLocaleTimeString('ko-KR', { hour12: false })}
          </p>
          <p className="font-mono text-[10px] text-text-muted">
            {time.toLocaleDateString('ko-KR')}
          </p>
        </div>
        <div className="flex flex-col items-center gap-1">
          {[['SYS', '시스템'], ['NET', '네트워크'], ['GPU', 'GPU']].map(([label, title], i) => (
            <div key={label} className="flex items-center gap-1" title={title}>
              <div className="w-1.5 h-1.5 rounded-full bg-normal animate-pulse-slow" style={{ animationDelay: `${i * 0.4}s` }} />
              <span className="font-mono text-[9px] text-text-muted">{label}</span>
            </div>
          ))}
        </div>
      </div>
    </header>
  )
}
