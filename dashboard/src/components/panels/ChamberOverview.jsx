import React from 'react'
import { motion } from 'framer-motion'
import { useStore } from '../../stores/useStore'

function KPICard({ title, value, sub, color, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay }}
      className={`panel-glass rounded-lg p-4 border relative overflow-hidden ${
        color === 'blue' ? 'border-accent-blue/20' :
        color === 'red' ? 'border-critical/20' :
        color === 'orange' ? 'border-warning/20' : 'border-normal/20'
      }`}
    >
      <div className={`absolute inset-0 opacity-5 ${
        color === 'blue' ? 'bg-accent-blue' :
        color === 'red' ? 'bg-critical' :
        color === 'orange' ? 'bg-warning' : 'bg-normal'
      }`} />
      <p className="font-mono text-[10px] text-text-muted tracking-widest uppercase mb-1">{title}</p>
      <motion.p
        initial={{ scale: 0.5 }}
        animate={{ scale: 1 }}
        transition={{ delay: delay + 0.1, type: 'spring', stiffness: 200 }}
        className={`font-display text-3xl font-black ${
          color === 'blue' ? 'text-accent-blue' :
          color === 'red' ? 'text-critical' :
          color === 'orange' ? 'text-warning' : 'text-normal'
        }`}
      >
        {value}
      </motion.p>
      {sub && <p className="font-mono text-[10px] text-text-muted mt-1">{sub}</p>}
    </motion.div>
  )
}

function AnomalyRow({ chamber }) {
  return (
    <div className="flex items-start gap-3 p-2.5 bg-bg/40 rounded border border-critical/20 hover:border-critical/40 transition-colors">
      <div className="flex-shrink-0 mt-0.5">
        <motion.div
          animate={{ opacity: [1, 0.3, 1] }}
          transition={{ duration: 1.2, repeat: Infinity }}
          className="w-2 h-2 rounded-full bg-critical"
        />
      </div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-0.5">
          <span className="font-display text-xs font-bold text-critical">{chamber.chamber_id}</span>
          <span className="font-mono text-[10px] text-text-muted">{chamber.top_defect}</span>
          <span className="ml-auto font-mono text-[10px] text-critical">{(chamber.defect_rate * 100).toFixed(1)}%</span>
        </div>
        {chamber.anomalies?.slice(0, 1).map((a, i) => (
          <p key={i} className="font-mono text-[10px] text-text-muted truncate">
            {a.sensor_name}: {a.value} (Z={a.zscore})
          </p>
        ))}
      </div>
    </div>
  )
}

export default function ChamberOverview() {
  const { chambers, selectedChamber } = useStore()
  const chamberList = Object.values(chambers)

  const total = chamberList.length
  const anomaly = chamberList.filter(c => c.status === 'anomaly').length
  const warning = chamberList.filter(c => c.status === 'warning').length
  const normal = chamberList.filter(c => c.status === 'normal').length
  const avgDefect = total > 0
    ? (chamberList.reduce((s, c) => s + c.defect_rate, 0) / total * 100).toFixed(1)
    : '0.0'

  const selected = selectedChamber ? chambers[selectedChamber] : null
  const criticals = chamberList.filter(c => c.status === 'anomaly')

  const statusLabel = { anomaly: '이상', warning: '주의', normal: '정상' }

  return (
    <div className="panel-glass rounded-lg p-4 relative corner-bracket">
      <p className="section-header">챔버 현황</p>

      {/* KPI 카드 */}
      <div className="grid grid-cols-4 gap-3 mb-4">
        <KPICard title="전체" value={total} sub="챔버 가동 중" color="blue" delay={0} />
        <KPICard title="이상" value={anomaly} sub="즉시 조치 필요" color="red" delay={0.05} />
        <KPICard title="주의" value={warning} sub="모니터링 필요" color="orange" delay={0.1} />
        <KPICard title="정상" value={normal} sub={`평균 불량률 ${avgDefect}%`} color="green" delay={0.15} />
      </div>

      {/* 선택된 챔버 상세 OR 이상 챔버 목록 */}
      {selected ? (
        <motion.div
          key={selected.chamber_id}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="grid grid-cols-2 gap-3"
        >
          <div className="space-y-2">
            <div className="flex items-center gap-2">
              <span className="font-display text-sm font-bold text-accent-blue">{selected.chamber_id}</span>
              <span className={`status-badge ${
                selected.status === 'anomaly' ? 'status-badge-anomaly' :
                selected.status === 'warning' ? 'status-badge-warning' : 'status-badge-normal'
              }`}>{statusLabel[selected.status]}</span>
            </div>
            <div className="space-y-1">
              {[
                { label: '불량률', value: `${(selected.defect_rate * 100).toFixed(1)}%` },
                { label: '주요 불량 유형', value: selected.top_defect || '없음' },
                { label: 'PM 후 처리 Lot 수', value: `${selected.lots_since_pm}` },
              ].map(({ label, value }) => (
                <div key={label} className="flex justify-between text-xs">
                  <span className="font-mono text-text-muted">{label}</span>
                  <span className="font-mono text-text-primary">{value}</span>
                </div>
              ))}
            </div>
          </div>

          <div>
            <p className="font-mono text-[10px] text-text-muted mb-1.5 tracking-wider">감지된 이상 센서</p>
            {selected.anomalies?.length > 0 ? (
              <div className="space-y-1">
                {selected.anomalies.map((a, i) => (
                  <div key={i} className="flex items-center justify-between p-1.5 bg-bg/50 rounded">
                    <span className="font-mono text-[10px] text-text-primary">{a.sensor_name}</span>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[10px] text-text-muted">{a.value}</span>
                      <span className={`font-mono text-[10px] font-bold ${a.level === 'critical' ? 'text-critical' : 'text-warning'}`}>
                        Z={a.zscore}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="font-mono text-[10px] text-normal">모든 센서 정상</p>
            )}
          </div>
        </motion.div>
      ) : (
        <div>
          <p className="font-mono text-[10px] text-text-muted mb-2 tracking-wider">이상 경보</p>
          <div className="grid grid-cols-2 gap-2">
            {criticals.length > 0 ? criticals.map(c => (
              <AnomalyRow key={c.chamber_id} chamber={c} />
            )) : (
              <p className="font-mono text-xs text-normal col-span-2">이상 경보 없음</p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
