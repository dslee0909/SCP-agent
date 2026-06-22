import React, { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { useStore } from '../../stores/useStore'

export default function Header() {
  const { chambers, usingDummy, realtimeConnected } = useStore()
  const [time, setTime] = useState(new Date())

  useEffect(() => {
    const t = setInterval(() => setTime(new Date()), 1000)
    return () => clearInterval(t)
  }, [])

  const chamberList = Object.values(chambers)
  const normalCount = chamberList.filter(c => c.status === 'normal').length
  const warningCount = chamberList.filter(c => c.status === 'warning').length
  const anomalyCount = chamberList.filter(c => c.status === 'anomaly').length

  return (
    <header className="w-full px-4 py-2 border-b border-accent-blue/10 bg-panel/70 backdrop-blur-xl sticky top-0 z-50">
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3 min-w-[220px]">
          <div className="w-7 h-7 border border-accent-blue/60 rotate-45 flex items-center justify-center">
            <div className="w-2.5 h-2.5 bg-accent-blue/80" />
          </div>
          <div>
            <h1 className="font-display text-base font-bold text-accent-blue tracking-[0.15em]">SCP AGENT</h1>
            <p className="font-mono text-[9px] text-text-muted tracking-[0.2em]">Semiconductor Copilot Agent</p>
          </div>
        </div>

        <div className="flex items-center justify-center gap-3 flex-1">
          <div className={`flex items-center gap-1.5 px-2 py-1 rounded border ${
            realtimeConnected
              ? 'border-normal/30 bg-normal/10 text-normal'
              : 'border-warning/30 bg-warning/10 text-warning'
          }`}>
            <span className={`w-1.5 h-1.5 rounded-full ${realtimeConnected ? 'bg-normal animate-pulse' : 'bg-warning'}`} />
            <span className="font-mono text-[10px]">{realtimeConnected ? 'LIVE STREAMING' : 'WAITING'}</span>
          </div>

          {anomalyCount > 0 && (
            <motion.div
              animate={{ opacity: [1, 0.55, 1] }}
              transition={{ duration: 1.5, repeat: Infinity }}
              className="flex items-center gap-2 px-3 py-1 bg-critical/10 border border-critical/30 rounded"
            >
              <div className="w-2 h-2 rounded-full bg-critical" />
              <span className="font-mono text-xs text-critical tracking-wider">이상 감지 {anomalyCount}건</span>
            </motion.div>
          )}

          <div className="hidden lg:flex items-center gap-3 text-xs font-mono text-text-muted">
            <span className="text-normal">정상 {normalCount}</span>
            <span className="text-warning">주의 {warningCount}</span>
            <span className="text-critical">이상 {anomalyCount}</span>
          </div>
        </div>

        <div className="flex items-center justify-end gap-3 min-w-[190px]">
          {usingDummy && (
            <span className="font-mono text-[10px] text-warning/70 border border-warning/20 px-2 py-0.5 rounded">DEMO</span>
          )}
          <div className="text-right">
            <p className="font-mono text-xs text-accent-blue tracking-wider">{time.toLocaleTimeString('ko-KR', { hour12: false })}</p>
            <p className="font-mono text-[10px] text-text-muted">{time.toLocaleDateString('ko-KR')}</p>
          </div>
        </div>
      </div>
    </header>
  )
}
