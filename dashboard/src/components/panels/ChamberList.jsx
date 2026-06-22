import React from 'react'
import { motion } from 'framer-motion'
import { useStore } from '../../stores/useStore'

const STATUS_LABEL = { anomaly: '이상', warning: '주의', normal: '정상' }

function StatusDot({ status }) {
  const colors = { anomaly: 'bg-critical', warning: 'bg-warning', normal: 'bg-normal' }
  return (
    <span className={`inline-block w-2 h-2 rounded-full ${colors[status] || 'bg-gray-500'} animate-pulse-slow`} />
  )
}

export default function ChamberList() {
  const { chambers, selectedChamber, selectChamber } = useStore()
  const chamberList = Object.values(chambers).sort((a, b) => a.chamber_id.localeCompare(b.chamber_id))

  const anomaly = chamberList.filter(c => c.status === 'anomaly').length
  const warning = chamberList.filter(c => c.status === 'warning').length
  const normal = chamberList.filter(c => c.status === 'normal').length

  return (
    <div className="panel-glass rounded-lg p-4 h-full relative corner-bracket">
      <div className="flex items-center justify-between mb-3">
        <p className="section-header mb-0">CHAMBER LIST</p>
        <span className="font-mono text-[9px] text-text-muted">LIVE</span>
      </div>

      <div className="grid grid-cols-3 gap-1 mb-4">
        {[
          { label: '정상', value: normal, color: 'text-normal' },
          { label: '주의', value: warning, color: 'text-warning' },
          { label: '이상', value: anomaly, color: 'text-critical' },
        ].map(({ label, value, color }) => (
          <div key={label} className="bg-bg/40 rounded p-1.5 text-center">
            <p className={`font-display text-lg font-bold ${color}`}>{value}</p>
            <p className="font-mono text-[9px] text-text-muted">{label}</p>
          </div>
        ))}
      </div>

      <div className="space-y-1.5">
        {chamberList.length === 0 ? (
          <div className="bg-bg/30 border border-border-dim rounded px-3 py-4 text-center">
            <p className="font-mono text-xs text-text-muted">수신된 챔버가 없습니다.</p>
            <p className="font-mono text-[10px] text-text-muted mt-1">시뮬레이터와 서버 상태를 확인하세요.</p>
          </div>
        ) : chamberList.map((chamber, i) => (
          <motion.button
            key={chamber.chamber_id}
            initial={{ opacity: 0, x: -10 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: i * 0.03 }}
            onClick={() => selectChamber(chamber.chamber_id)}
            className={`w-full text-left px-3 py-2 rounded transition-all duration-200 border ${
              selectedChamber === chamber.chamber_id
                ? 'bg-accent-blue/10 border-accent-blue/40 shadow-neon-blue'
                : 'bg-bg/30 border-border-dim hover:border-accent-blue/20 hover:bg-accent-blue/5'
            }`}
          >
            <div className="flex items-center justify-between mb-0.5">
              <div className="flex items-center gap-2">
                <StatusDot status={chamber.status} />
                <span className="font-display text-xs font-semibold text-text-primary tracking-wider">
                  {chamber.chamber_id}
                </span>
              </div>
              <span className={`text-[10px] font-mono font-semibold ${
                chamber.status === 'anomaly' ? 'text-critical' :
                chamber.status === 'warning' ? 'text-warning' : 'text-normal'
              }`}>
                {(Number(chamber.defect_rate || 0) * 100).toFixed(1)}%
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <p className="font-mono text-[9px] text-text-muted truncate">
                {chamber.top_defect && chamber.top_defect !== 'none' ? chamber.top_defect : 'No defect'}
              </p>
              <span className={`font-mono text-[9px] flex-shrink-0 ${
                chamber.status === 'anomaly' ? 'text-critical' :
                chamber.status === 'warning' ? 'text-warning' : 'text-normal'
              }`}>
                {STATUS_LABEL[chamber.status] || chamber.status}
              </span>
            </div>
          </motion.button>
        ))}
      </div>
    </div>
  )
}
