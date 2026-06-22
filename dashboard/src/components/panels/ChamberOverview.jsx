import React from 'react'
import { motion } from 'framer-motion'
import { useStore } from '../../stores/useStore'

const STATUS_LABEL = { anomaly: '이상', warning: '주의', normal: '정상' }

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
        initial={{ scale: 0.7 }}
        animate={{ scale: 1 }}
        transition={{ delay: delay + 0.06, type: 'spring', stiffness: 180 }}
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
  const firstAnomaly = chamber.anomalies?.[0]
  return (
    <div className="flex items-start gap-3 p-2.5 bg-bg/40 rounded border border-critical/20 hover:border-critical/40 transition-colors">
      <motion.div
        animate={{ opacity: [1, 0.35, 1] }}
        transition={{ duration: 1.2, repeat: Infinity }}
        className="w-2 h-2 rounded-full bg-critical mt-1 flex-shrink-0"
      />
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-0.5">
          <span className="font-display text-xs font-bold text-critical">{chamber.chamber_id}</span>
          <span className="font-mono text-[10px] text-text-muted">{chamber.top_defect || 'unknown'}</span>
          <span className="ml-auto font-mono text-[10px] text-critical">{(Number(chamber.defect_rate || 0) * 100).toFixed(1)}%</span>
        </div>
        <p className="font-mono text-[10px] text-text-muted truncate">
          {firstAnomaly ? `${firstAnomaly.sensor_name}: ${firstAnomaly.value}` : chamber.summary || '추가 센서 이상 없음'}
        </p>
      </div>
    </div>
  )
}

export default function ChamberOverview() {
  const { chambers, selectedChamber, realtimeEvents, realtimeConnected } = useStore()
  const chamberList = Object.values(chambers)

  const total = chamberList.length
  const anomaly = chamberList.filter(c => c.status === 'anomaly').length
  const warning = chamberList.filter(c => c.status === 'warning').length
  const normal = chamberList.filter(c => c.status === 'normal').length
  const avgDefect = total > 0
    ? (chamberList.reduce((s, c) => s + Number(c.defect_rate || 0), 0) / total * 100).toFixed(1)
    : '0.0'

  const selected = selectedChamber ? chambers[selectedChamber] : null
  const criticals = chamberList.filter(c => c.status === 'anomaly')

  return (
    <div className="panel-glass rounded-lg p-4 relative corner-bracket">
      <div className="flex items-center justify-between mb-3">
        <p className="section-header mb-0">PROCESS OVERVIEW</p>
        <span className="font-mono text-[10px] text-text-muted">
          sensor stream + wafer map matching
        </span>
      </div>

      <div className="grid grid-cols-4 gap-3 mb-4">
        <KPICard title="전체" value={total} sub="모니터링 챔버" color="blue" delay={0} />
        <KPICard title="이상" value={anomaly} sub="즉시 확인 필요" color="red" delay={0.05} />
        <KPICard title="주의" value={warning} sub="추세 관찰" color="orange" delay={0.1} />
        <KPICard title="정상" value={normal} sub={`평균 불량률 ${avgDefect}%`} color="green" delay={0.15} />
      </div>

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
              }`}>{STATUS_LABEL[selected.status] || selected.status}</span>
            </div>
            <div className="space-y-1">
              {[
                { label: '예상 불량률', value: `${(Number(selected.defect_rate || 0) * 100).toFixed(1)}%` },
                { label: '주요 패턴', value: selected.top_defect || 'none' },
                { label: '수신 샘플', value: `${selected.lots_since_pm || 0}` },
                ...(selected.realtime ? [
                  { label: '현재 Step', value: selected.realtime.step_name || '-' },
                  { label: '현재 Wafer', value: selected.realtime.wafer_id || '-' },
                ] : []),
              ].map(({ label, value }) => (
                <div key={label} className="flex justify-between gap-3 text-xs">
                  <span className="font-mono text-text-muted">{label}</span>
                  <span className="font-mono text-text-primary truncate">{value}</span>
                </div>
              ))}
            </div>
          </div>

          <div>
            <p className="font-mono text-[10px] text-text-muted mb-1.5 tracking-wider">감지된 센서 이상</p>
            {selected.anomalies?.length > 0 ? (
              <div className="space-y-1">
                {selected.anomalies.map((a, i) => (
                  <div key={i} className="flex items-center justify-between gap-2 p-1.5 bg-bg/50 rounded">
                    <span className="font-mono text-[10px] text-text-primary truncate">{a.sensor_name}</span>
                    <div className="flex items-center gap-2 flex-shrink-0">
                      <span className="font-mono text-[10px] text-text-muted">{Number(a.value).toFixed ? Number(a.value).toFixed(2) : a.value}</span>
                      <span className={`font-mono text-[10px] font-bold ${a.level === 'critical' ? 'text-critical' : 'text-warning'}`}>
                        Δ={Number(a.zscore || 0).toFixed(2)}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="font-mono text-[10px] text-normal">모든 주요 센서 정상 범위</p>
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
              <p className="font-mono text-xs text-normal col-span-2">현재 이상 경보가 없습니다.</p>
            )}
          </div>
        </div>
      )}

      {(
        <div className="mt-4 border-t border-accent-blue/10 pt-3">
          <div className="flex items-center justify-between mb-2">
            <p className="font-mono text-[10px] text-text-muted tracking-wider">실시간 이벤트 로그</p>
            <span className={`font-mono text-[10px] ${realtimeConnected ? 'text-normal' : 'text-warning'}`}>
              {realtimeConnected ? 'CONNECTED' : 'WAITING FOR STREAM'}
            </span>
          </div>
          <div className="grid grid-cols-1 gap-1.5 max-h-32 overflow-y-auto pr-1">
            {realtimeEvents?.length > 0 ? realtimeEvents.slice(0, 6).map((ev, i) => (
              <div key={`${ev.timestamp}-${i}`} className="flex items-start gap-2 bg-bg/40 border border-border-dim rounded px-2 py-1.5">
                <span className={`mt-1 w-1.5 h-1.5 rounded-full flex-shrink-0 ${
                  ev.status === 'anomaly' ? 'bg-critical' :
                  ev.status === 'warning' ? 'bg-warning' :
                  ev.status === 'inspection' ? 'bg-accent-blue' : 'bg-normal'
                }`} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[10px] text-text-muted">{ev.timestamp?.slice(11, 19) || '--:--:--'}</span>
                    <span className="font-display text-[10px] text-accent-blue">{ev.chamber_id}</span>
                    <span className="font-mono text-[9px] text-text-muted">{ev.scenario || '-'}</span>
                  </div>
                  <p className="font-mono text-[10px] text-text-primary truncate">{ev.message || ev.status}</p>
                </div>
              </div>
            )) : (
              <p className="font-mono text-[10px] text-text-muted">
                아직 표시할 실시간 이벤트가 없습니다. 시뮬레이터가 켜져 있으면 곧 수신됩니다.
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
