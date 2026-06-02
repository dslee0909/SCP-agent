import React from 'react'
import { motion } from 'framer-motion'
import { useStore } from '../../stores/useStore'

const CASE_CONFIG = {
  CASE_0: { color: '#10B981', label: '정상', bg: 'bg-normal/10', border: 'border-normal/40', desc: '센서 정상 + 웨이퍼 정상' },
  CASE_1: { color: '#EF4444', label: '센서 이상 + 웨이퍼 불량', bg: 'bg-critical/10', border: 'border-critical/40', desc: '센서 이상 감지 및 웨이퍼 불량 패턴 확인' },
  CASE_2: { color: '#F59E0B', label: '웨이퍼 불량 (센서 정상)', bg: 'bg-warning/10', border: 'border-warning/40', desc: '센서는 정상이나 웨이퍼 불량 감지됨' },
  CASE_3: { color: '#00D4FF', label: '오경보 가능성', bg: 'bg-accent-blue/10', border: 'border-accent-blue/40', desc: '센서 이상이나 웨이퍼는 정상 — 추가 확인 필요' },
}

const RISK_COLORS = {
  HIGH: 'text-critical border-critical/40 bg-critical/10',
  MEDIUM: 'text-warning border-warning/40 bg-warning/10',
  LOW: 'text-normal border-normal/40 bg-normal/10',
}

const RISK_LABEL = { HIGH: '높음', MEDIUM: '보통', LOW: '낮음' }

function MaintenanceCard({ maintenance }) {
  if (!maintenance) return null
  const risk = maintenance.risk_level || 'HIGH'

  return (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: 0.3 }}
      className="panel-glass rounded-lg p-4 border border-accent-blue/15"
    >
      <p className="section-header">정비 권고</p>

      <div className="space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="font-mono text-[10px] text-text-muted mb-0.5">추정 원인</p>
            <p className="font-mono text-xs text-text-primary">{maintenance.root_cause}</p>
          </div>
          <div className="flex-shrink-0 text-right">
            <p className="font-mono text-[10px] text-text-muted mb-0.5">신뢰도</p>
            <p className="font-display text-lg font-bold text-accent-blue">
              {((maintenance.confidence || 0) * 100).toFixed(0)}%
            </p>
          </div>
        </div>

        <div>
          <p className="font-mono text-[10px] text-text-muted mb-0.5">권고 조치</p>
          <p className="font-mono text-xs text-text-primary">{maintenance.action}</p>
        </div>

        <div className="flex items-center gap-3">
          <div>
            <p className="font-mono text-[10px] text-text-muted mb-0.5">위험 수준</p>
            <span className={`font-mono text-xs px-2 py-0.5 rounded border ${RISK_COLORS[risk] || RISK_COLORS.HIGH}`}>
              {RISK_LABEL[risk] || risk}
            </span>
          </div>
          <div className="flex-1">
            <p className="font-mono text-[10px] text-text-muted mb-0.5">예상 효과</p>
            <p className="font-mono text-[11px] text-normal">{maintenance.expected_effect}</p>
          </div>
        </div>
      </div>
    </motion.div>
  )
}

export default function AnalysisPanel() {
  const { analysisResult, selectedChamber, selectedLot } = useStore()

  if (!analysisResult) return null

  const caseKey = analysisResult.case || 'CASE_0'
  const config = CASE_CONFIG[caseKey] || CASE_CONFIG.CASE_0
  const fdc = analysisResult.fdc_result
  const vision = analysisResult.vision_result
  const maintenance = analysisResult.maintenance

  const statusLabel = { anomaly: '이상', warning: '주의', normal: '정상' }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-3 gap-4">
        {/* CASE 판정 카드 */}
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          className={`panel-glass rounded-lg p-4 border ${config.border} ${config.bg} relative overflow-hidden corner-bracket`}
        >
          <div className="absolute top-0 left-0 right-0 h-0.5" style={{ background: config.color }} />
          <p className="font-mono text-[10px] text-text-muted tracking-widest mb-2">판정 결과</p>
          <motion.p
            initial={{ scale: 0, rotate: -10 }}
            animate={{ scale: 1, rotate: 0 }}
            transition={{ type: 'spring', stiffness: 300, delay: 0.1 }}
            className="font-display text-4xl font-black tracking-widest mb-1"
            style={{ color: config.color }}
          >
            {caseKey}
          </motion.p>
          <p className="font-mono text-xs font-semibold" style={{ color: config.color }}>{config.label}</p>
          <p className="font-mono text-[10px] text-text-muted mt-1">{config.desc}</p>
          <p className="font-mono text-[9px] text-text-muted mt-2">
            {selectedChamber} / {selectedLot?.lot_id}
          </p>
        </motion.div>

        {/* FDC 결과 */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
          className="panel-glass rounded-lg p-4 border border-accent-blue/15 corner-bracket"
        >
          <p className="section-header">FDC 분석 결과</p>
          <div className="space-y-2">
            <div className="flex items-center gap-2">
              <span className={`status-badge ${
                fdc?.status === 'anomaly' ? 'status-badge-anomaly' :
                fdc?.status === 'warning' ? 'status-badge-warning' : 'status-badge-normal'
              }`}>{statusLabel[fdc?.status] || fdc?.status}</span>
              <span className="font-mono text-[10px] text-text-muted">PM 후 {fdc?.lots_since_pm} Lot 처리</span>
            </div>
            {fdc?.anomalies?.map((a, i) => (
              <div key={i} className="flex justify-between p-1.5 bg-bg/40 rounded">
                <span className="font-mono text-[10px] text-text-primary">{a.sensor_name}</span>
                <div className="flex gap-2">
                  <span className="font-mono text-[10px] text-text-muted">{a.value}</span>
                  <span className={`font-mono text-[10px] font-bold ${a.level === 'critical' ? 'text-critical' : 'text-warning'}`}>
                    Z={a.zscore}
                  </span>
                </div>
              </div>
            ))}
            {fdc?.drift_sensors?.map((d, i) => (
              <p key={i} className="font-mono text-[10px] text-warning">
                ↗ {d.sensor_name} 드리프트: {d.direction} (기울기 {d.slope})
              </p>
            ))}
          </div>
        </motion.div>

        {/* Vision 결과 */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
          className="panel-glass rounded-lg p-4 border border-accent-blue/15 corner-bracket"
        >
          <p className="section-header">Vision 분석 결과</p>
          {vision && (
            <div className="space-y-2">
              <div>
                <p className="font-mono text-[10px] text-text-muted">불량 유형</p>
                <p className={`font-display text-lg font-bold ${vision.defect_type === 'none' ? 'text-normal' : 'text-critical'}`}>
                  {vision.defect_type}
                </p>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <p className="font-mono text-[10px] text-text-muted">분류 신뢰도</p>
                  <p className="font-mono text-sm text-accent-blue font-bold">
                    {((vision.confidence || 0) * 100).toFixed(1)}%
                  </p>
                </div>
                <div>
                  <p className="font-mono text-[10px] text-text-muted">불량 면적 비율</p>
                  <p className="font-mono text-sm text-text-primary">
                    {((vision.defect_ratio || 0) * 100).toFixed(1)}%
                  </p>
                </div>
              </div>
              {vision.top2_class && (
                <p className="font-mono text-[10px] text-text-muted">
                  2순위: {vision.top2_class} ({((vision.top2_conf || 0) * 100).toFixed(1)}%)
                </p>
              )}
            </div>
          )}
        </motion.div>
      </div>

      {maintenance && <MaintenanceCard maintenance={maintenance} />}
    </div>
  )
}
